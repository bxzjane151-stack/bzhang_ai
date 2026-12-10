# ADR 0001: The agent queries a semantic layer, not raw SQL

**Status:** Accepted (12/2026)

## Context
The AI agent answers questions like "What's the no-show rate by lead time?"
If it writes its own SQL, the same question can return different numbers
depending on how it phrases joins and filters. That's unacceptable for
healthcare operations metrics.

## Decision
- All metrics are defined once in dbt MetricFlow YAML (`models/semantic/`).
- The agent can only call `query_metric(metric, group_by)` in `src/semantic_layer.py`.
- That function only accepts whitelisted metrics and breakdowns; anything else raises an error, and the agent declines.
- Business definitions and caveats live in `docs/metrics.md`, which the agent cites.

## Consequences
**Good**
- Same question → same number, every time.
- Business rules (e.g., 7-day follow-up excludes same-day visits and incomplete windows)
  are enforced in one place, not re-implemented per query.
- Unsafe joins are impossible: the appointments and encounters domains share no entity.
- Every answer can show the generated SQL and the cited definition.

**Trade-offs**
- The agent can't answer questions outside the catalog, even easy ones. That's intentional.
- Each query starts a new MetricFlow process (about 3–5 seconds). Fine for a demo; a production version would use the dbt Semantic Layer API.
- Two files describe each metric (YAML + `metrics.md`). A test fails if their metric lists differ.

## Alternatives considered
- **Text-to-SQL agent:** flexible, but not consistent or auditable.
- **Custom Python metric registry:** simpler, but not an industry-standard tool.