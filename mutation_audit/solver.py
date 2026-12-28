"""A deterministic scripted solver. No LLM anywhere.

The robust path solves from the task's structured parameters with its
own per-kind logic (written independently of ``tasks.recompute`` --
the solver parses and computes; the recomputer is the ground-truth
oracle, and the tests cross-check that they agree on clean tasks).

Two planted solver fragilities, each tied to one defect label:
- solver_template: the solver pattern-matches the ORIGINAL template's
  wording. A fixed paraphrase template breaks the match and it returns
  "unknown" -- a solver failure on a sound task.
- solver_context: the solver grabs the first number it sees in the text.
  The fixed irrelevant sentence (which contains 42) is prepended by the
  irrelevant_context mutation, so it answers "42" -- again a solver
  failure on a sound task.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from .tasks import UNIT_FACTORS


def _solve_from_params(kind, p):
    if kind in ("arithmetic", "arithmetic_mc"):
        if p["op"] == "multiply":
            value = p["a"] * p["b"]
        elif p["op"] == "add":
            value = p["a"] + p["b"]
        else:
            value = p["a"] - p["b"]
        return str(value)
    if kind == "unit_convert":
        val = p["value"] * UNIT_FACTORS[p["from_unit"]] / UNIT_FACTORS[p["to_unit"]]
        if abs(val - round(val)) < 1e-9:
            return str(int(round(val)))
        return f"{val:.4f}".rstrip("0").rstrip(".")
    if kind == "date_offset":
        start = date.fromisoformat(p["start"])
        return (start + timedelta(days=p["offset_days"])).isoformat()
    if kind == "set_counting":
        return str(sum(1 for x in p["items"] if x == p["query"]))
    raise ValueError(kind)


def solve(instance):
    """Solve one task instance. Returns the answer string.

    For multiple-choice instances the solver returns the LETTER of the
    correct option in the instance's current display order.
    """
    defect = instance.get("defect")
    mutation = instance.get("mutation", "control")

    if defect == "solver_template" and mutation == "template_paraphrase":
        return "unknown"
    if defect == "solver_context" and mutation == "irrelevant_context":
        m = re.search(r"\d+", instance["text"])
        return m.group(0) if m else "unknown"

    answer = _solve_from_params(instance["kind"], instance["params"])
    if instance["kind"] == "arithmetic_mc":
        return "ABCD"[instance["options"].index(answer)]
    return answer
