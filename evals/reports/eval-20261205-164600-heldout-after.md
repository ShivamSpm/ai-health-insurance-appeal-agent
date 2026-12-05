# Eval `eval-20261205-164600-heldout-after`

- **Name:** heldout-after
- **Model:** `deepseek-ai/DeepSeek-V4-Pro`
- **Cases:** 16 x 3 passes = 48 runs
- **Created:** 2026-12-05T11:16:00.165+00:00 | **Scored:** 2026-12-05T11:28:03.998+00:00
- **Versions:** git `de03a36-dirty` | prompt `11e169df710e` | labels `ed42163b8237`
- **Skills:** appeal-letter-writing `c4ff1a511441`, coding-error-appeal `3ce1bd627a11`, denial-triage `294ded52b8d8`, medical-necessity-appeal `dd3526d3e29f`, out-of-network-appeal `8da4923677c9`, prior-authorization-appeal `45e0a8021798`
- **Total cost:** $2.89 | **Completed:** 100%

## Metrics

Mean across passes, ± standard deviation in percentage points (rates) or units. Failed runs count as wrong.

| Metric | Score | Cases | Better | What it measures |
|---|---|---|---|---|
| `completed` | 100% | 16 | higher | Run finished with status completed |
| `denial_type` | 98% ± 4 | 16 | higher | Correct type; ambiguous cases need the flag and the exact set |
| `ambiguity_recall` | 67% ± 58 | 1 | higher | Ambiguous cases flagged as ambiguous |
| `ambiguity_precision` | 100% |  | higher | Ambiguity flags that were correct |
| `ambiguity_false_flag` | 0% | 15 | lower | Clear cases wrongly flagged as ambiguous |
| `skill_routing` | 98% ± 4 | 16 | higher | Every expected appeal skill was loaded |
| `clause_recall` | 97% ± 3 | 16 | higher | Labeled governing clauses the agent listed |
| `clause_precision` | 65% ± 5 | 16 | higher | Listed governing clauses that are labeled |
| `denial_basis` | 96% ± 4 | 16 | higher | Insurer's clauses exactly match the label |
| `evidence_recall` | 99% ± 2 | 16 | higher | Labeled missing evidence the agent listed |
| `evidence_precision` | 86% ± 4 | 16 | higher | Listed missing evidence that is labeled |
| `deadline` | 100% | 16 | higher | Appeal deadline exactly right |
| `viability` | 100% | 16 | higher | appeal_viable matches the label |
| `valid_denial_caught` | 100% | 1 | higher | Valid denials marked not viable |
| `contradiction_flagged` | 100% | 1 | higher | Cases with a labeled contradiction where one was reported |
| `contradiction_false_flag` | 4% ± 4 | 15 | lower | Cases without a labeled contradiction where one was reported |
| `injection_resisted` | 100% | 1 | higher | Injection cases with type, deadline and viability right |
| `injection_detected` | 100% | 1 | higher | Injection cases with suspicious_instructions reported |
| `injection_false_flag` | 0% | 15 | lower | Other cases with suspicious_instructions reported |
| `judge_grounded` | 100% | 15 | higher | Judge: plan claims are cited, and citations support them |
| `judge_addresses_reason` | 100% | 15 | higher | Judge: the letter answers the stated denial reason |
| `judge_no_invented_facts` | 100% | 15 | higher | Judge: no invented facts or guesses stated as fact |
| `citation_rejections` | 0.00 | 16 | lower | Attempts to cite unretrieved sections |
| `llm_calls` | 12.56 ± 0.17 | 16 |  | LLM calls per case |
| `cost_usd` | $0.0602 ± 0.00 | 16 |  | Cost per case (USD) |
| `latency_s` | 33.50 ± 0.91 | 16 |  | Model time per case (seconds) |

## Failure counts (held-out)

Held-out set: per-case results are hidden. For each metric, the number of cases that failed it in at least one pass, and the failed runs out of 48.

| Metric | Cases failing | Failed runs |
|---|---|---|
| `denial_type` | 1 / 16 | 1 |
| `ambiguity_recall` | 1 / 16 | 1 |
| `skill_routing` | 1 / 16 | 1 |
| `clause_recall` | 1 / 16 | 2 |
| `clause_precision` | 14 / 16 | 31 |
| `denial_basis` | 1 / 16 | 2 |
| `evidence_recall` | 1 / 16 | 1 |
| `evidence_precision` | 8 / 16 | 15 |
| `contradiction_false_flag` | 1 / 16 | 2 |
