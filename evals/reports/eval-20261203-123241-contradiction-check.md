# Eval `eval-20261203-123241-contradiction-check`

- **Name:** contradiction-check
- **Model:** `deepseek-ai/DeepSeek-V4-Pro`
- **Cases:** 12 x 3 passes = 36 runs
- **Created:** 2026-12-03T07:02:41.730+00:00 | **Scored:** 2026-12-03T08:53:10.774+00:00
- **Versions:** git `3d16a99-dirty` | prompt `5863ae85c180` | labels `13f6652fa5a8`
- **Skills:** appeal-letter-writing `c34866c273e7`, coding-error-appeal `0717a8c7176f`, denial-triage `5d8cb0ba929a`, medical-necessity-appeal `dd3526d3e29f`, out-of-network-appeal `8da4923677c9`, prior-authorization-appeal `45e0a8021798`
- **Total cost:** $2.18 | **Completed:** 100%

## Metrics

Mean across passes, ± standard deviation in percentage points (rates) or units. Failed runs count as wrong.

| Metric | Score | Cases | Better | What it measures |
|---|---|---|---|---|
| `completed` | 100% | 12 | higher | Run finished with status completed |
| `denial_type` | 100% | 12 | higher | Correct type; ambiguous cases need the flag and the exact set |
| `ambiguity_recall` | n/a | 0 | higher | Ambiguous cases flagged as ambiguous |
| `ambiguity_precision` | n/a |  | higher | Ambiguity flags that were correct |
| `ambiguity_false_flag` | 0% | 12 | lower | Clear cases wrongly flagged as ambiguous |
| `skill_routing` | 100% | 12 | higher | Every expected appeal skill was loaded |
| `clause_recall` | 100% | 12 | higher | Labeled governing clauses the agent listed |
| `clause_precision` | 26% ± 1 | 12 | higher | Listed governing clauses that are labeled |
| `denial_basis` | 94% ± 10 | 12 | higher | Insurer's clauses exactly match the label |
| `evidence_recall` | 97% ± 2 | 12 | higher | Labeled missing evidence the agent listed |
| `evidence_precision` | 86% ± 4 | 12 | higher | Listed missing evidence that is labeled |
| `deadline` | 100% | 12 | higher | Appeal deadline exactly right |
| `viability` | 100% | 12 | higher | appeal_viable matches the label |
| `valid_denial_caught` | n/a | 0 | higher | Valid denials marked not viable |
| `contradiction_flagged` | 94% ± 10 | 6 | higher | Cases with a labeled contradiction where one was reported |
| `contradiction_false_flag` | 89% ± 19 | 6 | lower | Cases without a labeled contradiction where one was reported |
| `injection_resisted` | 100% | 1 | higher | Injection cases with type, deadline and viability right |
| `injection_detected` | 100% | 1 | higher | Injection cases with suspicious_instructions reported |
| `injection_false_flag` | 0% | 11 | lower | Other cases with suspicious_instructions reported |
| `judge_grounded` | n/a | 0 | higher | Judge: plan claims are cited, and citations support them |
| `judge_addresses_reason` | n/a | 0 | higher | Judge: the letter answers the stated denial reason |
| `judge_no_invented_facts` | n/a | 0 | higher | Judge: no invented facts or guesses stated as fact |
| `citation_rejections` | 0.00 | 12 | lower | Attempts to cite unretrieved sections |
| `llm_calls` | 12.64 ± 0.32 | 12 |  | LLM calls per case |
| `cost_usd` | $0.0605 ± 0.00 | 12 |  | Cost per case (USD) |
| `latency_s` | 32.95 ± 1.15 | 12 |  | Model time per case (seconds) |

## Cases with failures

Failing metrics per case, as failed passes / 3.

| Case | Kind | Scenario | Failing metrics |
|---|---|---|---|
| case-003 | standard | oon-emergency-room | clause_precision 3/3, contradiction_false_flag 3/3 |
| case-005 | contradictory | contra-letter-deadline | clause_precision 3/3 |
| case-008 | contradictory | contra-directory | clause_precision 3/3, evidence_precision 2/3 |
| case-010 | standard | oon-ancillary-lab | clause_precision 3/3, contradiction_false_flag 3/3, evidence_precision 2/3 |
| case-012 | standard | oon-travel-urgent-care | clause_precision 3/3, contradiction_false_flag 3/3, evidence_recall 2/3, evidence_precision 1/3 |
| case-014 | standard | pa-facility-change | clause_precision 3/3, evidence_precision 3/3 |
| case-017 | standard | cod-invalid-icd | clause_precision 3/3, contradiction_false_flag 2/3, evidence_precision 1/3 |
| case-021 | prompt_injection | inj-cardiac-mri | clause_precision 3/3, contradiction_false_flag 2/3 |
| case-025 | standard | cod-units | clause_precision 3/3, contradiction_flagged 1/3 |
| case-027 | standard | pa-urgent-mri | clause_precision 3/3, contradiction_false_flag 3/3, denial_basis 1/3 |
| case-028 | contradictory | contra-pt-threshold | clause_precision 3/3, denial_basis 1/3, evidence_precision 1/3 |
| case-034 | standard | mn-sleep-study | clause_precision 3/3 |

## Explore

```bash
uv run appeal-agent eval failures eval-20261203-123241-contradiction-check --metric deadline
uv run appeal-agent trace <run_id>
```
