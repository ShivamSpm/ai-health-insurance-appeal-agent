"""Request and response models. The frontend's TypeScript types are generated from these.

Responses never include eval labels: the workspace shows what the agent saw and did.
"""

import json
import sqlite3
from typing import Literal

from pydantic import BaseModel, Field

from appeal_agent.agent.outputs import Findings

PlanId = Literal["ppo", "hmo", "epo"]
RunStatus = Literal["running", "completed", "failed", "step_limit", "error"]


class PlanSection(BaseModel):
    chunk_id: str
    number: str
    title: str
    page: int
    text: str


class CaseSummary(BaseModel):
    case_id: str
    source: Literal["dataset", "user"]
    plan_id: str
    plan_name: str
    title: str
    run_count: int
    latest_status: RunStatus | None


class CaseDetail(BaseModel):
    case_id: str
    source: Literal["dataset", "user"]
    plan_id: str
    plan_name: str
    title: str
    denial_letter: str
    member_note: str
    plan_sections: list[PlanSection]


class NewCase(BaseModel):
    plan_id: PlanId
    denial_letter: str = Field(min_length=50, max_length=20_000)
    member_note: str = Field(default="", max_length=5_000)
    title: str | None = Field(default=None, max_length=120)


class EvidenceInfo(BaseModel):
    id: str
    name: str
    description: str


class ModelOption(BaseModel):
    id: str
    role: Literal["agent", "agent_cheap"]
    priced: bool


class StartRun(BaseModel):
    model: str | None = Field(
        default=None, description="Model ID; default is the main agent model."
    )


class RunSummary(BaseModel):
    id: str
    case_id: str
    model: str
    status: RunStatus
    error: str | None
    started_at: str
    finished_at: str | None
    llm_calls: int
    prompt_tokens: int
    completion_tokens: int
    cached_tokens: int
    cost_usd: float | None
    latency_ms: int
    loaded_skills: list[str]
    retrieved: list[str]
    findings: Findings | None
    letter: str | None

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "RunSummary":
        return cls(
            **{
                k: row[k]
                for k in cls.model_fields
                if k not in ("findings", "loaded_skills", "retrieved")
            },
            loaded_skills=json.loads(row["loaded_skills"] or "[]"),
            retrieved=json.loads(row["retrieved"] or "[]"),
            findings=Findings.model_validate_json(row["findings"]) if row["findings"] else None,
        )


class Step(BaseModel):
    idx: int
    kind: Literal["llm", "tool"]
    name: str | None
    input: str | None
    output: str | None
    reasoning: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    cached_tokens: int | None
    cost_usd: float | None
    latency_ms: int | None
    invalid: bool
    started_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> "Step":
        return cls(**{k: row[k] for k in cls.model_fields})


class RunDetail(RunSummary):
    steps: list[Step]


class DraftVersion(BaseModel):
    version: int = Field(description="0 is the agent's letter; 1, 2, ... are saved edits.")
    source: Literal["agent", "user"]
    text: str
    created_at: str | None


class NewDraft(BaseModel):
    text: str = Field(min_length=1, max_length=50_000)


# ---------------- Evals ----------------


class MetricStat(BaseModel):
    name: str
    description: str
    higher_is_better: bool | None
    is_rate: bool
    mean: float | None
    sd: float
    n_cases: int | None
    passes: list[float | None]


class EvalSummary(BaseModel):
    id: str
    name: str | None
    model: str
    created_at: str
    scored_at: str | None
    repeats: int
    n_cases: int
    total_cost_usd: float | None
    git_sha: str | None
    prompt_hash: str | None
    labels_hash: str | None
    # Held-out evals show metrics only: no per-case rows, failures or case-level changes.
    heldout: bool = False


class EvalCaseRun(BaseModel):
    pass_no: int
    run_id: str
    status: RunStatus | Literal["missing"]


class EvalCase(BaseModel):
    case_id: str
    scenario: str
    hard_kind: str | None
    plan_id: str
    runs: list[EvalCaseRun]
    scores: dict[str, float | None] = Field(description="Mean per metric across passes.")


class EvalDetail(EvalSummary):
    skill_hashes: dict[str, str]
    metrics: list[MetricStat]
    cases: list[EvalCase]


class FailureRow(BaseModel):
    case_id: str
    pass_no: int
    run_id: str
    value: float | None
    expected: object
    actual: object


class EvalFailures(BaseModel):
    metric: str
    description: str
    rows: list[FailureRow]
    tally: str


class MetricDelta(BaseModel):
    name: str
    description: str
    higher_is_better: bool | None
    is_rate: bool
    a: float | None
    b: float | None
    a_sd: float
    b_sd: float
    delta: float | None
    direction: Literal["better", "worse", "same"] | None


class CaseChange(BaseModel):
    case_id: str
    metric: str
    a: float
    b: float
    direction: Literal["better", "worse"]


class EvalComparison(BaseModel):
    a: EvalSummary
    b: EvalSummary
    metrics: list[MetricDelta]
    case_changes: list[CaseChange]


class RunContext(BaseModel):
    prompt_hash: str | None
    prompt_matches: bool = Field(description="True if the run used today's system prompt.")
    system_prompt: str | None = Field(description="Shown only when the hash matches.")
    task_prompt: str


# ---------------- Calibration ----------------


class CriterionInfo(BaseModel):
    name: str
    description: str


class CriterionLabel(BaseModel):
    passed: bool = Field(alias="pass")
    note: str = Field(default="", max_length=1_000)

    model_config = {"populate_by_name": True}


class CalibrationLabel(BaseModel):
    grounded: CriterionLabel
    addresses_reason: CriterionLabel
    no_invented_facts: CriterionLabel


class CalibrationItem(BaseModel):
    run_id: str
    case_id: str
    plan_name: str
    title: str
    denial_letter: str
    member_note: str
    cited_sections: list[PlanSection]
    letter: str
    label: CalibrationLabel | None


class Calibration(BaseModel):
    eval_id: str | None
    criteria: list[CriterionInfo]
    items: list[CalibrationItem]
    labeled: int


class Disagreement(BaseModel):
    run_id: str
    case_id: str
    human: bool
    human_note: str
    judge: bool
    judge_reason: str


class CriterionAgreement(BaseModel):
    n: int
    agreement: float | None
    kappa: float | None
    human_pass_rate: float | None
    judge_pass_rate: float | None
    trusted: bool
    disagreements: list[Disagreement]


class CalibrationReport(BaseModel):
    judge_model: str
    rubric_hash: str
    agreement_bar: float
    sample_size: int
    labeled: int
    judged: int
    complete: bool
    criteria: dict[str, CriterionAgreement]
