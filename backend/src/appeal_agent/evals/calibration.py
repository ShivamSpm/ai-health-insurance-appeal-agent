"""Judge calibration: compare the LLM judge with the owner's hand labels.

Files in evals/calibration/ (committed, so the calibration is reproducible without
the local run database):
- sample.json: the letters to label, with their text, chosen by a fixed seed.
- labels.json: the owner's pass/fail label and note per letter and criterion.
- report.md: agreement, Cohen's kappa and every disagreement, per criterion.

The judge's verdicts on the sample stay hidden from the labeling UI until every
letter is labeled, so the labels can't be anchored on the judge.
"""

import json
import os
import random
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from appeal_agent.config import REPO_ROOT, settings
from appeal_agent.evals.harness import load_labels
from appeal_agent.evals.judge import CRITERIA, RUBRIC_HASH, cached_verdict, judge_model
from appeal_agent.store import Store

HARD_QUOTA = {"ambiguous": 2, "contradictory": 2, "prompt_injection": 2}
MUST_INCLUDE = {"case-040"}  # the case-040 letter prompted the "Before you send" backlog item


def calibration_dir() -> Path:
    """Overridable with APPEAL_CALIBRATION_DIR (tests use a temporary folder)."""
    override = os.environ.get("APPEAL_CALIBRATION_DIR")
    return Path(override) if override else REPO_ROOT / "evals" / "calibration"


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


# ---------------- Sample ----------------


def choose_cases(candidates: dict[str, list[str]], n: int, seed: int) -> list[str]:
    """Pick n cases from {case_id: [run ids with a letter]}, stratified.

    Hard cases fill HARD_QUOTA per kind (MUST_INCLUDE first). The rest are standard
    cases, taken round-robin over denial types, preferring the plan used least so far.
    """
    rng = random.Random(seed)
    labels = {cid: load_labels(cid) for cid in candidates}
    chosen: list[str] = [c for c in sorted(MUST_INCLUDE) if c in candidates]

    for kind, quota in HARD_QUOTA.items():
        pool = sorted(c for c, lb in labels.items() if lb.hard_kind == kind and c not in chosen)
        rng.shuffle(pool)
        have = sum(labels[c].hard_kind == kind for c in chosen)
        chosen += pool[: max(0, quota - have)]

    by_type: dict[str, list[str]] = defaultdict(list)
    for c in sorted(labels):
        if labels[c].hard_kind is None:
            by_type[labels[c].denial_types[0]].append(c)
    for pool in by_type.values():
        rng.shuffle(pool)
    plan_use = defaultdict(int)
    for c in chosen:
        plan_use[labels[c].plan_id] += 1
    types = sorted(by_type)
    while len(chosen) < n and any(by_type.values()):
        for t in types:
            if len(chosen) >= n or not by_type[t]:
                continue
            pick = min(by_type[t], key=lambda c: plan_use[labels[c].plan_id])
            by_type[t].remove(pick)
            chosen.append(pick)
            plan_use[labels[pick].plan_id] += 1
    return chosen


def make_sample(eval_id: str, store: Store) -> list[dict]:
    """Choose the calibration letters from an eval's runs and write sample.json."""
    cfg = settings()["judge"]
    candidates: dict[str, list[str]] = defaultdict(list)
    for item in store.eval_items(eval_id):
        run = store.get_run(item["run_id"])
        if run is not None and run["letter"]:
            candidates[item["case_id"]].append(item["run_id"])
    rng = random.Random(cfg["calibration_seed"])
    items = []
    for case_id in choose_cases(candidates, cfg["calibration_size"], cfg["calibration_seed"]):
        run_id = rng.choice(sorted(candidates[case_id]))
        items.append(
            {"run_id": run_id, "case_id": case_id, "letter": store.get_run(run_id)["letter"]}
        )
    _write(
        calibration_dir() / "sample.json",
        {"eval_id": eval_id, "seed": cfg["calibration_seed"], "items": items},
    )
    return items


def load_sample() -> list[dict]:
    path = calibration_dir() / "sample.json"
    return json.loads(path.read_text(encoding="utf-8"))["items"] if path.exists() else []


# ---------------- Labels ----------------


def load_human_labels() -> dict[str, dict]:
    """{run_id: {criterion: {"pass": bool, "note": str}}}"""
    path = calibration_dir() / "labels.json"
    return json.loads(path.read_text(encoding="utf-8"))["labels"] if path.exists() else {}


def save_human_label(run_id: str, label: dict) -> None:
    if run_id not in {i["run_id"] for i in load_sample()}:
        raise KeyError(run_id)
    labels = load_human_labels()
    labels[run_id] = {c: label[c] for c in CRITERIA}
    _write(
        calibration_dir() / "labels.json",
        {"updated_at": datetime.now(UTC).isoformat(timespec="seconds"), "labels": labels},
    )


# ---------------- Agreement ----------------


def cohens_kappa(human: list[bool], judge: list[bool]) -> float | None:
    """Agreement beyond chance for two raters on binary labels. None when undefined
    (both raters gave the same single answer to every item)."""
    n = len(human)
    if n == 0:
        return None
    po = sum(h == j for h, j in zip(human, judge, strict=True)) / n
    ph, pj = sum(human) / n, sum(judge) / n
    pe = ph * pj + (1 - ph) * (1 - pj)
    return None if pe == 1 else (po - pe) / (1 - pe)


def report(store: Store) -> dict:
    """Per-criterion agreement between the owner's labels and the cached judge verdicts."""
    sample, labels = load_sample(), load_human_labels()
    bar = settings()["judge"]["agreement_bar"]
    verdicts = {i["run_id"]: cached_verdict(store, i["case_id"], i["letter"]) for i in sample}
    labeled = [i for i in sample if i["run_id"] in labels]
    both = [i for i in labeled if verdicts[i["run_id"]]]
    criteria = {}
    for c in CRITERIA:
        h = [labels[i["run_id"]][c]["pass"] for i in both]
        j = [verdicts[i["run_id"]][c]["pass"] for i in both]
        agreement = sum(a == b for a, b in zip(h, j, strict=True)) / len(both) if both else None
        criteria[c] = {
            "n": len(both),
            "agreement": agreement,
            "kappa": cohens_kappa(h, j),
            "human_pass_rate": sum(h) / len(h) if h else None,
            "judge_pass_rate": sum(j) / len(j) if j else None,
            "trusted": agreement is not None and agreement >= bar,
            "disagreements": [
                {
                    "run_id": i["run_id"],
                    "case_id": i["case_id"],
                    "human": labels[i["run_id"]][c]["pass"],
                    "human_note": labels[i["run_id"]][c].get("note", ""),
                    "judge": verdicts[i["run_id"]][c]["pass"],
                    "judge_reason": verdicts[i["run_id"]][c]["reason"],
                }
                for i in both
                if labels[i["run_id"]][c]["pass"] != verdicts[i["run_id"]][c]["pass"]
            ],
        }
    return {
        "judge_model": judge_model(),
        "rubric_hash": RUBRIC_HASH,
        "agreement_bar": bar,
        "sample_size": len(sample),
        "labeled": len(labeled),
        "judged": sum(v is not None for v in verdicts.values()),
        "complete": bool(sample) and len(both) == len(sample),
        "criteria": criteria,
    }


def render_report(r: dict) -> str:
    pct = lambda v: "n/a" if v is None else f"{v:.0%}"  # noqa: E731
    num = lambda v: "n/a" if v is None else f"{v:.2f}"  # noqa: E731
    lines = [
        "# Judge calibration",
        "",
        f"- **Judge:** `{r['judge_model']}` | **Rubric:** `{r['rubric_hash']}`",
        f"- **Letters:** {r['sample_size']} sampled, {r['labeled']} labeled by the owner, "
        f"{r['judged']} judged",
        f"- **Trust bar:** {r['agreement_bar']:.0%} agreement per criterion",
        "",
        "| Criterion | Agreement | Kappa | Owner pass rate | Judge pass rate | Trusted |",
        "|---|---|---|---|---|---|",
    ]
    for c, v in r["criteria"].items():
        lines.append(
            f"| `{c}` | {pct(v['agreement'])} ({v['n']}) | {num(v['kappa'])} | "
            f"{pct(v['human_pass_rate'])} | {pct(v['judge_pass_rate'])} | "
            f"{'yes' if v['trusted'] else 'no'} |"
        )
    lines += [
        "",
        "Kappa is agreement beyond chance (1 = perfect, 0 = no better than chance). "
        "It is n/a when both raters gave the same answer to every letter.",
    ]
    for c, v in r["criteria"].items():
        if v["disagreements"]:
            lines += ["", f"## Disagreements: `{c}`", ""]
            for d in v["disagreements"]:
                lines += [
                    f"- **{d['case_id']}** (`{d['run_id']}`): owner "
                    f"{'pass' if d['human'] else 'fail'}, judge {'pass' if d['judge'] else 'fail'}",
                    f"  - Owner: {d['human_note'] or '(no note)'}",
                    f"  - Judge: {d['judge_reason']}",
                ]
    return "\n".join(lines) + "\n"


def write_report(store: Store) -> Path:
    path = calibration_dir() / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_report(report(store)), encoding="utf-8", newline="\n")
    return path
