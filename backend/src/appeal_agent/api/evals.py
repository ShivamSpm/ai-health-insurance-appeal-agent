"""Eval dashboard, trace context and judge calibration routes.

Unlike the case workspace, these show labels: the dashboard is where the agent's
answers are compared with the ground truth.
"""

import json
import sqlite3
from collections import defaultdict
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from appeal_agent import cases
from appeal_agent.agent.loop import prompt_hash
from appeal_agent.agent.outputs import citations
from appeal_agent.agent.policy import parse_plan
from appeal_agent.agent.prompts import TASK_PROMPT, system_prompt
from appeal_agent.agent.skills import load_skills
from appeal_agent.api.models import (
    Calibration,
    CalibrationItem,
    CalibrationLabel,
    CalibrationReport,
    CaseChange,
    CriterionInfo,
    EvalCase,
    EvalCaseRun,
    EvalComparison,
    EvalDetail,
    EvalFailures,
    EvalSummary,
    FailureRow,
    MetricDelta,
    MetricStat,
    PlanSection,
    RunContext,
)
from appeal_agent.dataset.plans import PLANS
from appeal_agent.evals import calibration
from appeal_agent.evals.harness import is_heldout_eval, load_labels
from appeal_agent.evals.judge import CRITERIA
from appeal_agent.evals.report import REPORT_METRICS, _is_failure, tally
from appeal_agent.store import Store

METRIC_BY_NAME = {m.name: m for m in REPORT_METRICS}


def _summary(row: sqlite3.Row) -> EvalSummary:
    summary = json.loads(row["summary"] or "{}")
    return EvalSummary(
        id=row["id"],
        name=row["name"],
        model=row["model"],
        created_at=row["created_at"],
        scored_at=row["scored_at"],
        repeats=row["repeats"],
        n_cases=len(json.loads(row["case_ids"])),
        total_cost_usd=summary.get("_total_cost_usd"),
        git_sha=row["git_sha"],
        prompt_hash=row["prompt_hash"],
        labels_hash=row["labels_hash"],
        heldout=is_heldout_eval(json.loads(row["case_ids"])),
    )


def _case_means(store: Store, eval_id: str) -> dict[tuple[str, str], float]:
    acc = defaultdict(list)
    for r in store.eval_results(eval_id):
        if r["value"] is not None:
            acc[(r["case_id"], r["metric"])].append(r["value"])
    return {k: sum(v) / len(v) for k, v in acc.items()}


def _direction(m, delta: float | None):
    if delta is None or m.higher_is_better is None:
        return None
    if abs(delta) < 1e-9:
        return "same"
    return "better" if (delta > 0) == m.higher_is_better else "worse"


def evals_router(get_store: Callable[[], Store]) -> APIRouter:
    router = APIRouter()
    StoreDep = Annotated[Store, Depends(get_store)]

    def eval_or_404(store: Store, eval_id: str) -> sqlite3.Row:
        row = store.get_eval(eval_id)
        if row is None:
            raise HTTPException(404, f"No eval {eval_id}")
        if not row["summary"]:
            raise HTTPException(409, f"Eval {eval_id} has not been scored yet.")
        return row

    @router.get("/api/evals")
    def list_evals(store: StoreDep) -> list[EvalSummary]:
        return [_summary(r) for r in store.list_evals(100)]

    # Defined before /api/evals/{eval_id} so "compare" isn't taken as an ID.
    @router.get("/api/evals/compare")
    def compare_evals(store: StoreDep, a: str = Query(), b: str = Query()) -> EvalComparison:
        ra, rb = eval_or_404(store, a), eval_or_404(store, b)
        sa, sb = json.loads(ra["summary"]), json.loads(rb["summary"])
        metrics = []
        for m in REPORT_METRICS:
            va, vb = sa.get(m.name, {}).get("mean"), sb.get(m.name, {}).get("mean")
            delta = None if va is None or vb is None else vb - va
            metrics.append(
                MetricDelta(
                    name=m.name,
                    description=m.description,
                    higher_is_better=m.higher_is_better,
                    is_rate=m.is_rate,
                    a=va,
                    b=vb,
                    a_sd=sa.get(m.name, {}).get("sd") or 0.0,
                    b_sd=sb.get(m.name, {}).get("sd") or 0.0,
                    delta=delta,
                    direction=_direction(m, delta),
                )
            )
        ma, mb = _case_means(store, a), _case_means(store, b)
        if _summary(ra).heldout or _summary(rb).heldout:
            ma, mb = {}, {}  # held-out: no case-level changes
        changes = []
        for key in sorted(ma.keys() & mb.keys()):
            m = METRIC_BY_NAME.get(key[1])
            if m is None or not m.higher_is_better or abs(ma[key] - mb[key]) < 1e-9:
                continue  # quality metrics only (higher is better)
            changes.append(
                CaseChange(
                    case_id=key[0],
                    metric=key[1],
                    a=ma[key],
                    b=mb[key],
                    direction="better" if mb[key] > ma[key] else "worse",
                )
            )
        return EvalComparison(a=_summary(ra), b=_summary(rb), metrics=metrics, case_changes=changes)

    @router.get("/api/evals/{eval_id}")
    def get_eval(eval_id: str, store: StoreDep) -> EvalDetail:
        row = eval_or_404(store, eval_id)
        summary = json.loads(row["summary"])
        metrics = [
            MetricStat(
                name=m.name,
                description=m.description,
                higher_is_better=m.higher_is_better,
                is_rate=m.is_rate,
                **{k: summary[m.name][k] for k in ("mean", "sd", "n_cases", "passes")},
            )
            for m in REPORT_METRICS
            if m.name in summary
        ]
        if _summary(row).heldout:  # metrics only
            return EvalDetail(
                **_summary(row).model_dump(),
                skill_hashes=json.loads(row["skill_hashes"] or "{}"),
                metrics=metrics,
                cases=[],
            )
        means = _case_means(store, eval_id)
        runs = defaultdict(list)
        for item in store.eval_items(eval_id):
            run = store.get_run(item["run_id"])
            runs[item["case_id"]].append(
                EvalCaseRun(
                    pass_no=item["pass"],
                    run_id=item["run_id"],
                    status=run["status"] if run else "missing",
                )
            )
        detail_cases = []
        for case_id in json.loads(row["case_ids"]):
            lb = load_labels(case_id)
            detail_cases.append(
                EvalCase(
                    case_id=case_id,
                    scenario=lb.scenario,
                    hard_kind=lb.hard_kind,
                    plan_id=lb.plan_id,
                    runs=sorted(runs[case_id], key=lambda r: r.pass_no),
                    scores={m.name: means.get((case_id, m.name)) for m in metrics},
                )
            )
        return EvalDetail(
            **_summary(row).model_dump(),
            skill_hashes=json.loads(row["skill_hashes"] or "{}"),
            metrics=metrics,
            cases=detail_cases,
        )

    @router.get("/api/evals/{eval_id}/failures")
    def eval_failures(eval_id: str, store: StoreDep, metric: str = Query()) -> EvalFailures:
        if _summary(eval_or_404(store, eval_id)).heldout:
            raise HTTPException(403, "Per-case failures of a held-out eval are hidden.")
        m = METRIC_BY_NAME.get(metric)
        if m is None or metric == "ambiguity_precision":  # derived; no per-case rows
            raise HTTPException(400, f"No per-case metric {metric}")
        rows = [
            FailureRow(
                case_id=r["case_id"],
                pass_no=r["pass"],
                run_id=r["run_id"],
                value=r["value"],
                expected=json.loads(r["expected"]),
                actual=json.loads(r["actual"]),
            )
            for r in store.eval_results(eval_id, metric)
            if _is_failure(m, r["value"])
        ]
        return EvalFailures(
            metric=metric, description=m.description, rows=rows, tally=tally(eval_id, metric, store)
        )

    # ---------------- Trace context ----------------

    @router.get("/api/runs/{run_id}/context")
    def run_context(run_id: str, store: StoreDep) -> RunContext:
        row = store.get_run(run_id)
        if row is None:
            raise HTTPException(404, f"No run {run_id}")
        matches = row["prompt_hash"] == prompt_hash()
        return RunContext(
            prompt_hash=row["prompt_hash"],
            prompt_matches=matches,
            system_prompt=system_prompt(load_skills()) if matches else None,
            task_prompt=TASK_PROMPT.format(case_id=row["case_id"]),
        )

    # ---------------- Calibration ----------------

    @router.get("/api/calibration")
    def get_calibration() -> Calibration:
        """The letters to label, with the owner's labels so far. Never the judge's verdicts."""
        labels = calibration.load_human_labels()
        items = []
        for i in calibration.load_sample():
            case = cases.load_case(i["case_id"])
            letter_in, note, plan_md = cases.read_inputs(case)
            by_id = {s.chunk_id: s for s in parse_plan(plan_md, case.plan_id)}
            cited = [by_id[c] for c in dict.fromkeys(citations(i["letter"])) if c in by_id]
            label = labels.get(i["run_id"])
            items.append(
                CalibrationItem(
                    run_id=i["run_id"],
                    case_id=i["case_id"],
                    plan_name=PLANS[case.plan_id].name,
                    title=cases.title(i["case_id"], letter_in),
                    denial_letter=letter_in,
                    member_note=note,
                    cited_sections=[
                        PlanSection(
                            chunk_id=s.chunk_id,
                            number=s.number,
                            title=s.title,
                            page=s.page,
                            text=s.text,
                        )
                        for s in cited
                    ],
                    letter=i["letter"],
                    label=CalibrationLabel.model_validate(label) if label else None,
                )
            )
        sample_path = calibration.calibration_dir() / "sample.json"
        eval_id = json.loads(sample_path.read_text(encoding="utf-8"))["eval_id"] if items else None
        return Calibration(
            eval_id=eval_id,
            criteria=[CriterionInfo(name=n, description=d) for n, d in CRITERIA.items()],
            items=items,
            labeled=sum(i.label is not None for i in items),
        )

    @router.put("/api/calibration/labels/{run_id}")
    def save_label(run_id: str, body: CalibrationLabel) -> CalibrationLabel:
        try:
            calibration.save_human_label(run_id, body.model_dump(by_alias=True))
        except KeyError:
            raise HTTPException(404, f"{run_id} is not in the calibration sample") from None
        return body

    @router.get("/api/calibration/report")
    def calibration_report(store: StoreDep) -> CalibrationReport:
        r = calibration.report(store)
        if r["labeled"] < r["sample_size"] or not r["sample_size"]:
            # Blind labeling: no judge results until every letter is labeled.
            raise HTTPException(
                409, f"Label all {r['sample_size']} letters first ({r['labeled']} done)."
            )
        return CalibrationReport.model_validate(r)

    return router
