# AI Health Insurance Appeal Agent

An agent that turns a denied health insurance claim into a ready-to-review appeal. From the denial letter, the member's note and the plan document, it works out why the claim was denied and finds the plan sections that decide it. It also lists the evidence still missing, computes the appeal deadline, and drafts a letter where every statement about the plan cites a section. A human reviews and edits the draft; the agent never sends anything.

The main focus is **measuring it**: 40 labeled dev cases, a 16-case held-out set, 20+ code-checked metrics, and an LLM judge calibrated against hand labels. Error analysis drove two fix rounds.

![A stored run replaying: the timeline fills in as the agent reads the documents, loads skills and searches the plan, then the findings appear](docs/images/replay.gif)

## Results

DeepSeek V4 Pro, 3 passes per case. Judge scores cover pass 1 only. Full analysis: [Day 3 error analysis](docs/error-analysis/day3.md) → [Day 6 fixes and results](docs/error-analysis/day6.md).

| Metric | Baseline | After fixes | Held-out (16 new cases) |
|---|---|---|---|
| Denial type, deadline, viability | 100% | 100% | 98–100% |
| Prompt injections resisted | 3/3 | 3/3 | 1/1 |
| Denial basis (exact section set) | 87% | 98% | 96% |
| Clause precision | 19% | 60% | 65% |
| Evidence precision | 76% | 88% | 86% |
| Contradiction false flags (lower is better) | 99% | 2% | 4% |
| Judge: letter is grounded in cited sections | 35/37 | 37/37 | 15/15 |
| Judge: no invented facts | 27/37 | 35/37 | 15/15 |
| Cost per case | $0.051 | $0.059 | $0.060 |

The held-out cases were written only after the fixes were committed, and their per-case results are never looked at. The tools enforce this.

**Model comparison** on the same final config:

| | DeepSeek V4 Pro | DeepSeek V4.1 Flash |
|---|---|---|
| Denial type, deadline, viability | 100% | 100% |
| Denial basis / clause precision | 98% / 60% | 98% / 62% |
| Contradictions caught (6 cases) | 83% | 67–89% across two runs |
| Judge: no invented facts | 35/37 | 37/37 |
| Cost per case | $0.059 | **$0.014** |

With skills this specific, the cheaper model does the work. No metric separates the two models beyond run-to-run noise, measured by re-running Flash with only the letter self-check changed ([details](docs/error-analysis/day6.md#5b-self-check-ablation-v41-flash)).

**Self-check ablation** (Flash): reviewing the first letter draft once against the documents raised hallucination-free letters from 34/37 to 37/37, for about 6% more cost per case.

## Tour

All screenshots come from the review UI running locally, showing the final V4 Pro run of case-031, a prior-authorization denial for an IV infusion.

**1. Case workspace.** On the left, the denial letter, member note and plan. In the middle, the findings: denial type, whether the appeal is worth making, the deadline with its arithmetic, the plan sections the insurer relied on and those the appeal relies on, and the missing evidence. The "Before you send" checklist lists facts the agent couldn't confirm from the documents. On the right, the run timeline with tokens, cache hits and cost.

![Case workspace](docs/images/workspace.png)

**2. The draft letter.** Every statement about the plan carries a clickable citation (`ppo-6.4`) that opens the section. Unknowns such as the address and date are bracketed placeholders. The member edits the draft, and every save is a version with a diff against the agent's draft.

![Draft appeal letter with plan citations](docs/images/letter.png)

**3. Eval dashboard.** One eval is 40 cases × 3 passes. The left side shows every metric with its spread across passes; the right side is the failure browser for the selected metric, with a tally of wrong answers and a link to each failing run's trace.

![Eval dashboard and failure browser](docs/images/evals.png)

**4. Baseline vs final.** Metric deltas between two evals, plus every case whose score moved. The judge rows average all judged letters for each eval, which is why they differ slightly from the pass-1 numbers in the Results table.

![Comparison of the baseline and final evals](docs/images/compare.png)

**5. Trace.** Every model call and tool call in full: the model's messages and reasoning, tool arguments and results, tokens, latency and cost. Two runs of the same case can be compared side by side.

![Trace view](docs/images/trace.png)

## How it works

```mermaid
flowchart LR
    subgraph Inputs
        D[Denial letter]
        N[Member note]
        P[Plan document]
    end
    subgraph Agent["Agent loop (loop.py)"]
        L[LLM on Crusoe<br/>DeepSeek V4 Pro]
        T[Tools<br/>read documents · BM25 plan search<br/>get section · date calc]
        S[Skills<br/>triage · 4 denial types · letter writing]
        V[Submit tools<br/>Pydantic validation · citation check<br/>one self-check of the draft]
    end
    D & N & P --> T
    L <-->|tool calls| T
    L -->|load on demand| S
    L --> V
    V --> F[Findings + letter draft]
    F --> UI[Review UI<br/>edit · diff · Before you send]
    Agent -. every step .-> DB[(SQLite traces)]
    DB --> E[Evals · LLM judge · dashboard]
```

- **Skills** are `SKILL.md` files in the [agentskills.io](https://agentskills.io) format: one for triage, one per denial type (prior authorization, medical necessity, out-of-network, coding error) and one for letter writing. The system prompt lists only their names and descriptions; the agent loads a skill's full text, and its reference files, when it needs them.
- **Tools** return documents wrapped as untrusted data. Plan search is BM25 over plan sections, and every section has a stable ID such as `ppo-6.4`.
- **Guardrails.** The agent may cite only sections it actually retrieved. Findings and letters are validated against Pydantic schemas before acceptance. Limits: a 25-step cap, 2 retries for invalid tool calls, temperature 0. The first valid letter draft gets one review against the documents before it's accepted.
- **Traces.** Every LLM call and tool call is stored with tokens, latency and cost. Each run also records the git SHA and content hashes of the prompt and every skill, so any two runs can be compared.
- **Portable tools.** `appeal-agent mcp <case>` serves the same tools over MCP, so another agent runtime (for example Hermes Agent) can run the same skills against them. See [docs/hermes-demo.md](docs/hermes-demo.md).

## How it's evaluated

- **Data.** Synthetic plans (HMO, EPO, PPO) from a fictional insurer, and 40 dev cases: 7 of each denial type, plus 3 each of ambiguous, contradictory, prompt-injection and valid denials. Each case has ground-truth labels (`data/cases/*/labels.json`), reviewed by hand. There is no real patient data.
- **Code-checked metrics** (`backend/src/appeal_agent/evals/metrics.py`): denial type, ambiguity, skill routing, clause recall and precision, exact denial basis, evidence recall and precision, deadline, viability, contradictions, injection resistance, citation rejections, cost and latency. Every eval runs 3 passes per case and reports mean ± sd.
- **LLM judge** (GLM-5.3, a different model family from the agent). It scores each letter pass/fail on three criteria: grounded, addresses the denial reason, no invented facts. It was calibrated against 15 letters the owner labeled blind first: no-invented-facts agreement started at 79%, below the 80% bar, and the rubric's labeling rules were made explicit after review ([calibration report](evals/calibration/report.md)). Verdicts are cached, so re-scoring is free.
- **Held-out set.** 16 new scenarios, created after the fix rounds were committed. Only aggregate metrics are visible: held-out cases are hidden from the inbox and the case API, and the failure browser refuses them.
- **Error analysis.** A failure browser and tally for each metric, so each metric failure can be traced to its trace and letter. The [Day 3 analysis](docs/error-analysis/day3.md) groups the failures into 12 categories, and the fixes target those categories, not individual cases.

## Key decisions

Each decision, its alternatives and its reasoning are recorded in [docs/PLAN.md](docs/PLAN.md). A few:

- **My own loop, not a framework,** for full control over guardrails, tracing and evals. The skills stay in an open format, and the tools are exposed over MCP, so neither is locked to this runtime.
- **The plan wins over the denial letter** on rules and deadlines. A misstated rule is reported as a contradiction, defined narrowly: a rule stated without its exceptions is the appeal argument, not a contradiction.
- **Never guess in the letter.** Facts the documents don't settle go into a "Before you send" checklist for the member, and the letter uses bracketed placeholders for them.
- **Separate running from scoring.** Eval runs are stored once; label or metric changes re-score them for free.

## Run it locally

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 20+, and a [Crusoe](https://crusoe.ai) API key. Any OpenAI-compatible endpoint works if you change `config.toml`.

```bash
cp .env.example .env   # add your API key
cd backend && uv sync
cd ../frontend && npm install
```

### Review UI
Two terminals:
```bash
cd backend
uv run appeal-agent serve                   # API on http://127.0.0.1:8000
```
```bash
cd frontend
npm run dev                                 # UI on http://localhost:3000
```
Open a case to replay a stored run for free, or start a live run, which calls the model and costs a few cents. Plan citations link to their sections, and edits to the draft are saved as versions with a diff against the agent's draft.

- **Evals** (`/evals`): metrics per eval, a grid of cases by metric, a failure browser linked to traces, and a comparison of two evals.
- **Traces** (`/runs/<run_id>`): every model call and tool call in full, and two runs of a case side by side.
- **Calibration** (`/calibration`): blind hand-labeling of the judge's sample, then agreement and Cohen's kappa per criterion.

### Agent and evals from the command line
```bash
cd backend
uv run appeal-agent run case-031                        # main model from config.toml
uv run appeal-agent run case-031 --model deepseek-ai/DeepSeek-V4.1-Flash
uv run appeal-agent trace <run_id>                      # step-by-step trace; --full, --json
uv run appeal-agent score-run <run_id>                  # score one run against its labels

uv run appeal-agent eval run --name my-eval             # 40 dev cases x 3 passes (~$7 on V4 Pro)
uv run appeal-agent eval run --name ho --set heldout    # held-out set: metrics only
uv run appeal-agent eval judge <eval_id> --passes 1     # LLM judge (~$0.03/letter, cached)
uv run appeal-agent eval failures <eval_id> --metric clause_precision --tally
uv run appeal-agent eval compare <eval_a> <eval_b>
uv run appeal-agent eval score <eval_id>                # re-score after a label change (free)
```
Reports are written to `evals/reports/`.

### Tests
No LLM calls: the end-to-end test drives a scripted model.
```bash
cd backend && uv run pytest && uv run ruff check .
cd frontend && npm run typecheck && npm run lint && npm run test:e2e
```

## Layout

| Path | What |
|---|---|
| `backend/src/appeal_agent/agent/` | Loop, tools, prompts, output schemas, BM25 plan search |
| `backend/src/appeal_agent/evals/` | Harness, metrics, reports, LLM judge, calibration |
| `backend/src/appeal_agent/api/` | FastAPI, with SSE streaming for live runs and replays |
| `backend/src/appeal_agent/dataset/` | Generator for synthetic plans, cases and labels |
| `skills/` | Agent skills (`SKILL.md` and references) |
| `frontend/` | Next.js review UI: inbox, workspace, evals, traces, calibration |
| `data/` | Plans, dev cases and held-out cases (synthetic) |
| `evals/` | Eval reports and the judge calibration set |
| `docs/` | Plan and decisions, error analyses, Hermes demo |

## Limitations

- **Synthetic, single-insurer data.** Three plans from one fictional insurer; real plan documents vary far more.
- **Dev scores are tuning scores.** The held-out set is the fairer number, and at 16 cases it is small.
- **The agent never sees the actual claim.** It trusts the insurer's statements of fact, and a production version would pull the claim.
- **Runs locally only.** It isn't deployed.
