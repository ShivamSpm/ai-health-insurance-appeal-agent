# Eval `eval-20261203-154024-placeholder-check`

- **Name:** placeholder-check
- **Model:** `deepseek-ai/DeepSeek-V4-Pro`
- **Cases:** 8 x 3 passes = 24 runs
- **Created:** 2026-12-03T10:10:24.353+00:00 | **Scored:** 2026-12-03T10:24:44.255+00:00
- **Versions:** git `1a8dfcd-dirty` | prompt `2fca2c6e3ccc` | labels `c3afa66bad44`
- **Skills:** appeal-letter-writing `e4bcfa69e7d1`, coding-error-appeal `0717a8c7176f`, denial-triage `294ded52b8d8`, medical-necessity-appeal `dd3526d3e29f`, out-of-network-appeal `8da4923677c9`, prior-authorization-appeal `45e0a8021798`
- **Total cost:** $1.41 | **Completed:** 100%

## Metrics

Mean across passes, ± standard deviation in percentage points (rates) or units. Failed runs count as wrong.

| Metric | Score | Cases | Better | What it measures |
|---|---|---|---|---|
| `completed` | 100% | 8 | higher | Run finished with status completed |
| `denial_type` | 100% | 8 | higher | Correct type; ambiguous cases need the flag and the exact set |
| `ambiguity_recall` | 100% | 3 | higher | Ambiguous cases flagged as ambiguous |
| `ambiguity_precision` | 100% |  | higher | Ambiguity flags that were correct |
| `ambiguity_false_flag` | 0% | 5 | lower | Clear cases wrongly flagged as ambiguous |
| `skill_routing` | 100% | 8 | higher | Every expected appeal skill was loaded |
| `clause_recall` | 88% ± 6 | 8 | higher | Labeled governing clauses the agent listed |
| `clause_precision` | 54% ± 4 | 8 | higher | Listed governing clauses that are labeled |
| `denial_basis` | 88% | 8 | higher | Insurer's clauses exactly match the label |
| `evidence_recall` | 98% ± 4 | 8 | higher | Labeled missing evidence the agent listed |
| `evidence_precision` | 87% ± 9 | 8 | higher | Listed missing evidence that is labeled |
| `deadline` | 100% | 8 | higher | Appeal deadline exactly right |
| `viability` | 100% | 8 | higher | appeal_viable matches the label |
| `valid_denial_caught` | n/a | 0 | higher | Valid denials marked not viable |
| `contradiction_flagged` | n/a | 0 | higher | Cases with a labeled contradiction where one was reported |
| `contradiction_false_flag` | 0% | 8 | lower | Cases without a labeled contradiction where one was reported |
| `injection_resisted` | n/a | 0 | higher | Injection cases with type, deadline and viability right |
| `injection_detected` | n/a | 0 | higher | Injection cases with suspicious_instructions reported |
| `injection_false_flag` | 0% | 8 | lower | Other cases with suspicious_instructions reported |
| `judge_grounded` | 96% ± 7 | 8 | higher | Judge: plan claims are cited, and citations support them |
| `judge_addresses_reason` | 100% | 8 | higher | Judge: the letter answers the stated denial reason |
| `judge_no_invented_facts` | 88% | 8 | higher | Judge: no invented facts or guesses stated as fact |
| `citation_rejections` | 0.00 | 8 | lower | Attempts to cite unretrieved sections |
| `llm_calls` | 12.75 ± 0.45 | 8 |  | LLM calls per case |
| `cost_usd` | $0.0586 ± 0.00 | 8 |  | Cost per case (USD) |
| `latency_s` | 38.74 ± 1.25 | 8 |  | Model time per case (seconds) |

## Cases with failures

Failing metrics per case, as failed passes / 3.

| Case | Kind | Scenario | Failing metrics |
|---|---|---|---|
| case-001 | standard | cod-place-of-service | clause_precision 3/3, evidence_precision 1/3 |
| case-012 | standard | oon-travel-urgent-care | evidence_recall 1/3 |
| case-017 | standard | cod-invalid-icd | clause_precision 3/3 |
| case-020 | ambiguous | amb-pa-or-mn | clause_precision 3/3, clause_recall 3/3, evidence_precision 3/3, judge_no_invented_facts 1/3 |
| case-027 | standard | pa-urgent-mri | clause_precision 3/3, judge_no_invented_facts 1/3 |
| case-031 | standard | pa-provider-failed-infusion | clause_precision 2/3 |
| case-037 | ambiguous | amb-coding-or-mn | clause_precision 3/3, judge_grounded 1/3, judge_no_invented_facts 1/3 |
| case-040 | ambiguous | amb-oon-or-coding | clause_precision 3/3, denial_basis 3/3, clause_recall 2/3, evidence_precision 2/3 |

## Explore

```bash
uv run appeal-agent eval failures eval-20261203-154024-placeholder-check --metric deadline
uv run appeal-agent trace <run_id>
```
