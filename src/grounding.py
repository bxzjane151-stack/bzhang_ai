"""Grounding check, run after the LLM decides. Two deterministic rules:
  (a) every chosen breakdown must be mentioned in the question   → catches substitution
  (b) every word must be explained by the chosen metric, its
      breakdowns, or generic question words                       → catches unknown concepts
Rule (b) is an allow-list: unknown words decline by default, instead of trying
to list every unsupported concept (a block-list that is always one surprise behind)."""
import re
from functools import lru_cache

from src.retrieval import chunk_catalog

MAX_GROUP_BY = 2

GENERIC_WORDS = """
what whats which who whom whose how many much is are was were be been being the a an of for by
per each every in on to at from into our we us you your do does did done have has had there here
it its this that these those and or vs versus with without between across among compare compared
comparison differ difference different split break breakdown broken down group grouped total
overall all number count rate share percent percentage fraction proportion often most highest high
top least lowest low fewest fewer few more less largest smallest biggest get gets got getting
happen happened happens occur occurred recorded record dataset data status within week weeks day
days measure measurement measured metric show me give tell display list see patient patients
people person their they them led current currently now visit visits booked
"""

# Allowed only on the forecast path.
FORECAST_WORDS = """
forecast forecasts forecasting predict predicted prediction projection project projected expect
expected next coming upcoming future will ahead quarter quarters month months year years
one two three four five six twelve
"""

BREAKDOWN_WORDS = {
    "metric_time__month": "month months monthly",
    "metric_time__year": "year years yearly annual annually",
    "appointment__lead_time_bucket": "lead time bucket ahead advance",
    "appointment__age_group": "age group old older young younger",
    "appointment__gender": "gender sex male female men women",
    "appointment__sms_received": "sms text message reminder received",
    "appointment__appointment_weekday": "weekday weekdays day monday tuesday wednesday thursday friday saturday",
    "appointment__neighbourhood": "neighbourhood neighborhood area district",
    "appointment__has_scholarship": "scholarship welfare bolsa",
    "appointment__has_hypertension": "hypertension hypertensive blood pressure",
    "appointment__has_diabetes": "diabetes diabetic",
    "encounter__encounter_class": "class type kind category inpatient outpatient ambulatory wellness urgent",
    "encounter__payer_name_on_date": "payer payers insurance insurer plan",
    "encounter__is_medicare_on_date": "medicare coverage covered status time",
    "organization__organization_name": "clinic clinics organization organisation hospital facility center centre",
    "patient__gender": "gender sex male female men women",
    "patient__county": "county counties",
    "patient__payer_name_as_of_reference": "payer payers insurance insurer plan",
}


def _stem(w):
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("s") and len(w) > 3 and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def words(text):
    """Lowercase letter-only tokens, lightly stemmed (visits → visit, counties → county)."""
    return {_stem(t) for t in re.findall(r"[a-z]+", text.lower()) if len(t) > 1}


GENERIC = words(GENERIC_WORDS)
FORECAST = words(FORECAST_WORDS)
BREAKDOWN_TERMS = {g: words(t) for g, t in BREAKDOWN_WORDS.items()}


@lru_cache(maxsize=1)
def _metric_terms():
    """Each metric's vocabulary comes from the catalog: name + definition + 'Also asked as'."""
    return {c["id"]: words(c["id"].replace("_", " ") + " " + c["search_text"])
            for c in chunk_catalog() if c["id"] != "out_of_scope"}


def ground(question, metric, group_by, allowed, extra_words=None):
    """Return {'ok', 'group_by', 'reason' | 'repaired'} for an LLM choice.
    allowed: breakdowns that may be repaired in (pass [] to disable repair).
    extra_words: additional explained vocabulary (e.g. FORECAST on the forecast path)."""
    q = words(question)

    # (a) every chosen breakdown must be mentioned
    for g in group_by:
        if not BREAKDOWN_TERMS.get(g, set()) & q:
            return {"ok": False, "group_by": group_by,
                    "reason": f"The question doesn't ask for a breakdown by {g.split('__', 1)[1]}."}

    # (b) every word must be explained
    covered = GENERIC | _metric_terms()[metric] | (extra_words or set())
    for g in group_by:
        covered |= BREAKDOWN_TERMS.get(g, set())
    leftover = q - covered

    # deterministic repair: a leftover word that names an allowed breakdown gets added
    added = [g for g in allowed if g not in group_by and BREAKDOWN_TERMS.get(g, set()) & leftover]
    if added and len(group_by) + len(added) <= MAX_GROUP_BY:
        for g in added:
            leftover -= BREAKDOWN_TERMS[g]
        group_by = group_by + added
    else:
        added = []

    if leftover:
        return {"ok": False, "group_by": group_by,
                "reason": f"No certified data for: {', '.join(sorted(leftover))}."}
    return {"ok": True, "group_by": group_by, "repaired": added}