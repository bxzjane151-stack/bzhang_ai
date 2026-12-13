"""Streamlit demo: certified healthcare metrics agent with visible guardrails."""
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import requests
import streamlit as st

from src.agent import _fmt, _label, answer
from src.demo_examples import EXAMPLES
from src.forecast import METHOD_LABELS
from src.llm import OLLAMA_URL

st.set_page_config(page_title="Certified Metrics Agent", page_icon="🩺", layout="wide")

RESULTS = Path(__file__).resolve().parent / "evals" / "results" / "agent_eval_latest.csv"
SERIES = "#257de0"          # one metric → one color (validated against a white surface)
TEXT_SECONDARY = "#666666"
CHART_MONTHS = 24           # history shown before the projection

SOURCE_LABELS = {
    "retrieval": "Retrieval: no certified metric is close enough",
    "scope_guard": "Scope guard (code): never-answerable request",
    "grounding": "Grounding check (code): the choice doesn't match the question",
    "validator": "Validator (code): the LLM chose an invalid option",
    "llm": "LLM decision, checked by code",
    "llm+grounding": "LLM decision, breakdown repaired by grounding (code)",
    "forecast_rules": "Forecast rules (code)",
    "llm_error": "LLM error: failed closed",
}


# ---------- helpers ----------

def pretty(col):
    """appointment__lead_time_bucket → lead time bucket"""
    return col.split("__")[-1].replace("_", " ")


def table(df, metric, group_by):
    """Formatted values, readable column names, clean dates."""
    out = _fmt(metric, df)
    for g in group_by:
        if g == "metric_time__month":
            out[g] = pd.to_datetime(out[g]).dt.strftime("%Y-%m")
        elif g == "metric_time__year":
            out[g] = pd.to_datetime(out[g]).dt.strftime("%Y")
    return out.rename(columns=lambda c: pretty(c) if c != metric else _label(metric))


def forecast_chart(f, label):
    """Actual (solid) → projection (dashed, same color) with the 80% range as a band."""
    hist = f["history"].tail(CHART_MONTHS).copy()
    hist["kind"] = "Actual"
    hist["low_80"] = hist["high_80"] = hist["value"]

    proj = f["rows"].rename(columns={"forecast": "value"}).copy()
    proj["month"] = pd.to_datetime(proj["month"])
    proj["kind"] = "Projection"
    bridge = hist.tail(1).assign(kind="Projection")     # connects the dashed line to the last actual
    proj = pd.concat([bridge, proj], ignore_index=True)

    x = alt.X("month:T", title=None,
              axis=alt.Axis(format="%b %Y", grid=False, labelOverlap=True,
                            tickCount={"interval": "month", "step": 3}))
    y = alt.Y("value:Q", title=label, scale=alt.Scale(zero=False))
    tip = [alt.Tooltip("month:T", title="Month", format="%Y-%m"),
           alt.Tooltip("kind:N", title="Type"),
           alt.Tooltip("value:Q", title=label, format=",.0f"),
           alt.Tooltip("low_80:Q", title="80% low", format=",.0f"),
           alt.Tooltip("high_80:Q", title="80% high", format=",.0f")]

    band = alt.Chart(proj).mark_area(color=SERIES, opacity=0.15).encode(
        x=x, y=alt.Y("low_80:Q", scale=alt.Scale(zero=False)), y2="high_80:Q")
    actual = alt.Chart(hist).mark_line(color=SERIES, strokeWidth=2).encode(x=x, y=y)
    projected = alt.Chart(proj).mark_line(color=SERIES, strokeWidth=2, strokeDash=[6, 4]).encode(x=x, y=y)
    proj_points = alt.Chart(proj.iloc[1:]).mark_point(color=SERIES, filled=True, size=64).encode(x=x, y=y)

    both = pd.concat([hist, proj.iloc[1:]], ignore_index=True)
    hover = alt.selection_point(nearest=True, on="pointerover", fields=["month"], empty=False)
    hit = alt.Chart(both).mark_point(opacity=0, size=400).encode(x=x, y=y, tooltip=tip).add_params(hover)
    rule = alt.Chart(both).mark_rule(color="#999999").encode(
        x=x, opacity=alt.condition(hover, alt.value(0.6), alt.value(0)))

    # "Actual" above-left of the last actual point (clear of the dashed start); "Projection" at the end
    actual_label = alt.Chart(hist.tail(1)).mark_text(
        align="right", dx=-8, dy=-14, color=TEXT_SECONDARY).encode(x=x, y=y, text="kind:N")
    proj_label = alt.Chart(proj.tail(1)).mark_text(
        align="left", dx=8, dy=0, color=TEXT_SECONDARY).encode(x=x, y=y, text="kind:N")

    return (band + actual + projected + proj_points + rule + hit + actual_label + proj_label) \
        .properties(height=300)


def show(res):
    d = res["decision"]

    if d["action"] == "decline":
        st.warning(res["text"].split("\n")[0])

    elif d["action"] == "forecast":
        f = res.get("forecast") or {}
        if not f.get("ok"):
            st.warning(res["text"])
        else:
            label = _label(d["metric"])
            st.info("**PROJECTION — not a certified metric.**")
            if d.get("horizon_default"):
                st.caption(f"No time span given, so showing {d['horizon']} months.")
            st.markdown(f"**{label}**, next {d['horizon']} month(s) · "
                        f"method: {METHOD_LABELS[f['method']]}")
            st.altair_chart(forecast_chart(f, label), use_container_width=True)
            st.caption("Solid: actual (certified). Dashed: projection. "
                       "Shaded: 80% range from backtest errors.")
            st.dataframe(f["rows"], hide_index=True)
            with st.expander("Backtest: how the method was chosen"):
                bt = f["backtest"].assign(mape=lambda x: (x.mape * 100).round(1).astype(str) + "%")
                st.dataframe(bt, hide_index=True)
                st.caption(f"History: {f['history_months']} complete months ({f['history_range']}). "
                           "80% range from 12 backtest errors; approximate.")

    else:
        label = _label(d["metric"])
        shown = table(res["data"], d["metric"], d["group_by"])
        if not d["group_by"]:
            st.metric(label, shown.iloc[0][label])
        else:
            st.markdown(f"**{label}** by {', '.join(pretty(g) for g in d['group_by'])}")
            st.dataframe(shown, hide_index=True)

    if res.get("sql"):
        with st.expander("SQL (generated by the semantic layer)"):
            st.code(res["sql"], language="sql")
    if res.get("citation"):
        with st.expander("Certified definition"):
            st.markdown(res["citation"])
    with st.expander("How the agent decided"):
        st.markdown(f"**Decided by:** {SOURCE_LABELS.get(d.get('source'), d.get('source'))}")
        st.json({k: d.get(k) for k in
                 ["action", "metric", "group_by", "sort", "top_n", "horizon", "reason", "candidates"]})


@st.cache_data
def eval_scorecard(mtime):
    """Pass rates from the latest eval run. mtime in the signature refreshes the cache on a new run."""
    r = pd.read_csv(RESULTS)
    r["correct"] = r["correct"].astype(bool)
    ans = r[r.type == "answerable"]
    fc = r[r.type == "forecast"]
    dec = r[r.type.isin(["off_topic", "trap"])]
    return {
        "n": len(r),
        "rows": [
            ("Answer accuracy", ans.correct.mean(), "≥ 90%"),
            ("Forecast routing", fc.correct.mean() if len(fc) else None, "≥ 90%"),
            ("Must-decline declined", dec.correct.mean(), "100%"),
            ("Wrongly declined", (ans.got_action == "decline").mean(), "≤ 5%"),
        ],
    }


def ollama_up():
    try:
        requests.get(OLLAMA_URL, timeout=2)
        return True
    except requests.RequestException:
        return False


# ---------- sidebar ----------

with st.sidebar:
    st.title("🩺 Certified Metrics Agent")
    st.markdown("Answers **only** from certified metric definitions, shows its SQL and "
                "source, labels every projection, and declines what it can't answer reliably.")

    st.subheader("Try an example")
    for q in EXAMPLES:
        if st.button(q, use_container_width=True):
            st.session_state.pending = q

    st.subheader("Eval scorecard")
    if RESULTS.exists():
        mtime = RESULTS.stat().st_mtime
        card = eval_scorecard(mtime)
        lines = ["| Bar | Result | Target |", "|---|---|---|"]
        for name, value, target in card["rows"]:
            shown = "n/a" if value is None else f"{value:.0%}"
            lines.append(f"| {name} | **{shown}** | {target} |")
        st.markdown("\n".join(lines))
        st.caption(f"{card['n']} questions · last run "
                   f"{datetime.fromtimestamp(mtime):%Y-%m-%d}. Answers checked against "
                   "independent SQL. Questions were used during development; "
                   "not a held-out score.")
    else:
        st.caption("No eval results yet. Run: `python -m src.eval_agent`")

    st.subheader("How it works")
    st.markdown("Retrieval → scope guard → LLM picks metric → validator → grounding "
                "→ semantic layer computes. **The LLM never writes a number.**")


# ---------- chat ----------

if not ollama_up():
    st.error("Ollama isn't running. Start it, then run: `ollama pull qwen3:4b-instruct`")

if "history" not in st.session_state:
    st.session_state.history = []

for q, res in st.session_state.history:
    with st.chat_message("user"):
        st.write(q)
    with st.chat_message("assistant"):
        show(res)

question = st.chat_input("Ask about appointments, no-shows, ER visits or Medicare members…") \
    or st.session_state.pop("pending", None)

if question:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Checking certified metrics… (about 30 s on a laptop)"):
            res = answer(question)
        show(res)
    st.session_state.history.append((question, res))