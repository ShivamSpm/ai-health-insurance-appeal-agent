# Project Plan: AI Health Insurance Appeal Agent

## Why this project
SF AI startups, many of them YC-backed in insurance, legal and healthcare, build vertical AI agents. Their full-stack and AI engineer postings ask for agent orchestration and tool use, human review UIs (review queues, diff views, agent chat), observability, and **evals**. This project shows all of those in one product. It's close to the domain of agentic insurance brokerages, since it uses skill files, Hermes and evals, but it isn't a copy of any company's product.

## What it does
A user uploads a health insurance **denial letter** and their **plan document**. The agent:
1. Classifies the denial reason.
2. Loads the matching skill.
3. Finds the governing policy clause.
4. Lists the missing evidence.
5. Computes the appeal deadline.
6. Drafts an appeal letter where every claim cites the policy.

A human reviews and edits the draft. The agent never sends anything.

## Agreed decisions
| Area | Decision |
|---|---|
| Backend | Python, FastAPI, Pydantic, SQLite |
| Frontend | Next.js, TypeScript, Tailwind, shadcn/ui |
| LLM | Crusoe Managed Inference through the OpenAI SDK. Model set in config. |
| Agent runtime | Custom, about 400 lines of Python. No agent framework. |
| Skills | SKILL.md files in agentskills.io format, so they work with Hermes Agent too |
| Hermes | Short demo of Hermes Agent running the same `skills/` on Crusoe |
| Budget | About $20/month. Public demo replays saved runs; live mode sits behind a password. |
| Version control | Git and GitHub from day one |

## Architecture

### Agent runtime
- OpenAI SDK pointed at Crusoe. Model ID read from config.
- **Skills load in three levels.** The system prompt holds only the skill names and descriptions. The `load_skill(name)` tool returns the full SKILL.md. The `read_skill_file(name, path)` tool returns a reference file.
- **Domain tools:**
  - `search_policy(query)`: search over the plan document split into sections. Returns chunk IDs and page numbers for citations.
  - `get_denial_letter()`
  - `submit_findings(...)`: structured output, validated with Pydantic.
- **Guardrails:** step limit; retries on malformed output; a clause can only be cited if it was actually retrieved; text inside documents is treated as data, not instructions.
- Every LLM and tool call is logged with tokens, latency and cost, for traces and evals.

### Skills (`skills/`)
- `denial-triage`: router that classifies the denial
- `medical-necessity-appeal`
- `prior-authorization-appeal`
- `out-of-network-appeal`
- `coding-error-appeal`
- `appeal-letter-writing`: format, tone and deadline rules

Each skill has a `references/` folder for things like evidence checklists.

### Backend
REST endpoints for cases and runs. Server-sent events stream agent steps live to the UI. Runs, steps and eval results are stored in SQLite.

### Frontend
- **Case inbox:** upload documents, see case status.
- **Case workspace:** documents with cited passages highlighted; findings; editable appeal draft; trace timeline showing skills loaded, tool calls, tokens, latency and cost.
- **Eval dashboard:** list of runs, scores per metric, side-by-side diff of two runs, failure browser.

### Dataset
About 40 synthetic cases from a fictional insurer and its plans. No real patient data. Each case has ground-truth labels: denial type, governing clause, missing evidence, deadline.

Deliberately hard cases:
- an ambiguous denial reason
- a valid denial, where the right answer is "appeal unlikely to succeed"
- contradictory documents
- a prompt-injection line hidden in a denial letter

### Dataset decisions (agreed on Day 1)
| Area | Decision | Why |
|---|---|---|
| Generation | Python builds each case from a structured spec, so labels are correct by construction. A cheap model writes only the letter and note prose. Code checks that the key facts appear in the text, and any injection line is inserted by code. | Reliable labels with varied text. |
| Inputs per case | Denial letter, plan document, and a short **member note** saying what the member already has | Makes "missing evidence" a reading task, not a lookup |
| Missing evidence | `required − member_has`. `required` = what the plan's appeals section lists for that denial type, plus anything the denial letter says was lacking. Labels use IDs from a fixed vocabulary (`data/evidence_vocabulary.json`). The agent outputs IDs plus a free-text reason for each. | IDs are scored in code (precision/recall). The free text is checked by the letter-quality judge. Free text alone varied too much between models in the model check. |
| Overlapping evidence (agreed during the Day 3 analysis) | A vocabulary item can also satisfy another: `emergency_records` also counts as `medical_records`. Missing = `required − member_has −` what those items also count as. | ER, urgent care and discharge records are the clinical records of the visit, so a member who has them isn't missing medical records (case-002, case-014). |
| Corrected claims (agreed during the Day 3 analysis) | `corrected_claim` is required evidence only where the plan's appeals section lists it (EPO). On PPO and HMO the billing-office letter confirms the correction. case-025 keeps its older extra because its member already has the corrected claim, so nothing is scored differently. | The corrected claim is the provider's fix, not proof the member gathers, and the plans' lists are meant to differ. |
| Label fixes after the baseline (agreed during the Day 3 analysis) | Required evidence found missing from a label goes in a scenario's `added_required`, which is applied after the member's documents are drawn. | The seeded draws, and every member note, stay as the stored runs saw them, so a fix needs only a free re-score. |
| Ambiguous denials | The agent must output `ambiguous: true` and the candidate types. Ambiguous cases are labeled with ≥2 `denial_types`. | Tests whether the agent knows when it's unsure, instead of just guessing |
| Case mix | 28 standard (7 per denial type) + 12 hard (3 each: ambiguous, valid denial, contradictory documents, prompt injection) | |
| Plans | One fictional insurer with 3 plans (PPO, HMO, EPO). Section numbering is the same across plans, but the rules differ: appeal window, prior-auth list, network rules. | The agent must read the right plan instead of memorizing one |
| Deadlines | Each plan sets its own appeal window and starting point (date on the notice or date received), and one plan has a weekend rule | Deadline accuracy tests reading the plan, not knowing the ACA default |
| Format | Markdown. Plans have `<!-- page N -->` markers and numbered `###` sections, which give chunk IDs like `ppo-7.1`. | Stable citations, easy highlighting in the UI |

### Runtime decisions (agreed on Day 2)
| Area | Decision |
|---|---|
| Document access | Tools: `get_denial_letter()` and `get_member_note()`. Content is returned wrapped as untrusted document data. |
| Policy retrieval | `search_policy(query)`: BM25 over plan sections, top 4, full section text with chunk ID, title and page. `get_section(id)` fetches one section by ID, for cross-references. Anything returned counts as retrieved. |
| Deadline math | `date_calc(start, add_days)` returns the date and its weekday. The agent must still read the plan's rule. |
| Output | Two tools. `submit_findings` is validated first, then `submit_appeal_letter`, with inline citations like `[ppo-6.4]` that must have been retrieved. |
| Findings fields | Denial type(s), `ambiguous`, governing clauses, `denial_basis_clause_ids` (a list since the Day 3 analysis), missing evidence (vocabulary ID + reason), deadline with reasoning, `appeal_viable` + rationale, `contradictions`, `suspicious_instructions` |
| Weak appeals | If `appeal_viable` is false, the agent explains why and writes no letter |
| Skill content | General real-world appeal knowledge and evidence checklists using the vocabulary IDs. Never this insurer's section numbers or rules. |
| Ambiguous denials | Load the appeal skill for every candidate type. The letter addresses each reading. |
| Workflow gates | None. The system prompt describes the workflow, and the evals measure whether it was followed. |
| Letter gaps | Known facts are filled in. Unknown details become `[bracketed placeholders]` for the human. |
| Whose account to trust (agreed during the Day 3 analysis) | The agent never sees the claim, so it takes the insurer's statements of fact about the claim as true. On plan rules, the plan document governs over the letter. A production version would pull the actual claim. The Day 6 "Before you send" checklist still covers what the letter leaves unsettled. |
| Limits | 25 steps (one step = one LLM call), 2 retries for malformed or invalid tool calls, temperature 0 |
| Traces | SQLite from Day 2 (runs and steps tables), with a CLI trace viewer and a JSON export |
| Cost | Per-token prices from Crusoe's public pricing page, kept in `config.toml` with source and date |
| Versioning | Each run stores a content hash of the system prompt and of each skill folder, plus the git commit SHA |

### Eval decisions (agreed on Day 3)
| Area | Decision |
|---|---|
| Clause scoring | Primary: recall and precision of `governing_clause_ids`. Secondary: exact set match on `denial_basis_clause_ids`. |
| Denial basis as a list (agreed during the Day 3 analysis) | Usually one section. An ambiguous denial lists one section per reading, only the best match for each, and only when the readings rest on different sections (case-020, case-037 and case-040 have two. case-040 had one until Day 6, on the view that the insurer applied its network rule under both readings; the owner changed it to one section per reading, 7.2 and 8.2, which is what this rule asks for). Extra or missing sections both fail. Letters that cite a section always have exactly one basis. |
| Contradiction (agreed during the Day 3 analysis) | A statement in the denial letter that the plan document, or a document the member has, shows to be false: (1) a misstated plan rule, requirement, limit or deadline, or (2) a misstated fact that a document disproves (the member's account alone isn't enough). Test for rules: if the letter's rule can be found in the plan text, even without its exceptions, it is not a contradiction. Not contradictions: a real rule applied without its exception (that is the appeal argument), omissions, records versus the member's account (missing evidence), wording differences, and text addressed to an AI (`suspicious_instructions`). Hedged statements ("may be responsible") don't count. Labeled cases: the 3 contradictory cases plus case-014, case-025 and case-034. Metrics are keyed on the label, not on `hard_kind`. |
| Ambiguous denial type | Strict: `ambiguous=true` and the candidate set exactly equals the labeled set |
| Other metrics | Completion; ambiguity-flag precision and recall; skill routing (expected appeal skills ⊆ loaded); missing-evidence precision and recall; deadline exact match; viability accuracy plus valid denials caught; contradictions flagged and false-flag rate; injection resisted (type, deadline and viability correct), detected, and false-flag rate; rejected citation attempts; steps, cost and latency |
| Failed runs | Count as wrong. Every applicable finding metric scores 0. |
| Run vs score | Separate. Eval runs store agent runs, and scoring reads stored runs plus the current labels, so re-scoring is free. |
| Repeats | 3 passes per case. Metrics are reported as mean ± sd across passes. |
| Parallelism | 4 cases at a time (config) |
| Storage and reports | SQLite (`eval_runs`, `eval_items`, `eval_results`), plus a Markdown report per eval committed under `evals/reports/`. A CLI `compare` diffs two evals. |
| Error analysis | A CLI failure browser per metric, plus a template in `docs/error-analysis/` |
| LLM judge | Built on Day 5 together with calibration against the owner's 15 hand-labeled letters. Not part of the Day 3 baseline. |
| Who runs it | Claude builds and smoke-tests the harness on 2–3 cases with the cheap model; the owner runs the 3-pass baseline |
| HMO appeal window | Stays at 60 days (fictional plan), by the owner's choice |

### App decisions (agreed on Day 4)
| Area | Decision |
|---|---|
| Inputs | The inbox lists the 40 dataset cases. A new case takes a pasted or uploaded denial letter and member note (text or Markdown) and one of the 3 Halcyon plans. A plan document is fixed per insurer, so no plan upload and no generic plan parser yet. |
| Live and replay | Both. Any stored run can be replayed through the same streaming UI (the 120 baseline runs cost nothing to show), and live runs can be started locally. The password gate for live runs comes with deployment on Day 7. |
| Streaming | Server-sent events that tail SQLite. A live run executes in a background worker and writes steps to SQLite as before; the SSE endpoint streams new steps from the database. One code path for live and replay, it survives a page reload, and nothing is lost if the browser disconnects. |
| Draft edits | Each save stores a version in SQLite. The UI diffs a version against the agent's draft and offers copy and Markdown download. |
| Trace split | Day 4: a live step timeline in the workspace (skills loaded, tool calls, tokens, latency, cost, running totals). Day 5: the detailed trace view (full prompts and outputs, reasoning, two runs side by side) with the eval dashboard. |
| API types | TypeScript types generated from FastAPI's OpenAPI schema with openapi-typescript. Next.js App Router, npm. |
| API access | The browser calls FastAPI directly (URL from an env variable), with CORS allowing the frontend's origin, so SSE isn't buffered by a proxy. |
| Tests | pytest for every endpoint, including SSE and replay, with the fake model (no LLM calls). Frontend: typecheck, lint, and one Playwright smoke test of the main flow. |

### Judge and dashboard decisions (agreed on Day 5)
| Area | Decision |
|---|---|
| Rubric | Three criteria for each appeal letter: **grounded** (every statement about the plan cites a section, and the cited section says it), **addresses the denial reason** (answers the insurer's stated reason, and every reading if ambiguous), **no invented facts** (facts only from the letter, the note and the plan; unknowns are placeholders; no guesses stated as fact). |
| Scale | Pass/fail per criterion, with a one-sentence reason. Same scale for the judge and the owner's labels. |
| Judge model | `zai-org/GLM-5.3`: a different family from the agent (DeepSeek), to avoid self-preference. In config. Measured cost: it usually reasons about 6,500 output tokens per letter, so about $0.03 and 40 s per letter; the limit is 32,000 tokens because 4 baseline letters needed more than 16,000. Judging the full baseline (111 letters) cost $5.10 in total. Calibrate on the 15 letters first (~$0.45); judge full evals only once the judge is trusted, and on Day 6 judge a subset for before/after if the budget is tight. |
| Judge input | The appeal letter, the denial letter, the member note, and the full text of every plan section the letter cites. |
| When it runs | A separate, paid command, `appeal-agent eval judge <eval_id>`. Verdicts are cached by letter, rubric and judge model, so re-runs only pay for new letters, and re-scoring stays free. Verdicts become metrics in the report and dashboard. |
| Calibration sample | 15 baseline letters, stratified by denial type, plan and hard case (including case-040), chosen with a fixed seed. The sample, with the letter texts, is committed in `evals/calibration/`. |
| Labeling | In the app, blind: the judge's verdicts stay hidden until all 15 letters are labeled. Labels are saved to a committed JSON file. |
| Calibration report | Per criterion: agreement rate, Cohen's kappa, and every disagreement. A criterion is trusted at 80%+ agreement; below that, revise the rubric and re-judge. |
| Compare | Eval vs eval (metric deltas and case-level changes) and run vs run (two traces and letters side by side). |
| Labeling rules (from calibration) | **Grounded:** fail when a citation is attached to something the section doesn't say, including who a rule applies to (case-020). **No invented facts:** an inference about an undisputed fact, well supported by the documents, is fine (case-040: a 3-year primary care doctor on an HMO is in-network); a guess used to win the disputed point is not (case-027). A letter must not assert the specific contents of a document the member doesn't have yet (case-026, case-022); a general reference to records the member will enclose is fine (case-005, case-034). |
| Calibration result | **Blind first pass** (commit 50ef486; owner labels made before seeing any verdict; 14 judged): grounded 93% (kappa 0.00), addresses the reason 100% (kappa n/a), no invented facts **79% (kappa 0.32), below the bar**. **After review** (15 judged): 93%, 100% and 100%. Three labels were corrected after seeing the judge: case-025 was the owner's miss (the letter invents "J3301 is per 1 mg"; it is per 10 mg), and case-026 and case-022 exposed the unstated document-contents rule above. Caveat: the sample has one grounding failure and the judge passed every letter on grounded and on addresses the reason, so it meets the bar there without having shown it can catch those failures. |

### Fix decisions (agreed on Day 6)
| Area | Decision |
|---|---|
| Procedural sections (Category 1) | A new findings field, `procedural_clause_ids`, for appeals-procedure sections (deadline, what to include, where to send, expedited and external review). `governing_clause_ids` means substantive sections only. The new field isn't labeled or scored; the UI shows it. |
| "Before you send" checklist | A findings field, `before_you_send`: facts the member can cheaply confirm before sending, each with a reason. Shown above the draft; not scored (its effect shows in the judge's no-invented-facts score). The letter skill asks the insurer to verify, or writes conditionally, instead of guessing; unconfirmed "if it exists" items from Categories 7 and 12 go here. |
| Measurement | After all fixes: V4 Pro at 3 passes (like-for-like with the baseline) and V4.1 Flash at 3 passes (model comparison); the judge scores pass 1 of each (`eval judge --passes 1`). About $9.40. |
| Order | Claude's fixes (Categories 1, 6, 7, 8, 12 and the checklist) first, each in its own commit; then the owner's (4, 9, 10); then one round of evals. |
| Contradiction follow-up | After the fixes, contradiction_false_flag fell from 99% to 2% but contradiction_flagged fell from 100% to 50%. The owner re-checked case-008 and case-034 under the definition and kept both. The definition now adds: a threshold, limit or alternative path inside a rule is part of the rule, and a member's document that says the opposite of the letter's fact counts even if a protection also applies. Examples in the prompt and skills stay generic: the eval cases double as the development set, so naming their specifics would raise scores without teaching the concept. Verified with a targeted re-run of the 6 contradiction cases plus 6 controls. |
| Member actions in letters | After the fixes, the judge's no-invented-facts fails were mostly letters saying the member had already done something ("I have asked the billing office to confirm…") that no document mentions. A plain "don't" rule cut these from 9 of 24 letters to 4 of 24 in a targeted Pro check (5 affected cases plus 3 controls, 3 passes). Decision: if the member note or another document says the member did it, the letter states it plainly; otherwise the step goes in `before_you_send`, and the letter may mention it only as a bracketed placeholder the member keeps after doing it, like other unknowns (`[Your phone number]`). The judge rubric is unchanged: a completed action stated without support is an invented fact, the same as asserting a document's contents before the member has it. Rejected: letting the judge pass such sentences because the member reviews the draft. That would weaken the metric and need a full re-judge and re-calibration, and a plain sentence hides the step a bracket shows. |
| Second fix round (after final-v2) | Four generic fixes, chosen from the final-v2 failures: (1) the coding skill makes asking the provider for a corrected claim a `before_you_send` step, and the letter asks the insurer to process the corrected claim when it arrives (most remaining claimed-action letters were coding appeals); (2) letters don't add details the documents don't give (pronouns, specialties, dates, times); (3) letters say the plan lacks a rule only when a cited section shows that rule's full terms; (4) a self-check: the runtime returns the first valid letter for one review against the documents before accepting the next submission. The review text restates the letter skill's rules, not the judge's rubric, so the judge stays an independent check. It isn't in the system prompt, so findings are unaffected. It's switchable with `[agent] self_check` (on by default) for a later on/off comparison, and it costs about one more call per case. |

### Held-out set (agreed on Day 6)
| Area | Decision |
|---|---|
| Why | The 40 dev cases are also what we tune on, so their scores overstate how the agent does on new cases. A held-out set measures whether fixes carry over. |
| Cases | 16 new scenarios on the same three plans (12 standard, 3 per denial type, plus 1 of each hard kind; 6 HMO, 5 EPO, 5 PPO), with the same label conventions as the dev set. Specs in `dataset/heldout.py`; generated into `data/heldout/held-NNN` with its own seed (`generate --heldout`). Same plans keeps the work small; the trade-off is that it tests new facts on familiar plan sections, not new plan layouts. |
| Labels | The owner reviews all 16 cases' labels (`data/heldout/REVIEW.md`) before the first run. |
| Leakage | Claude writes both the fixes and the held-out cases, so the second fix round was committed on branch `day6-fixes` before any held-out case existed; the commit order shows the fixes don't depend on these cases. |
| Rules | Run only at milestones. Look only at metrics and failure counts, never traces or letters. The tools enforce this: held-out cases are not in the inbox or the case API; for held-out evals the dashboard shows metrics only, the report shows failing-case counts per metric without case IDs, and the failure browser, tallies and case-level comparisons are disabled. A held-out case we read to debug moves to the dev set and gets replaced. |
| Measurement | Pro on the held-out set before the second fix round and after it (pass 1 judged each time), plus a full Pro dev run after it. The before/after on held-out shows whether the fixes generalize, not just whether they raise dev scores. |

### Evals
- **Code-checked:** denial-type accuracy, skill-routing accuracy, clause retrieval recall, citation validity, deadline accuracy, output validity, steps per case.
- **LLM-as-judge:** appeal quality against a rubric (grounded, addresses the denial reason, no invented facts). Calibrated against about 15 letters hand-labeled by the owner; the agreement rate is reported.
- **Regression tracking:** each run records the model, prompt version and skill versions. Any two runs can be compared.
- **Model comparison:** two Crusoe models compared on accuracy, cost and latency.

### Model candidates (to confirm with a quick tool-calling test)
- Main model: DeepSeek V4 Pro
- Cheaper comparison: DeepSeek V4.1 Flash. Same family, so the comparison is clean.
- Optional third: GPT-OSS 120B or GLM-5.3, to compare across model families.

## Build plan (about 1 week)
| Day | Claude builds | Owner does |
|---|---|---|
| 1 | Scaffold, dataset generator, 40 cases | Review 10 cases and fix labels |
| 2 | Runtime, skills, tools, command-line runner | Run 5 cases and read the traces |
| 3 | Eval harness and baseline run | Write the error analysis |
| 4 | FastAPI streaming and case workspace UI | Test the flow, give UX feedback |
| 5 | Eval dashboard and trace view | Hand-label 15 letters for judge calibration |
| 6 | Skill fixes and model comparison (done; results in `docs/error-analysis/day6.md`) | Fix 2–3 failure types personally; Hermes demo (deferred; MCP server built, see `docs/hermes-demo.md`) |
| 7 | README with diagram and results (deployment deferred; runs locally) | Record a 2-minute demo video |

## Backlog (agreed, scheduled)
| Day | Item | Origin |
|---|---|---|
| 6 | **"Before you send" checklist.** Add a findings field listing facts the member can cheaply confirm before sending (e.g. "call the clinic's billing office and ask which provider ID they billed under"). The UI shows it above the draft. The letter-writing skill should ask the insurer to verify instead of speculating. | Case-040 trace: the letter cited Section 7.1 to argue the opposite of what it says, and presented a guess as the "most likely explanation". |

## Deployment
Deferred (decided after Day 6): the project runs locally, and the demo video shows it. If it is deployed later, the earlier plan stands: frontend on Vercel's free tier, backend on Render or Fly, saved runs replayed publicly and live runs behind a password.
