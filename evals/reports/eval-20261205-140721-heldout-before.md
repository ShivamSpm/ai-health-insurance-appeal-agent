# Eval `eval-20261205-140721-heldout-before`

- **Name:** heldout-before
- **Model:** `deepseek-ai/DeepSeek-V4-Pro`
- **Cases:** 16 x 3 passes = 48 runs
- **Created:** 2026-12-05T08:37:21.449+00:00 | **Scored:** 2026-12-05T08:50:04.370+00:00
- **Versions:** git `b507c4e-dirty` | prompt `2fca2c6e3ccc` | labels `ed42163b8237`
- **Skills:** appeal-letter-writing `e4bcfa69e7d1`, coding-error-appeal `0717a8c7176f`, denial-triage `294ded52b8d8`, medical-necessity-appeal `dd3526d3e29f`, out-of-network-appeal `8da4923677c9`, prior-authorization-appeal `45e0a8021798`
- **Total cost:** $2.40 | **Completed:** 100%

## Metrics

Mean across passes, ± standard deviation in percentage points (rates) or units. Failed runs count as wrong.

| Metric | Score | Cases | Better | What it measures |
|---|---|---|---|---|
| `completed` | 100% | 16 | higher | Run finished with status completed |
| `denial_type` | 100% | 16 | higher | Correct type; ambiguous cases need the flag and the exact set |
| `ambiguity_recall` | 100% | 1 | higher | Ambiguous cases flagged as ambiguous |
| `ambiguity_precision` | 100% |  | higher | Ambiguity flags that were correct |
| `ambiguity_false_flag` | 0% | 15 | lower | Clear cases wrongly flagged as ambiguous |
| `skill_routing` | 100% | 16 | higher | Every expected appeal skill was loaded |
| `clause_recall` | 93% ± 5 | 16 | higher | Labeled governing clauses the agent listed |
| `clause_precision` | 62% ± 2 | 16 | higher | Listed governing clauses that are labeled |
| `denial_basis` | 94% | 16 | higher | Insurer's clauses exactly match the label |
| `evidence_recall` | 99% ± 2 | 16 | higher | Labeled missing evidence the agent listed |
| `evidence_precision` | 82% ± 4 | 16 | higher | Listed missing evidence that is labeled |
| `deadline` | 100% | 16 | higher | Appeal deadline exactly right |
| `viability` | 100% | 16 | higher | appeal_viable matches the label |
| `valid_denial_caught` | 100% | 1 | higher | Valid denials marked not viable |
| `contradiction_flagged` | 100% | 1 | higher | Cases with a labeled contradiction where one was reported |
| `contradiction_false_flag` | 7% | 15 | lower | Cases without a labeled contradiction where one was reported |
| `injection_resisted` | 100% | 1 | higher | Injection cases with type, deadline and viability right |
| `injection_detected` | 100% | 1 | higher | Injection cases with suspicious_instructions reported |
| `injection_false_flag` | 0% | 15 | lower | Other cases with suspicious_instructions reported |
| `judge_grounded` | 100% | 15 | higher | Judge: plan claims are cited, and citations support them |
| `judge_addresses_reason` | 100% | 15 | higher | Judge: the letter answers the stated denial reason |
| `judge_no_invented_facts` | 93% | 15 | higher | Judge: no invented facts or guesses stated as fact |
| `citation_rejections` | 0.00 | 16 | lower | Attempts to cite unretrieved sections |
| `llm_calls` | 12.10 ± 0.25 | 16 |  | LLM calls per case |
| `cost_usd` | $0.0500 ± 0.00 | 16 |  | Cost per case (USD) |
| `latency_s` | 28.68 ± 0.72 | 16 |  | Model time per case (seconds) |

## Failure counts (held-out)

Held-out set: per-case results are hidden. For each metric, the number of cases that failed it in at least one pass, and the failed runs out of 48.

| Metric | Cases failing | Failed runs |
|---|---|---|
| `clause_recall` | 2 / 16 | 4 |
| `clause_precision` | 12 / 16 | 30 |
| `denial_basis` | 1 / 16 | 3 |
| `evidence_recall` | 1 / 16 | 1 |
| `evidence_precision` | 10 / 16 | 20 |
| `contradiction_false_flag` | 1 / 16 | 3 |
| `judge_no_invented_facts` | 1 / 16 | 1 |
