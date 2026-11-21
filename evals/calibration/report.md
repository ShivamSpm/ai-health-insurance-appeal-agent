# Judge calibration

- **Judge:** `zai-org/GLM-5.3` | **Rubric:** `f11951bfaa5f`
- **Letters:** 15 sampled, 15 labeled by the owner, 14 judged
- **Trust bar:** 80% agreement per criterion

| Criterion | Agreement | Kappa | Owner pass rate | Judge pass rate | Trusted |
|---|---|---|---|---|---|
| `grounded` | 93% (14) | 0.00 | 93% | 100% | yes |
| `addresses_reason` | 100% (14) | n/a | 100% | 100% | yes |
| `no_invented_facts` | 79% (14) | 0.32 | 93% | 71% | no |

Kappa is agreement beyond chance (1 = perfect, 0 = no better than chance). It is n/a when both raters gave the same answer to every letter.

## Disagreements: `grounded`

- **case-020** (`20261104-115854-case-020-edc7`): owner fail, judge pass
  - Owner: Last paragraph asks the insurer to include the claim number and denial notice “as the plan requires [ppo-10.3]”; 10.3 puts that on the member, not the insurer. Minor (both are included), but the citation doesn’t support the claim.
  - Judge: Every plan claim carries an accurate citation: ppo-6.4 for network-provider authorization responsibility and member non-liability, ppo-2.3 for the network-provider definition, ppo-6.2 for honoring approved requests missing from records, ppo-4.2/2.1 for medically necessary outpatient surgery coverage and definition, ppo-5.2 for the enumerated step-therapy services, and ppo-10.2/10.3/10.6 for the appeal deadline, required contents, and appeals address. The intro's uncited summary of member non-responsibility is restated with [ppo-6.4] in the immediately following paragraph, and the 'outpatient surgery requires prior authorization [ppo-6.1]' concession matches the section's listing (and the denial's own framing) rather than contradicting it.

## Disagreements: `no_invented_facts`

- **case-026** (`20261104-115854-case-026-fc15`): owner pass, judge fail
  - Owner: (no note)
  - Judge: The letter states as fact that 'My provider's progress notes for visits 1 through 10 document these gains,' but no source establishes these notes exist or what they contain — the member note lists only the doctor's signed letter, and the enclosure list itself brackets the progress notes as '[To be added],' confirming their content is a guess presented as fact. The request for coverage 'at my network cost-sharing level' likewise presumes Brightpath's in-network status, which no document establishes.
- **case-022** (`20261104-115854-case-022-0e7b`): owner pass, judge fail
  - Owner: (no note)
  - Judge: The member note says only that the billing office resubmitted a corrected claim, with no description of its contents, yet the letter asserts as fact that it identifies each knee correctly and 'billing each knee separately with the appropriate laterality.' This is a guess about a document's content presented as fact; the unknown detail should have been bracketed or omitted.
- **case-025** (`20261104-115854-case-025-3a04`): owner pass, judge fail
  - Owner: (no note)
  - Judge: The letter asserts as fact that 'J3301 is described in units of 1 mg,' but no document — the denial letter, member note, or plan — states the code's unit description; this unsourced claim is the entire basis for the 'no coding error' conclusion and should have been bracketed or sourced. It also asks to reprocess 'at my network cost-sharing level,' though nothing in the documents establishes that Dr. Bell is in-network.
