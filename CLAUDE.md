# AI Health Insurance Appeal Agent

A portfolio project the owner is building to get hired at SF AI startups, for **both full-stack and AI engineer roles**. Read `docs/PLAN.md` for the full agreed plan before doing anything.

## How to work with the owner
- **Ask, don't assume.** The owner explicitly asked to be consulted at every step. If a decision isn't already settled in `docs/PLAN.md`, ask before acting.
- **The owner must be able to defend every decision in interviews.** Present options and tradeoffs for architecture, skill boundaries, and eval labels, and let the owner choose. Claude writes most of the code. The owner runs the evals, does the error analysis, and makes some fixes personally.
- Work in the day-by-day stages in `docs/PLAN.md`. Stop at the end of each stage for review instead of building ahead.
- Make small, meaningful git commits. Interviewers may read the history.

## Environment
- Owner's machine: Windows. The project lives at `G:\Projects\AI-Health-Insurance-Appeal-Agent`.
- LLM provider: Crusoe Managed Inference, OpenAI-compatible. Base URL: `https://api.inference.crusoecloud.com/v1/`
- The API key lives in `.env` as `CRUSOE_API_KEY`. **Never read, print, or commit `.env`.** Commit a `.env.example` instead.
- Crusoe's API does not support the `developer` message role. Use `system`.
- Models available on the owner's account (display names): DeepSeek V4 Flash 0731, DeepSeek V4 Pro, DeepSeek V4.1 Flash, Gemma 4 31B, GLM-5.3, GLM-5.3 Flash, GPT-OSS 120B, Nemotron 3.5 Lightning 30B A3B, Nemotron 3 Nano 30B, Nemotron 3 Super 120B, NVIDIA Nemotron 3.5 Super VL, Qwen3.8 27B. Get the exact model IDs from `client.models.list()`. Keep model choice in config, never hard-coded.
- Budget: about $20/month in total. Keep eval runs small and cache results where possible.

## Status
- [x] Plan agreed (`docs/PLAN.md`)
- [x] Confirm exact model IDs, and test tool calling on the candidate models (2026-10-20)
  - IDs: `deepseek-ai/DeepSeek-V4-Pro` (main), `deepseek-ai/DeepSeek-V4.1-Flash` (cheap comparison), `openai/gpt-oss-120b`, `zai-org/GLM-5.3`. Others: `deepseek-ai/Deepseek-V4-Flash`, `zai-org/GLM-5.3-Flash`, `Qwen/Qwen3.8-27B`, `google/gemma-4-31b-it`, `nvidia/NVIDIA-Nemotron-3-Super-120B-A12B`, `nvidia/Nemotron-3.5-Lightning-30B-A3B`, `nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B`, `nvidia/Nemotron-3-Nano-Omni-Reasoning-30B-A3B`, `nvidia/NVIDIA-Nemotron-3.5-Super-VL`.
  - Two-turn test (`search_policy`, then a nested-schema `submit_findings`, `system` role): all four candidates returned valid JSON with the right denial type, clause and deadline.
  - DeepSeek Pro, DeepSeek Flash and GLM emit **parallel tool calls** in one turn, so the runtime must handle several tool calls per step.
  - Free-text `missing_evidence` varied a lot between models (1 to 4 items, different wording), so it can't be scored by exact match.
- [x] GitHub repo created and linked: https://github.com/ShivamSpm/ai-health-insurance-appeal-agent
- [x] Day 1 (Claude's part): scaffold, synthetic case generator, 40 labeled cases. Regenerate with `cd backend && uv run python -m appeal_agent.dataset.generate`; test with `uv run pytest`.
- [x] Day 1 (owner's part): review 10 cases and fix labels
- [x] Clause scoring decided on Day 3: recall and precision of `governing_clause_ids`, plus an exact set match on `denial_basis_clause_ids` (a list since the Day 3 analysis; see `docs/PLAN.md`).
- [x] Day 2 (Claude's part): runtime, skills, tools, CLI runner. Decisions in `docs/PLAN.md`. Run with `cd backend && uv run appeal-agent run case-031`; read traces with `uv run appeal-agent trace <run_id>`. Measured on case-031: V4 Pro $0.032/case (11 calls, 86% of input cached), V4.1 Flash $0.008/case.
- [x] Day 2 (owner's part): run 5 cases and read the traces
- [x] Day 3 (Claude's part): eval harness with metrics, reports, compare and failure browser; smoke-tested on 3 cases with V4.1 Flash. Decisions in `docs/PLAN.md`.
- [x] Day 3 (owner's part): ran the 3-pass baseline (`eval-20261104-115854-baseline`, V4 Pro, $6.10) and wrote `docs/error-analysis/day3.md` (11 failure categories). Label and dataset fixes from the analysis are committed and the baseline re-scored. Day 6 fixes are listed in Section 6; the owner takes Categories 4, 9 and 10.
- [x] Day 4 (Claude's part): FastAPI API (cases, live runs, SSE that tails SQLite for live and replay, draft versions) and the Next.js case inbox and workspace. Decisions in `docs/PLAN.md`. Run with `cd backend && uv run appeal-agent serve` and `cd frontend && npm run dev`; tests: `uv run pytest`, `npm run typecheck`, `npm run lint`, `npm run test:e2e`.
- [x] Day 4 (owner's part): tested the flow ("looks good for now")
- [x] Day 5 (Claude's part): LLM judge (GLM-5.3, 3 pass/fail criteria, cached; `eval judge`), calibration (`calibrate sample|judge|report`, 15-letter sample committed in `evals/calibration/`), eval dashboard, trace view, eval and run comparison, and the blind labeling page. Decisions in `docs/PLAN.md`. Judge cost measured at ~$0.03/letter.
- [x] Day 5 (owner's part): labeled the 15 letters blind and calibrated the judge. Blind no-invented-facts agreement 79% (below the bar); after review (3 labels corrected, rule made explicit) all three criteria pass the bar. Results and labeling rules in `docs/PLAN.md`.
- [x] Judged the full baseline: 111 letters, $5.10 in total. Grounded 94%, addresses the reason 100%, no invented facts ~68% (the weakest area; Category 12 and the "Before you send" backlog address it on Day 6).
- [x] Day 6: Round 1 fixes (Claude's Categories 1, 6, 7, 8, 12 and the "Before you send" checklist; the owner's Categories 4, 9, 10), the contradiction-definition and member-action follow-ups, then a second fix round with a self-check of the first letter draft (`[agent] self_check`). A 16-case held-out set (`data/heldout`, `eval run --set heldout`; metrics only, per-case results hidden) measured before and after. Final: `final-v3` (V4 Pro) and `final-v3-flash` (V4.1 Flash, same quality except contradictions, 4.4x cheaper). Results in `docs/error-analysis/day6.md`.
- [ ] Hermes demo, deferred: the MCP server (`appeal-agent mcp <case>`) is built and tested; setup in `docs/hermes-demo.md`.
- [x] Day 7 (Claude's part): README with results, a Mermaid diagram and screenshots (`docs/images/`). Deployment deferred (runs locally).
- [ ] Day 7 (owner's part): verify the README on GitHub; record the 2-minute demo video.
