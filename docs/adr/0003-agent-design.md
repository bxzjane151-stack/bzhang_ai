# ADR 0003: The LLM chooses; code validates; the semantic layer computes

**Status:** Accepted (Dec 2026)

## Context
The agent answers healthcare metric questions with a local LLM (Qwen3 4B via
Ollama on a laptop: Intel i5, NVIDIA MX350 2 GB, 32 GB RAM). Small models can
pick wrong options or invent numbers; answers must be exact and auditable.

## Decision
1. **Retrieval gate:** `shortlist()` declines low-score questions with no LLM call.
2. **LLM decides only:** returns JSON `{action, metric, group_by, sort, top_n, reason}`.
   The JSON schema lists allowed metrics and breakdowns as enums (constrained output).
3. **Code validates every choice:** metric must be in the shortlist, breakdowns must be
   allowed for that metric; otherwise decline (`source: validator`).
4. **Code writes numbers:** values come from `query_metric()` and are formatted in code
   (rates as %, counts with commas). The LLM never writes a number.
5. **Every answer cites:** the generated SQL plus the metric's definition and domain caveats.

## Evidence: local model configuration (7 test questions)
| Config | Time / question | Accuracy |
|---|---|---|
| GPU auto-split + enum schema (chosen) | ~10 s | 7/7 |
| CPU only + enum schema | 13–17 s | 7/7 |
| CPU only, no enums | 7–9 s | 6/7 (dropped a required breakdown) |

- Enums don't only block invalid output; they show the model the valid names.
- `num_ctx` 4096 (prompts are ~500 tokens) kept output speed steady.
- Compact prompts (definitions only, one block per domain) cut prompt size to ~500 tokens.

## Consequences
- Forecasts are declined: a projection is not a certified fact, and appointments have
  only ~6 weeks of history. A labeled forecast tool with backtesting is planned (Step 11b).
- About 20 s per full answer locally (LLM ~10 s + two MetricFlow calls).