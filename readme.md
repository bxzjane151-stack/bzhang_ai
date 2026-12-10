# The playground of AI skills learning

## Skill Gaps to Close
Semantic layer, RAG, NL-to-SQL agent, tests and evals

## Project Goal
A certified healthcare metrics domain with a grounded AI agent on top: the agent answers
only from governed definitions, shows its SQL and cites its source, and declines
anything out of scope.


## Project Outline
1. Build one certified healthcare domain, Appointments & Encounters, for a mock value-based primary care group. Then put an AI agent on top that answers only from governed definitions, with an automated eval set that proves its accuracy.
2. Care teams ask simple questions ("What was our no-show rate last month?") and get different answers from different teams. The project shows how one certified definition, tested automatically, fixes that for people and for AI.
   Example questions the agent should handle:
   • What was the no-show rate by center last quarter?
   • What % of high-risk members had a PCP visit in the last 90 days?
   • What % of ER visits had a follow-up encounter within 7 days?
   • How many appointments were completed in a given period?
3. If the data can't answer a question, the agent declines it.

## Action Roadmap

1. ✅ **Data Preparation (Python, Kaggle, Synthea):**
Pulled the open-source Medical Appointment No-show data from Kaggle and generated a synthetic 65+ population with Synthea (`data/README.md`, `load_raw.py`) to get real patient behavior and multi-table EHR data.

2. ✅ **Data Loading (Python, DuckDB):**
Loaded every raw CSV into a local DuckDB warehouse under the `raw` schema, with all columns as text.

3. ✅ **Data Staging (dbt):**
Built one clean model per raw table: renamed columns, cast types, removed impossible rows (negative ages, zero-length coverage) and dropped PII (SSN, names, race, income). Each raw table gets cleaned once, in one place, so every downstream model starts from the same trusted version.

4. ✅ **Data Profiling and Definitions (SQL, Markdown):**
Checked grain, keys, date ranges and coverage overlaps, then wrote down metric definitions (`docs/metric_definitions.md`).

5. ✅ **Intermediate Models (dbt):**
Joined coverage to payers and visits to coverage using an "as of" rule (covered while start ≤ date < end), and flagged each visit as ER or primary care. The half-open date rule prevents double-counting members on days when one coverage period ends and the next begins.

6. ✅ **Marts (dbt, star schema):**
Built the fact and dimension tables the AI agent queries, including 7-day/30-day ER follow-up flags and lead-time buckets. Follow-up windows that haven't closed yet are excluded, so recent weeks don't look worse than they are.

7. ✅ **Data Tests (dbt, pytest):**
Added 50+ tests: unique and not-null keys, foreign keys between tables, accepted values, and custom tests that catch overlapping coverage.
Recalculated the ER follow-up metrics a second way, straight from the staging tables with different SQL, and asserted the results match the marts exactly.

8. ✅ **Semantic Layer (dbt MetricFlow):**
Each metric is defined once in YAML with its formula, filters and allowed breakdowns, so answers stay consistent and testable.

9. ✅ **Definitions Retrieval / RAG (Python):**
Indexed the metric catalog so the agent finds and cites the right definition, and declines questions no metric covers.

10. ✅ **AI Agent (Python, local LLM):**
Answers only through the semantic layer, shows the SQL, cites the definition and caveats, and declines out-of-scope questions.

11. 🔜 **Evaluation and CI (pytest, GitHub Actions):**
About 50 questions (answerable, off-topic and trap) run end to end and scored against independent SQL. Pass bars: ≥ 90% answer accuracy, 100% of must-decline questions declined, ≤ 5% of valid questions wrongly declined.

12. 🔜 **Demo and Documentation (Streamlit):**
A simple chat app showing each answer with its SQL and cited definition.

13. 🔜 **Forecast Extension (Python):**
A separate, clearly labeled projection tool for metrics with enough history (e.g., ER visits), with backtested error. Not a certified metric.

---

## Semantic layer
9 certified metrics across 3 domains, defined in dbt MetricFlow.

| Domain | Metrics |
|---|---|
| Appointments | appointments, no_shows, no_show_rate |
| Encounters | encounters, er_visits, er_visits_followup_eligible, er_followups_7d, er_followup_7d_rate |
| Members | active_medicare_members |

```powershell
cd dbt
$env:DBT_PROFILES_DIR = "."
mf query --metrics no_show_rate --group-by appointment__lead_time_bucket
```

- Definitions: [`docs/metrics.md`](docs/metrics.md)
- Design decision: [ADR 0001](docs/adr/0001-agent-uses-semantic-layer.md)
- Validation: MetricFlow results reconciled against independent SQL; a test fails if the
  metric list in the YAML and in `docs/metrics.md` ever differ.

## Definitions retrieval (RAG)
The agent finds the right metric definitions before querying.

```
question → embed (all-MiniLM-L6-v2, local) → cosine similarity vs. catalog
         → top score < 0.35: decline
         → else: all metrics from the closest domain(s) → LLM picks one
```

| Retrieval eval (32 questions) | Result |
|---|---|
| Correct metric in shortlist | 100% |
| Off-topic declined | 100% |
| Valid questions wrongly declined | 0% |

```powershell
python -m src.eval_retrieval
```

Design decisions: [ADR 0002](docs/adr/0002-retrieval-shortlists-domains.md)

## AI agent
The LLM only **chooses**. Code **validates** every choice. The semantic layer **computes** every number.

```
question → shortlist() ── declined? → decline (no LLM call)
              ↓ candidates
         LLM (Qwen3 4B via Ollama) → JSON {action, metric, group_by, sort, top_n, reason}
              ↓                      (schema lists allowed metrics/breakdowns as enums)
         validator: metric in shortlist? breakdowns allowed for that metric?
              ↓
         query_metric() → number formatted in code + generated SQL + cited definition
```

**Example**

```
> python -m src.agent "What percentage of appointments were missed?"
--- Answer ---
No-show rate: 20.2%
--- SQL ---
SELECT CAST(SUM(case when is_no_show then 1 else 0 end) AS DOUBLE) / ... AS no_show_rate
FROM "warehouse"."main"."fct_appointment"
--- Definition ---
## no_show_rate
- Definition: Share of appointments that were no-shows.
- Caveats: ... SMS looks harmful overall but helpful within each lead-time bucket (Simpson's paradox) ...
```

**Guardrails**
- The LLM never writes a number; values are formatted in code (rates as %, counts with commas).
- Every decline records which layer caught it: `retrieval`, `llm` or `validator`.
- Data limitations reach the user automatically as caveats (partial months, unreliable organization names).
