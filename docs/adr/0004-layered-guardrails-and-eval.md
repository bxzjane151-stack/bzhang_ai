# ADR 0004: Layered guardrails, proven by a split eval

**Status:** Accepted (Dec 2026)

## Context
The agent must answer only from certified metrics and decline everything else.
A 4B local model (Qwen3 via Ollama) chooses metrics well but does not reliably
follow "never do X" instructions: when asked for something that doesn't exist,
it substitutes something that does (e.g., "by doctor" → "by diabetes").

## Decision
Each layer catches a different failure, in this order:

| Layer | Type | Catches |
|---|---|---|
| Retrieval threshold (0.30) | Embedding score | Off-topic questions; no LLM call |
| Scope guard | Code, block-list | Patient lookups, forecasts, known unsupported concepts |
| LLM decision | Judgment | Metric choice, count vs. rate, breakdowns, causal questions |
| Validator | Code | Metric outside shortlist, breakdown not allowed for the metric |
| Grounding | Code, allow-list | Substitutions, unknown concepts, mixed datasets |
| Fail closed | Code | LLM timeout or bad output → decline |

Grounding rules: (a) every chosen breakdown must be mentioned in the question;
(b) every word must be explained by the chosen metric's catalog vocabulary, its
breakdowns, or generic question words. Unknown words decline by default.

## Eval design
- ~60 questions: answerable, off-topic and traps; each answer scored against
  **independent SQL** on the marts (never MetricFlow).
- Questions tagged by split (v1, v2, v3). Each new split was written *after* the
  previous fix, so it tests whether the fix generalizes.
- A decline caused by an LLM error counts as **wrong**: failing closed is safe,
  but it isn't evidence the agent understood scope.

## Evidence
| Run | Change | Answer acc. | Must-decline |
|---|---|---|---|
| 1 | Baseline | 89% | 62% (timeout cascade) |
| 2 | Output cap, fail closed, prompt rules | 100% | v1 75%, **v2 25%** |
| 3 | Scope guard (block-list) | 94% | v1/v2 100%, **v3 25%** |
| 4 | Grounding (allow-list) | 97% | 100% (one was an LLM error) |
| 5 | Threshold recalibrated on both eval sets | **100%** | **100%**, 0% wrongly declined |

## Lessons
1. **Prompt rules didn't generalize** on a 4B model (v2: 25%). Hard constraints belong in code.
2. **Block-lists are always one surprise behind** (v3: 25%). Allow-lists generalize.
3. **Catalog edits ripple:** a wording change for grounding pushed a valid question
   below the retrieval threshold. A test now runs every answerable eval question
   through retrieval.
4. **Calibrate on all available data:** the threshold set on the retrieval eval alone
   (0.35) was already too strict for the agent eval.

## Known limits
- v1–v3 were all used for tuning. A held-out v4, written by someone else, is the
  real generalization test.
- Retrieval margin is thin (off-topic max 0.258 vs. answerable min 0.337). Possible
  fix: add breakdown vocabulary to the embedded text.
- About 26 s per question on a laptop CPU.