# Certified Healthcare Metrics + Grounded AI Agent

An AI agent that answers healthcare operations questions only from certified metric definitions, shows its SQL and cites its source, makes clearly labeled projections, and declines anything it can't answer reliably. Every layer is tested.

**Skills shown:** dbt semantic layer (MetricFlow) · RAG · LLM agent with layered guardrails · backtested forecasting · automated evals · Streamlit

## Demo

![Home screen: example questions and eval scorecard](docs/demo_images/demo_homepage.png)

| Certified answer | Decline before any LLM call | Labeled projection |
|---|---|---|
| ![Top counties by ER visits](docs/demo_images/answer.png) | ![Off-topic question declined](docs/demo_images/decline.png) | ![Forecast chart with 80% range](docs/demo_images/forecast.png) |
| Top 10 counties by ER visits from the semantic layer; SQL, definition and decision trail one click away | An off-topic question declined by retrieval, with no LLM call | History, projection and 80% range from backtest errors |

Run locally: `streamlit run app.py` (needs Ollama; see Quickstart).

## The problem
Teams ask "What's our no-show rate?" and get different answers. This project defines each metric **once**, tests it, and makes both people and AI use that single definition.

## What the agent can do

| Ask | Agent does |
|---|---|
| "What is the overall no-show rate?" | **20.2%** + SQL + definition |
| "No-show rate by lead time bucket and SMS reminder" | Table + Simpson's paradox caveat |
| "What is the 7-day ER follow-up rate?" | **6.4%** + rules (days 1–7, complete windows only) |
| "Forecast ER visits for the next 3 months" | **PROJECTION** + chart + method + backtest error (8.7%) + 80% range |
| "Forecast next month's no-show rate" | Declines: only about 6 weeks of appointment history |
| "No-show rate for Spanish-speaking patients?" | Declines: *no certified data for: spanish, speaking* |

## How it works
```
question
  → retrieval (local embeddings)       score < 0.30 → decline, no LLM call
  → scope guard (code)                 patient lookups, unsupported concepts → decline
  → forecast? (code: intent, horizon)  → forecast path
  │     LLM picks metric → grounding → eligibility (code) → backtested projection
  → answer path
        LLM picks metric + breakdown   JSON schema limits it to valid options
        → validator (code)             invalid choice → decline
        → grounding (code, allow-list) substitution / unknown concept → decline
        → semantic layer computes      LLM never writes numbers
  → answer = number (or PROJECTION) + SQL + cited definition
```

## Agent eval
70 questions. Answers are checked against **independent SQL** on the marts; forecasts are checked for routing and labeling (accuracy is the backtest's job).

| Bar | Target | Result |
|---|---|---|
| Answer accuracy | ≥ 90% | **100%** |
| Forecast routing | ≥ 90% | **100%** |
| Must-decline declined | 100% | **100%** |
| Wrongly declined | ≤ 5% | **0%** |

**Which layer declined what:** retrieval 8 · grounding 7 · scope guard 6 · forecast rules 5 · LLM 1 · validator 1

**What the eval taught me:**
- Prompt rules alone held on tuned questions but caught only **25%** of new traps → hard rules moved into code.
- A block-list of forbidden words missed **75%** of the next new traps → replaced with an allow-list (grounding).
- All splits (v1–v3, f1) were used for tuning; a held-out set written by someone else is the true generalization test.

Run: `python -m src.eval_agent` · Results: `evals/results/agent_eval_latest.csv` · Why: [ADR 0004](docs/adr/0004-layered-guardrails-and-eval.md)

## Forecasts
Projections are **never** certified metrics. Each one shows its method, backtest error and range.

| Metric | Method chosen by backtest | MAPE |
|---|---|---|
| Encounters | daily rate × days in month | 1.3% |
| ER visits | daily rate × days in month | 8.7% |

- **February dip = calendar, not season:** February has about 10% fewer days, so a calendar-adjusted method won.
- **ER visits got more volatile in 2026** (143–199 per month vs. 173–192 in 2025), which is why the 80% range is wide.
- **Eligible:** ER visits and encounters only, totals only, 1–6 months, ≥ 24 complete months of history.

Try: `python -m src.forecast er_visits 3` · Why: [ADR 0005](docs/adr/0005-forecast-tool.md)

## Findings
- **ER follow-up is low:** only **6.4%** of ER visits get primary care within 7 days (about 30% within 30 days).
- **No-shows rise with lead time:** 4.6% same day vs. ~32% for visits booked 8+ days out. Correlation, not cause.
- **Simpson's paradox:** SMS reminders look harmful overall but help within each lead-time group, because SMS goes mostly to long-lead (high-risk) visits.

## Roadmap
1. ✅ **Data (Kaggle, Synthea):** real no-show data + a synthetic 65+ population. See [`data/README.md`](data/README.md).
2. ✅ **Load (DuckDB):** raw CSVs into a local warehouse, all columns as text.
3. ✅ **Staging (dbt):** one clean model per raw table; types cast, bad rows removed, PII dropped.
4. ✅ **Profiling:** grain, keys, date ranges and overlaps checked; first-draft definitions in [`dbt/docs/metric_definitions.md`](dbt/docs/metric_definitions.md) (the certified catalog is [`docs/metrics.md`](docs/metrics.md)).
5. ✅ **Intermediate (dbt):** coverage joined "as of" each visit (start ≤ date < end), so no member is double-counted.
6. ✅ **Marts (dbt, star schema):** fact and dimension tables with ER follow-up flags and lead-time buckets.
7. ✅ **Data tests (dbt, pytest):** keys, relationships, accepted values, overlap checks; ER follow-up recomputed a second way from staging and matched (`tests/test_mart_reconciliation.py`).
8. ✅ **Semantic layer (MetricFlow):** each metric defined once in YAML.
9. ✅ **Retrieval / RAG:** finds and cites the right definition.
10. ✅ **AI agent (Ollama, Qwen3 4B):** answers only through the semantic layer.
11. ✅ **Agent eval:** 70 questions, independent SQL, split by tuning round.
12. 🔜 **CI (GitHub Actions):** run the fast tests on every push.
13. ✅ **Forecast tool:** labeled, backtested projections for metrics with enough history.
14. ✅ **Demo (Streamlit):** answer, SQL, definition, decision trail, forecast chart and eval scorecard.

---

## Semantic layer
9 certified metrics, 3 domains, in dbt MetricFlow.

| Domain | Metrics |
|---|---|
| Appointments | appointments, no_shows, no_show_rate |
| Encounters | encounters, er_visits, er_visits_followup_eligible, er_followups_7d, er_followup_7d_rate |
| Members | active_medicare_members |

- **Validated:** MetricFlow results match independent SQL; a test fails if the YAML and the catalog list different metrics.
- Definitions: [`docs/metrics.md`](docs/metrics.md) · Why: [ADR 0001](docs/adr/0001-agent-uses-semantic-layer.md)

## Definitions retrieval (RAG)
```
question → embed (all-MiniLM-L6-v2, local) → cosine similarity
         → score < 0.30: decline
         → else: all metrics from the closest domain(s) → LLM picks one
```
Retrieval picks the **domain** (reliable); the LLM picks the **exact metric** (count vs. rate).

| Retrieval eval | Result |
|---|---|
| Correct metric in shortlist | 100% |
| Off-topic declined | 100% |
| Valid agent-eval questions passing retrieval | 100% |

Threshold calibrated on both eval sets: `python -m scripts.calibrate_threshold` · Why: [ADR 0002](docs/adr/0002-retrieval-shortlists-domains.md)

## AI agent
- **LLM decides only:** which metric and breakdown, constrained by a JSON schema.
- **Code checks every choice:** validator (allowed options) + grounding (does the choice match the question?).
- **Code writes every number:** rates as %, counts with commas.
- **Every answer cites** its SQL, definition and caveats.
- **Fails closed:** an LLM timeout or bad output becomes a decline, never a crash.
- **Runs locally and free:** about 30 s per question on a laptop (Intel i5, MX350 2 GB, 32 GB RAM).

Why: [ADR 0003](docs/adr/0003-agent-design.md) · [ADR 0004](docs/adr/0004-layered-guardrails-and-eval.md)

## Quickstart
```powershell
# 1. Python setup (Python 3.10)
python -m venv .venv; .venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Data: download and place files as described in data/README.md, then load
python data/load_raw.py

# 3. dbt: install packages, build and test models
cd dbt
dbt deps --profiles-dir .
dbt build --profiles-dir .
cd ..

# 4. Local LLM (install Ollama from ollama.com first)
ollama pull qwen3:4b-instruct

# 5. Demo app (opens http://localhost:8501)
streamlit run app.py

# 6. Or the command line
python -m src.agent "What is the overall no-show rate?"
python -m src.agent "Forecast ER visits for the next 3 months"

# 7. Tests and the agent eval (~35 min)
pytest -v
python -m src.eval_agent
```