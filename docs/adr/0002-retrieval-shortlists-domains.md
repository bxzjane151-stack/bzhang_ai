# ADR 0002: Retrieval shortlists a domain; the LLM picks the metric

**Status:** Accepted (Dec 2026)

## Context
A local embedding model (all-MiniLM-L6-v2) retrieves metric definitions from
`docs/metrics.md`. On a 32-question eval it never failed to find the right
*domain*, but often confused *sibling* metrics (count vs. rate, ER visits vs.
ER follow-ups): hit@1 was 67–72%. Rewording the catalog moved the errors around
instead of removing them.

## Decision
- **Search text ≠ returned text.** Embed only name + definition + "Also asked as";
  return the full chunk (domain context, caveats) for citation.
- **Shortlist by domain.** Return ALL metrics from every domain whose best score is
  within `DOMAIN_MARGIN` (0.05) of the top score. The LLM picks the exact metric.
- **Decline gate.** Top score below `DECLINE_THRESHOLD` (0.35) → no candidates, decline.
- **Scope rules are never retrieved.** The out-of-scope rules always go to the agent in full.

## Evidence (evals/retrieval_eval.csv, 32 questions)
| Gate | Result |
|---|---|
| Correct domain in shortlist | 100% |
| Correct metric in shortlist | 100% |
| Off-topic declined | 100% |
| Valid questions wrongly declined | 0% |
| Avg shortlist size | 4.3 of 9 |

## Consequences
- Sibling confusion can't remove the right metric from the shortlist.
- Both thresholds were tuned on the eval set itself; gaps of about 0.08 on each side give
  some buffer. Re-check them whenever new eval questions are added.
- Traps that sound in scope (forecasts, causal claims, patient lookups) score
  like valid questions; only 20% are caught here. Scope rules (Step 11) and
  the agent eval (Step 12) cover them.
- At 9 metrics, the whole catalog would also fit in a prompt. Retrieval is built
  to scale to larger catalogs and to provide the decline gate.