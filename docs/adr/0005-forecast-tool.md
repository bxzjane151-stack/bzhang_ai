# ADR 0005: Forecasts are labeled projections, never certified metrics

**Status:** Accepted (Dec 2026)

## Context
Users ask "how many ER visits next quarter?". Until now every forecast was declined.
A forecast is a model's estimate, not a fact recomputable from the warehouse, so it
must never look like a certified number.

## Decision
- **Separate tool, separate label.** Every answer starts with
  "PROJECTION — not a certified metric" and shows method, backtest error and an 80% range.
- **Code routes, the LLM picks the metric.** Intent, horizon, aggregate-only and
  "by X" breakdown checks are regex in code; the LLM only chooses ER visits vs. encounters.
- **Eligibility in code:** forecastable metrics = er_visits, encounters (counts with
  35 months of history); minimum 24 complete months; horizon 1–6 months; last month
  dropped if incomplete. Appointments (about 6 weeks of data) and rates are declined.
- **Model selection by backtest:** 4 transparent methods, each scored on 12 rolling
  horizon-ahead forecasts (MAPE); lowest error wins, ties go to the simpler method.
- **History comes from the semantic layer**, so a projection starts from certified numbers.

## Evidence
| Metric | Winner | Backtest MAPE (3-month-ahead) | Runner-up |
|---|---|---|---|
| encounters | daily rate × days in month | 1.3% | 2.3% |
| er_visits | daily rate × days in month | 8.7% | trailing mean 9.8% |

- The February dip in encounters was **days-in-month, not seasonality**, which is why
  a calendar-adjusted method was added.
- For ER visits, the 1.1-point edge over the trailing mean is within noise at n = 12.
- The ER 80% range is skewed low: the method over-forecast during the backtest
  because Feb–Apr 2026 ran below average.

Agent eval (split f1, 10 questions): 5/5 forecasts routed correctly, 5/5 forecast traps
declined; v1–v3 unchanged at 100%.

## Consequences
- "Predict ER visits for next quarter" changed from trap to forecast: a **product
  decision** (new capability), not a relabel to improve the score.
- The eval checks routing and labeling; forecast **accuracy** is the backtest's job.
- f1 questions were written after building the tool. Held-out forecast questions are still needed.
- Limits: synthetic data; the 80% range comes from only 12 errors; no breakdown forecasts.