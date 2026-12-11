"""Pre-LLM checks for requests that are never answerable, whatever the wording.
Dataset mixing and substitution are handled after the LLM by src/grounding.py,
which uses an allow-list and generalizes better than word block-lists."""
import re

# Concepts with no certified metric or breakdown.
UNSUPPORTED = [r"\bdoctor", r"physician", r"\bprovider", r"\bnurse", r"\bcost", r"\bprice",
               r"revenue", r"readmission", r"hedis", r"forecast", r"predict"]

# Individual-level requests.
PATIENT_LEVEL = [r"\blist (the |all )?patients", r"\bwhich patients\b", r"\bpatient\s*#?\d+"]


def scope_guard(question):
    """Return a decline reason, or None if the question may proceed."""
    q = question.lower()
    if any(re.search(p, q) for p in PATIENT_LEVEL):
        return "Individual patient lookups are out of scope."
    for p in UNSUPPORTED:
        m = re.search(p, q)
        if m:
            return f"'{m.group(0).strip()}' is not covered by the certified metrics."
    return None