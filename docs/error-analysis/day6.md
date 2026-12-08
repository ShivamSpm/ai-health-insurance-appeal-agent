# Day 6: fixes and results

> Follows [day3.md](day3.md), the owner's error analysis and fix plan. This page gives what changed and what it did to the numbers. Claude drafted it from the eval reports in `evals/reports/`. The owner ran the evals and made the label and definition decisions. The decisions themselves are in `docs/PLAN.md` ("Fix decisions" and "Held-out set").

## 1. Summary

All results are for DeepSeek V4 Pro, 3 passes per case. Judge scores use pass 1 only: 37 dev letters, 15 held-out letters.

| Metric | Baseline | Final (v3) | Held-out before → after |
|---|---|---|---|
| Clause precision | 19% | **60%** | 62% → 65% |
| Clause recall | 100% | 93% | 93% → 97% |
| Denial basis (exact set) | 87% | **98%** | 94% → 96% |
| Evidence precision | 76% | **88%** | 82% → 86% |
| Contradiction false flag (lower is better) | 99% | **2%** | 7% → 4% |
| Contradiction flagged | 100% | 83% | 100% → 100% (1 case) |
| Judge: grounded | 35/37 | **37/37** | 15/15 → 15/15 |
| Judge: no invented facts | 27/37 | **35/37** | 14/15 → 15/15 |
| Deadline, viability, injection resisted | 100% | 100% | 100% → 100% |
| Cost per case | $0.051 | $0.059 | $0.050 → $0.060 |

The two biggest problems in the baseline were near-total false contradiction flags and clause lists padded with procedural sections. Both are fixed. The weakest judge criterion, no invented facts, went from 27 to 35 of 37 letters. The held-out set, written after the fixes were committed, didn't get worse on any metric. It improved on the ones the second fix round targeted, but the changes are small for 16 cases (see Caveats).

## 2. What changed

**Round 1: the Day 3 fix plan** (commits `823710f` to `187fdc6`).
- **Categories 1, 6, 7, 8 and 12 and the "Before you send" checklist** (Claude). Procedural sections moved to their own unscored field (`procedural_clause_ids`). The evidence checklists stopped listing proof for exceptions the facts don't support. `corrected_claim` is listed only when the plan asks for it. Letters stopped stating code facts that no document gives. A `before_you_send` list holds facts the member can confirm cheaply.
- **Categories 4, 9 and 10** (owner): prefer the most specific section and evidence ID, skip nice-to-have evidence, and define contradictions in the field description and the skills.
- **Result** (`after-fixes`): contradiction false flags fell from 99% to 2%, but contradiction flagged also fell from 100% to 50%. Clause precision was still 28%.

**Follow-ups found in that run.**
- **Contradiction definition** (`3d16a99`, `faf98dc`). A threshold, limit or alternative path inside a rule is part of the rule, and an exception never counts. Checked on the 6 contradiction cases plus 6 controls (`contradiction-check-pro`): flagged was back to 83%.
- **Governing sections** (`d3ddbca`, `ed9476a`). List only the sections the main argument depends on, and for an ambiguous denial, keep the deciding section for each reading. Clause precision went from 28% to 62% (`final`), at the cost of recall going from 100% to 92%.
- **Member actions in letters** (`f846c9e`, `1a8dfcd`). After round 1, most no-invented-facts failures were letters saying the member had already done something ("I have asked the billing office…") that no document mentions. A plain "don't" rule cut these from 9 of 24 letters to 4 of 24 in a targeted check. The final rule: state it plainly only if a document says it happened; otherwise put the step in `before_you_send` and write the sentence as a bracketed placeholder.

**Round 2: four generic fixes chosen from the `final-v2` failures** (`cd4efc3` to `c1018c7`, on branch `day6-fixes`, committed before the held-out cases existed).
1. Coding appeals: asking the provider for a corrected claim is a step for the member, not something the letter says already happened.
2. Letters don't add details the documents don't give: pronouns, specialties, dates, times.
3. Letters say the plan lacks a rule only when a cited section shows that rule's full terms.
4. **Self-check.** The runtime returns the first valid letter once for a review against the documents, then accepts the next submission. The review restates the letter skill's rules, not the judge's rubric. It changed 92 of 111 letters (median similarity 0.95) and added a bracketed placeholder in 38. It costs about one extra LLM call per case (11.75 → 12.58).

**Measured effect on letters** (dev, pass 1). No invented facts went from 29/37 (`final-v2`) to 35/37 (`final-v3`). Letters claiming an undocumented member action went to 0 of 111.

## 3. Dev results by stage (V4 Pro)

| Metric | baseline | after-fixes | final | final-v2 | final-v3 |
|---|---|---|---|---|---|
| Clause recall | 100% | 100% | 92% | 93% | 93% |
| Clause precision | 19% | 28% | 62% | 59% | 60% |
| Denial basis | 87% | 98% | 100% | 98% | 98% |
| Evidence precision | 76% | 91% | 88% | 88% | 88% |
| Contradiction flagged | 100% | 50% | 83% | 78% | 83% |
| Contradiction false flag | 99% | 2% | 1% | 1% | 2% |
| Judge: grounded (pass 1) | 35/37 | – | 36/37 | 36/37 | 37/37 |
| Judge: no invented facts (pass 1) | 27/37 | – | 32/37 | 29/37 | 35/37 |
| LLM calls per case | 11.6 | – | 11.8 | 11.8 | 12.6 |
| Cost per case | $0.051 | $0.053 | $0.057 | $0.059 | $0.059 |

`final` → `final-v2` added the member-actions rule. The judge got stricter in that step (32 → 29) because the rule made letters mention more steps, and the plain-sentence ones failed. Round 2 fixed that.

The `final` report's judge score (82% ± 6) also includes 36 pass-2 verdicts judged by mistake. The table uses pass 1 only, so every column is judged the same way.

## 4. Held-out set

There are 16 new cases on the same three plans: 12 standard and 4 hard. The owner reviewed all the labels before the first run, and again after the "before" run without seeing results; no labels changed. The rules: metrics and failure counts only; held-out traces and letters are never read.

| | Before round 2 (`heldout-before`) | After (`heldout-after`) |
|---|---|---|
| Denial basis | 94%: one case fails in all 3 passes | 96% ± 4 |
| Contradiction false flag | 7%: one case in all 3 passes | 4% ± 4 |
| Judge: no invented facts | 14/15 | 15/15 |
| Ambiguity recall | 100% | 67%: the one ambiguous case missed in one pass |
| Cost per case | $0.050 | $0.060 (the self-check) |

The labels held up under review, so the consistent failures before round 2 are model errors, not label errors. Which cases they are stays unknown, by design.

## 5. Model comparison: V4 Pro vs V4.1 Flash

This is `final-v3` against `final-v3-flash`: same prompts, skills, labels and self-check, 40 dev cases, 3 passes each, with the judge on pass 1.

| Metric | V4 Pro | V4.1 Flash |
|---|---|---|
| Denial type, deadline, viability, injection resisted | 100% | 100% |
| Clause recall / precision | 93% / 60% | 93% / 62% |
| Denial basis | 98% | 98% |
| Evidence recall / precision | 100% / 88% | 99% / 89% |
| Contradiction flagged | **83%** | 67% ± 17 |
| Contradiction false flag | 2% | 4% |
| Judge: grounded / addresses reason | 37/37, 37/37 | 37/37, 37/37 |
| Judge: no invented facts | 35/37 | 37/37 |
| LLM calls per case | 12.6 | 12.7 |
| Model time per case | 35 s | 35 s |
| **Cost per case** | **$0.059** | **$0.014** (4.4× cheaper) |

On this dataset, Flash matches Pro at under a quarter of the cost. The largest gap is contradictions caught: in this run Flash misses case-008 in one pass and case-028 in two. That gap is within run-to-run noise, though. In the self-check ablation below, Flash's findings (which the self-check can't affect) caught 89% of contradictions, so the same model and config scored 67% in one run and 89% in another. Flash's 37/37 on no invented facts against Pro's 35/37 is two letters on one judged pass, also not a real difference.

Round 2 helped Flash as much as Pro: on no invented facts, Flash went from 28/36 (`final-flash`, before round 2) to 37/37.

**Takeaway.** With skills this specific, the smaller model does the work. On these 40 cases no metric separates the two models beyond noise, so Flash is the better cost/quality choice. Telling them apart on contradictions would need more contradiction cases (there are 6) or more passes.

## 5b. Self-check ablation (V4.1 Flash)

`selfcheck-off-flash` is the same as `final-v3-flash`, except `[agent] self_check = false`.

| Metric | Self-check on | Self-check off |
|---|---|---|
| Judge: no invented facts (pass 1) | **37/37** | 34/37 (case-005, case-019, case-026 fail) |
| Judge: grounded / addresses reason | 37/37, 37/37 | 37/37, 37/37 |
| LLM calls per case | 12.7 | 11.7 |
| Cost per case | $0.0135 | $0.0127 |

The self-check is worth 3 more of 37 letters free of invented facts, for about one extra LLM call and $0.0008 per case (+6%). Three letters on one judged pass is at the edge of noise, so it's a small but consistent gain: it points the same way as the Pro result (29 → 35 with round 2) and costs little.

**A noise estimate for free.** Findings are always accepted before the self-check runs (in the 240 final runs, findings were never resubmitted after the first letter), so the self-check can't change any findings metric. Between these two runs, the findings metrics still moved by as much as 22 points: contradictions caught went from 67% to 89%, and ambiguity precision from 100% to 92%. That is the run-to-run spread of the same model on the same cases. Differences of that size on the small hard-case groups (3–6 cases) shouldn't be read as real.

## 6. What still fails (dev, `final-v3`)

| Metric | Failing runs | What happens |
|---|---|---|
| Contradiction flagged | case-034, 3/3 passes | The denial letter says a home sleep test is required first; the plan's 5.3(b) has no such requirement. The agent reports no contradiction in any pass. |
| Judge: no invented facts | case-005, case-034 (pass 1) | case-005 describes what the enclosed treatment records show before the member has them. case-034 says the home test report came from Summit, but the documents name Summit only for the in-facility study. |
| Clause recall | case-002 (3/3), case-020 | case-002 lists 2.4, 4.3 and 7.3, never the labeled 6.3. In case-020, an ambiguous case, the agent lists only one reading's section. |
| Contradiction false flag | case-021, case-032 (1 pass each) | Both flag wording ("not covered under 6.1", "based on 5.3") as a contradiction. |
| Denial basis | case-040, 2 passes | Ambiguous case: one reading's section listed instead of both. |
| Clause precision | 60% overall | The agent still lists supporting sections beyond the labeled governing ones. |

## 7. Caveats

- **Dev scores are tuning scores.** The 40 dev cases are what we fixed against. The held-out set is the fairer test, and it's small: one case is about 6 percentage points, and most before/after differences are within the pass-to-pass spread.
- **The self-check was ablated on Flash only** (Section 5b: 37/37 vs 34/37). On Pro, round 2 shipped four fixes together, so Pro's 29 → 35 can't be split between them.
- **Small hard-case groups are noisy.** Contradiction and ambiguity metrics rest on 3–6 cases and swung by up to 22 points between two runs of the same model (Section 5b).
- **Clause recall dropped from 100% to 93%,** a trade for precision going from 19% to 60%. The agent now lists fewer sections, and occasionally drops the labeled one (case-002).
- **The judge was calibrated on 15 baseline letters.** It meets the agreement bar but has seen few grounding failures (see `docs/PLAN.md`, "Calibration result").

## 8. Cost

Day 6 agent runs cost $45.01 over 15 evals: 7 full dev runs, 6 targeted checks and 2 held-out runs. The judge cost $10.93 for 303 letters, including 36 judged by mistake. Day 6 total: about $56. The later self-check ablation added about $2.60. All per-run costs are in the reports.
