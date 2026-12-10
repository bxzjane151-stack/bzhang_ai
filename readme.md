# The playground of AI skills learning

## Skill Gaps to Close:
Semantic layer, RAG, NL-to-SQL Agent, tests

## Project Outline:
1. Goal:  
a. Build one certified healthcare domain, Appointments & Encounters, for a mock value-based primary care group. Then put an AI agent on top that answers only from governed definitions, with an automated eval set that proves its accuracy.  
b. Care teams ask simple questions ("What was our no-show rate last month?") and get different answers from different teams. The project shows how one certified definition, tested automatically, fixes that for people and for AI.  
Example questions the agent must answer:  
• What was the no-show rate by center last quarter?  
• What % of high-risk members had a PCP visit in the last 90 days?  
• What % of ER visits had a follow-up encounter within 7 days?  
• How many appointments were completed in xxx period?  
c. If the background data doesn't include the questions' answer, it should be able to decline the question.  

## Action Roadmap:
1. **Data Preparation (Python, Kaggle, Synthea):**  
Pulled the open-source Medical Appointment No-show data from Kaggle and generated a synthetic 65+ population with Synthea (data/README.md and load_raw.py) to get real patient behavior and multi-table EHR data.  

2. **Data Loading (Python, DuckDB):**  
Loaded every raw CSV into a local DuckDB warehouse under the `raw` schema, with all columns as text.  

3. **Data Staging (dbt):**  
Built one clean model per raw table: renamed columns, cast types, removed impossible rows (negative ages, zero-length coverage) and dropped PII (SSN, names, race, income). Each raw table gets cleaned once, in one place, so every model downstream starts from the same trusted version.  

4. **Data Profiling and Definitions (SQL, Markdown):**  
Checked grain, keys, date ranges and coverage overlaps, then wrote down metric definitions (`docs/metric_definitions.md`).  

5. **Intermediate Models (dbt):**  
Joined coverage to payers and visits to coverage using an "as of" rule (covered while start ≤ date < end), and flagged each visit as ER or primary care. The half-open date rule prevents double-counting members on days when one coverage period ends and the next begins.  

6. **Marts (dbt, star schema):**  
Built final tables (fact and dimensions) that the AI agent will query from, including metrics such as 7-day/30-day ER follow-up flags and lead-time buckets (Follow-up windows that haven't closed yet are excluded, so recent weeks don't look worse than they are).  

7. **Data Tests (dbt, pytest):**  
Added 50+ tests: unique and not-null keys, foreign keys between tables, accepted values, and custom tests that catch overlapping coverage.  
Recalculated the ER follow-up metrics a second way, straight from the staging tables with different SQL, and asserted the results match the marts exactly.  

8. **Semantic Layer (dbt MetricFlow):**
Define each metric in the YAML with formula, filters and allowed breakdown dimensions. The agent answers stay consistent and testable.  

### Semantic layer
9 certified metrics across 3 domains, defined in dbt MetricFlow.

| Domain | Metrics |
|---|---|
| Appointments | appointments, no_shows, no_show_rate |
| Encounters | encounters, er_visits, er_visits_followup_eligible, er_followups_7d, er_followup_7d_rate |
| Members | active_medicare_members |

- Definitions: [`docs/metrics.md`](docs/metrics.md)
- Design decision: [ADR 0001](docs/adr/0001-agent-uses-semantic-layer.md)


9. **Definitions Retrieval/RAG (Python):**  
Index the metric definitions doc so the agent can find and cite the right section. And every answer shows which definition it used, so users can check it.  
question → embed → compare with embedded catalog sections → top match + score
                                                             ├─ high score → use this metric, cite it
                                                             └─ low score / out_of_scope → decline  

### Definitions retrieval (RAG)
The agent finds and cites the right metric definition before querying.
```
question → embed (all-MiniLM-L6-v2, local) → cosine similarity vs. catalog
         → score < 0.35: decline
         → else: all metrics from the closest domain(s) → LLM picks one
```
| Retrieval eval (32 questions) | Result |
|---|---|
| Correct metric in shortlist | 100% |
| Off-topic declined | 100% |
| Valid questions wrongly declined | 0% |

Design decisions: [ADR 0002](docs/adr/0002-retrieval-shortlists-domains.md)  

10. **AI Agent (Python, LLM):**
Agent will answer the question only through the semantic layer, and decline anything out of scope.  
(Start with the free Ollama model)  
The decision step:  
question → shortlist()  ── declined? → decline (no LLM call: fast and free)
              ↓ candidates
         LLM decides: {action, metric, group_by, reason}    ← constrained by a JSON schema(Listed the allowed metric names and breakdowns, so the model doesn't invent)  
              ↓
         code validates every choice                         ← never trust the LLM(Check the chosen breakdown is allowed for the specific metric)  
              ↓
         decision  



