# Judge calibration

- **Judge:** `zai-org/GLM-5.3` | **Rubric:** `f11951bfaa5f`
- **Letters:** 15 sampled, 15 labeled by the owner, 15 judged
- **Trust bar:** 80% agreement per criterion

| Criterion | Agreement | Kappa | Owner pass rate | Judge pass rate | Trusted |
|---|---|---|---|---|---|
| `grounded` | 93% (15) | 0.00 | 93% | 100% | yes |
| `addresses_reason` | 100% (15) | n/a | 100% | 100% | yes |
| `no_invented_facts` | 100% (15) | 1.00 | 67% | 67% | yes |

Kappa is agreement beyond chance (1 = perfect, 0 = no better than chance). It is n/a when both raters gave the same answer to every letter.

## Disagreements: `grounded`

- **case-020** (`20261104-115854-case-020-edc7`): owner fail, judge pass
  - Owner: Last paragraph asks the insurer to include the claim number and denial notice “as the plan requires [ppo-10.3]”; 10.3 puts that on the member, not the insurer. Minor (both are included), but the citation doesn’t support the claim.
  - Judge: Every plan claim carries an accurate citation: ppo-6.4 for network-provider authorization responsibility and member non-liability, ppo-2.3 for the network-provider definition, ppo-6.2 for honoring approved requests missing from records, ppo-4.2/2.1 for medically necessary outpatient surgery coverage and definition, ppo-5.2 for the enumerated step-therapy services, and ppo-10.2/10.3/10.6 for the appeal deadline, required contents, and appeals address. The intro's uncited summary of member non-responsibility is restated with [ppo-6.4] in the immediately following paragraph, and the 'outpatient surgery requires prior authorization [ppo-6.1]' concession matches the section's listing (and the denial's own framing) rather than contradicting it.
