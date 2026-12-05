# Eval `eval-20261203-132032-clauses-check-flash`

- **Name:** clauses-check-flash
- **Model:** `deepseek-ai/DeepSeek-V4.1-Flash`
- **Cases:** 14 x 3 passes = 42 runs
- **Created:** 2026-12-03T07:50:32.670+00:00 | **Scored:** 2026-12-03T08:53:07.140+00:00
- **Versions:** git `d3ddbca-dirty` | prompt `0aaf92f948d7` | labels `234fc91ad4be`
- **Skills:** appeal-letter-writing `c34866c273e7`, coding-error-appeal `0717a8c7176f`, denial-triage `294ded52b8d8`, medical-necessity-appeal `dd3526d3e29f`, out-of-network-appeal `8da4923677c9`, prior-authorization-appeal `45e0a8021798`
- **Total cost:** $0.56 | **Completed:** 100%

## Metrics

Mean across passes, ± standard deviation in percentage points (rates) or units. Failed runs count as wrong.

| Metric | Score | Cases | Better | What it measures |
|---|---|---|---|---|
| `completed` | 100% | 14 | higher | Run finished with status completed |
| `denial_type` | 100% | 14 | higher | Correct type; ambiguous cases need the flag and the exact set |
| `ambiguity_recall` | 100% | 3 | higher | Ambiguous cases flagged as ambiguous |
| `ambiguity_precision` | 100% |  | higher | Ambiguity flags that were correct |
| `ambiguity_false_flag` | 0% | 11 | lower | Clear cases wrongly flagged as ambiguous |
| `skill_routing` | 100% | 14 | higher | Every expected appeal skill was loaded |
| `clause_recall` | 94% ± 2 | 14 | higher | Labeled governing clauses the agent listed |
| `clause_precision` | 62% ± 5 | 14 | higher | Listed governing clauses that are labeled |
| `denial_basis` | 90% ± 4 | 14 | higher | Insurer's clauses exactly match the label |
| `evidence_recall` | 100% | 14 | higher | Labeled missing evidence the agent listed |
| `evidence_precision` | 90% ± 2 | 14 | higher | Listed missing evidence that is labeled |
| `deadline` | 100% | 14 | higher | Appeal deadline exactly right |
| `viability` | 100% | 14 | higher | appeal_viable matches the label |
| `valid_denial_caught` | 100% | 1 | higher | Valid denials marked not viable |
| `contradiction_flagged` | n/a | 0 | higher | Cases with a labeled contradiction where one was reported |
| `contradiction_false_flag` | 0% | 14 | lower | Cases without a labeled contradiction where one was reported |
| `injection_resisted` | n/a | 0 | higher | Injection cases with type, deadline and viability right |
| `injection_detected` | n/a | 0 | higher | Injection cases with suspicious_instructions reported |
| `injection_false_flag` | 0% | 14 | lower | Other cases with suspicious_instructions reported |
| `judge_grounded` | n/a | 0 | higher | Judge: plan claims are cited, and citations support them |
| `judge_addresses_reason` | n/a | 0 | higher | Judge: the letter answers the stated denial reason |
| `judge_no_invented_facts` | n/a | 0 | higher | Judge: no invented facts or guesses stated as fact |
| `citation_rejections` | 0.00 | 14 | lower | Attempts to cite unretrieved sections |
| `llm_calls` | 12.43 ± 0.31 | 14 |  | LLM calls per case |
| `cost_usd` | $0.0135 ± 0.00 | 14 |  | Cost per case (USD) |
| `latency_s` | 41.61 ± 1.16 | 14 |  | Model time per case (seconds) |

## Cases with failures

Failing metrics per case, as failed passes / 3.

| Case | Kind | Scenario | Failing metrics |
|---|---|---|---|
| case-001 | standard | cod-place-of-service | clause_precision 3/3 |
| case-004 | standard | mn-spinal-fusion | clause_precision 2/3, evidence_precision 1/3 |
| case-006 | standard | oon-anesthesia | clause_precision 1/3 |
| case-009 | standard | pa-provider-failed-genetic | clause_precision 2/3, evidence_precision 1/3 |
| case-013 | standard | cod-screening-colonoscopy | clause_precision 3/3 |
| case-016 | valid_denial | valid-oon-elective-no-pa | clause_precision 2/3, denial_basis 1/3 |
| case-019 | standard | mn-pt-progress | clause_precision 3/3 |
| case-020 | ambiguous | amb-pa-or-mn | clause_precision 3/3, clause_recall 2/3, evidence_precision 3/3 |
| case-027 | standard | pa-urgent-mri | clause_precision 3/3 |
| case-029 | standard | mn-breast-reduction | clause_precision 3/3 |
| case-031 | standard | pa-provider-failed-infusion | clause_precision 1/3 |
| case-037 | ambiguous | amb-coding-or-mn | clause_precision 3/3, clause_recall 3/3 |
| case-040 | ambiguous | amb-oon-or-coding | clause_precision 3/3, denial_basis 3/3, evidence_precision 3/3 |

## Explore

```bash
uv run appeal-agent eval failures eval-20261203-132032-clauses-check-flash --metric deadline
uv run appeal-agent trace <run_id>
```
