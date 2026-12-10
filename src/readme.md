# This folder includes the Python code that the agent will use

Agent: query_metric("no_show_rate", ["appointment__lead_time_bucket"])
   │
   ▼
1. Is "no_show_rate" an approved metric?            ── no → ValueError (agent declines)
   │ yes → it's in the "appointments" domain
   ▼
2. Is every breakdown allowed for that domain?      ── no → ValueError (agent declines)
   │ yes
   ▼
3. Run `mf query ... --csv`      → data table
4. Run `mf query ... --explain`  → the SQL MetricFlow wrote
   │
   ▼
Return {metric, domain, group_by, data, sql}