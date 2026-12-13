"""Agent: retrieval → scope guard → (forecast path | answer path) → semantic layer → answer.
Answer path:   LLM decision → validator → grounding.
Forecast path: code detects intent + horizon → LLM picks metric → grounding → eligibility."""
import os
import sys
from itertools import groupby

from src.forecast import check_eligible, detect_forecast, forecast, format_forecast
from src.grounding import FORECAST, ground
from src.llm import ask_llm
from src.retrieval import chunk_catalog, scope_rules, shortlist
from src.scope_guard import scope_guard
from src.semantic_layer import list_metrics, query_metric

MAX_GROUP_BY = 2
MAX_ROWS = 20
STRICT_SCHEMA = os.getenv("STRICT_SCHEMA", "1") == "1"   # enums in schema; validator runs either way

SYSTEM = """You route healthcare analytics questions to certified metrics. You never compute numbers.

Rules:
1. Choose action "answer" only if one candidate metric answers the question as defined.
2. Count vs rate: "how many", "number", "total" mean a count metric;
   "percent", "share", "fraction", "rate", "how often" mean a rate metric.
3. Breakdowns: "by", "per", "each", "split by", "monthly", "yearly" ask for a breakdown.
   Pick it from the chosen metric's allowed list. Use [] only if no breakdown is asked. At most 2.
   A filter on an allowed breakdown ("for patients with diabetes") → use that breakdown.
4. Never substitute: if the question needs a breakdown or filter NOT in the allowed list
   (e.g. doctor, provider, nurse, cost), decline. Never pick a different breakdown instead.
5. Never mix datasets: appointment / no-show questions and ER / encounter / Medicare / payer
   questions come from different datasets with different patients. If a question combines them, decline.
6. Decline (metric "none") for causal questions, individual patients,
   or anything in the out-of-scope rules below.
7. sort/top_n: "most", "highest", "top" → sort "desc", top_n 10 unless a number is given.
   "least", "lowest", "fewest" → sort "asc", top_n 10. Otherwise sort "natural", top_n 0 (all rows).
8. reason: at most 12 words.

{rules}"""

FORECAST_SYSTEM = """The user wants a forecast. Pick the ONE candidate metric the forecast is about.
Match the wording exactly: ER / emergency visits → er_visits; all visits or encounters → encounters.
If it is a rate or a no-show metric, still pick it; code decides whether it can be forecast.
You never compute numbers. reason: at most 12 words."""


# ---------- shared helpers ----------

def _allowed():
    return {m["name"]: m["allowed_group_by"] for m in list_metrics()}


def _decline(source, reason):
    return {"action": "decline", "metric": None, "group_by": [], "sort": "natural", "top_n": 0,
            "horizon": None, "source": source, "reason": reason}


def _blocks(candidates, allowed):
    """One block per domain: breakdowns listed once, metrics compact."""
    blocks = []
    for dom, group in groupby(candidates, key=lambda c: c["domain"]):
        group = list(group)
        metrics = "\n".join(c["search_text"].replace("## ", "### ", 1) for c in group)
        blocks.append(f"## {dom}\nAllowed group_by: {allowed[group[0]['id']]}\n{metrics}")
    return "\n\n".join(blocks)


def _enum_or_str(opts):
    return {"type": "string", "enum": opts} if STRICT_SCHEMA else {"type": "string"}


# ---------- decision ----------

def decide(question):
    s = shortlist(question)
    if s["declined"]:
        return _decline("retrieval", "No certified metric matches this question.") | {"candidates": []}

    guard_reason = scope_guard(question)          # never-answerable requests, before the LLM
    if guard_reason:
        return _decline("scope_guard", guard_reason) | {"candidates": []}

    fc = detect_forecast(question)                # code decides: forecast or not, and horizon
    if fc:
        return _decide_forecast(question, s, fc)
    return _decide_answer(question, s)


def _decide_forecast(question, s, fc):
    if fc["reason"]:
        return _decline("forecast_rules", fc["reason"]) | {"candidates": []}
    allowed = _allowed()
    ids = [c["id"] for c in s["candidates"]]
    schema = {"type": "object",
              "properties": {"metric": _enum_or_str(ids),
                             "reason": {"type": "string", "maxLength": 120}},
              "required": ["metric", "reason"]}
    user = f"Question: {question}\n\nCandidate metrics:\n\n{_blocks(s['candidates'], allowed)}"
    try:
        raw = ask_llm(FORECAST_SYSTEM, user, schema)
    except Exception as ex:                       # fail closed
        return _decline("llm_error", f"LLM failed: {type(ex).__name__}") | {"candidates": ids}

    metric = raw.get("metric")
    if metric not in ids:
        return _decline("validator", f"LLM chose '{metric}', not in the shortlist.") | {"candidates": ids}
    g = ground(question, metric, [], [], extra_words=FORECAST)   # no breakdown forecasts, no repair
    if not g["ok"]:
        return _decline("grounding", g["reason"]) | {"candidates": ids}
    reason = check_eligible(metric, fc["horizon"])
    if reason:
        return _decline("forecast_rules", reason) | {"candidates": ids}
    return {"action": "forecast", "metric": metric, "group_by": [], "sort": "natural", "top_n": 0,
            "horizon": fc["horizon"], "horizon_default": fc["default"], "source": "llm",
            "reason": raw.get("reason", ""), "candidates": ids}


def _decide_answer(question, s):
    allowed = _allowed()
    ids = [c["id"] for c in s["candidates"]]
    gb_options = sorted({g for i in ids for g in allowed[i]})
    schema = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["answer", "decline"]},
            "metric": _enum_or_str(ids + ["none"]),
            "group_by": {"type": "array", "items": _enum_or_str(gb_options), "maxItems": MAX_GROUP_BY},
            "sort": {"type": "string", "enum": ["natural", "desc", "asc"]},
            "top_n": {"type": "integer"},
            "reason": {"type": "string", "maxLength": 120},
        },
        "required": ["action", "metric", "group_by", "sort", "top_n", "reason"],
    }
    user = f"Question: {question}\n\nCandidate metrics:\n\n{_blocks(s['candidates'], allowed)}"
    try:
        raw = ask_llm(SYSTEM.format(rules=scope_rules()), user, schema)
    except Exception as ex:                       # timeout, bad JSON, server down → fail closed
        return _decline("llm_error", f"LLM failed: {type(ex).__name__}") | {"candidates": ids}

    d = _validate(raw, ids, allowed)
    if d["action"] == "answer":                   # is the choice grounded in the question?
        g = ground(question, d["metric"], d["group_by"], allowed[d["metric"]])
        if not g["ok"]:
            d = d | _decline("grounding", g["reason"])
        elif g["repaired"]:
            d = d | {"group_by": g["group_by"], "source": "llm+grounding"}
    return d | {"candidates": ids}


def _validate(raw, ids, allowed):
    """Never trust the LLM: re-check every choice in code."""
    d = {"action": raw.get("action"), "metric": raw.get("metric"),
         "group_by": list(dict.fromkeys(raw.get("group_by", [])))[:MAX_GROUP_BY],  # dedupe + cap
         "sort": raw.get("sort") if raw.get("sort") in ("desc", "asc") else "natural",
         "top_n": max(0, min(int(raw.get("top_n") or 0), 50)),                    # clamp 0–50
         "horizon": None, "reason": raw.get("reason", ""), "source": "llm"}
    declined = {"action": "decline", "metric": None, "group_by": [], "sort": "natural", "top_n": 0}

    if d["action"] != "answer":
        return d | declined
    if d["metric"] not in ids:
        return d | declined | {"source": "validator",
                               "reason": f"LLM chose '{d['metric']}', not in the shortlist."}
    bad = [g for g in d["group_by"] if g not in allowed[d["metric"]]]
    if bad:
        return d | declined | {"source": "validator",
                               "reason": f"Breakdown {bad} not allowed for {d['metric']}."}
    if not d["group_by"]:                         # sorting means nothing without a breakdown
        d |= {"sort": "natural", "top_n": 0}
    return d


# ---------- answer ----------

def _label(metric):
    return next(m["label"] for m in list_metrics() if m["name"] == metric)


def _fmt(metric, df):
    """Rates as %, counts with thousands separators. Code formats, never the LLM."""
    out = df.copy()
    if metric.endswith("_rate"):
        out[metric] = (out[metric] * 100).round(1).astype(str) + "%"
    else:
        out[metric] = out[metric].map("{:,.0f}".format)
    return out


def _citation(metric):
    """The metric's catalog section (minus 'Also asked as') + the full domain caveat."""
    lines = next(c for c in chunk_catalog() if c["id"] == metric)["text"].splitlines()
    start = lines.index(f"## {metric}")
    intro = lines[:start]
    i = next((k for k, l in enumerate(intro) if l.startswith("Caveat")), None)
    caveats = []
    if i is not None:
        for l in intro[i:]:                       # take the caveat until the blank line ends it
            if not l.strip():
                break
            caveats.append(l)
    body = [l for l in lines[start:] if "Also asked as" not in l]
    return "\n".join(body + caveats + [f"Source: docs/metrics.md › {metric}"])


def answer(question):
    d = decide(question)
    base = {"question": question, "decision": d, "data": None, "sql": None,
            "citation": None, "forecast": None}

    if d["action"] == "decline":
        options = ", ".join(m["label"] for m in list_metrics())
        text = (f"I can't answer that from the certified metrics. {d['reason']}\n"
                f"I can answer questions about: {options}.")
        return base | {"text": text}

    if d["action"] == "forecast":
        res = forecast(d["metric"], d["horizon"])
        text = format_forecast(res, _label(d["metric"]), d.get("horizon_default", False))
        return base | {"text": text, "data": res.get("rows"), "forecast": res,
                       "citation": _citation(d["metric"])}

    r = query_metric(d["metric"], d["group_by"], limit=d["top_n"] or None, sort=d["sort"])
    shown = _fmt(d["metric"], r["data"])
    label = _label(d["metric"])
    if not d["group_by"]:
        text = f"{label}: {shown.iloc[0][d['metric']]}"
    else:
        text = f"{label} by {', '.join(d['group_by'])}:\n" + shown.head(MAX_ROWS).to_string(index=False)
        if len(shown) > MAX_ROWS:
            text += f"\n... {len(shown) - MAX_ROWS} more rows"
    return base | {"text": text, "data": r["data"], "sql": r["sql"], "citation": _citation(d["metric"])}


if __name__ == "__main__":
    res = answer(" ".join(sys.argv[1:]))
    print("--- Answer ---\n" + res["text"])
    if res["sql"]:
        print("\n--- SQL ---\n" + res["sql"])
    if res["citation"]:
        print("\n--- Definition ---\n" + res["citation"])