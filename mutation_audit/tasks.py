"""Frozen synthetic eval tasks with structured parameters.

Every task is defined by STRUCTURED PARAMETERS. The true answer is always
RECOMPUTED from those parameters by ``recompute()`` -- an independent
function that never reads a stored key, a mutation label, or a grader
expectation. Some tasks carry a deliberately STALE stored key (planted);
the recomputed answer is the ground truth, the stored key is just data.

Kinds: arithmetic, unit_convert, date_offset, set_counting, arithmetic_mc.
No LLM, no network, stdlib only.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta

# Unit factors to a per-dimension base (metres / grams / millilitres).
UNIT_FACTORS = {
    "mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
    "g": 1.0, "kg": 1000.0,
    "ml": 1.0, "l": 1000.0,
}

# Fixed paraphrase templates only -- no free-form rewriting anywhere.
# Each kind has exactly two renderers: index 0 = original, 1 = paraphrase.
# Both render the SAME parameters, so the true answer cannot change.


def _fmt_num(x):
    """Canonical numeric string: integers without a decimal point,
    otherwise trimmed to at most 4 decimal places."""
    if abs(x - round(x)) < 1e-9:
        return str(int(round(x)))
    return f"{x:.4f}".rstrip("0").rstrip(".")


def _arith_value(p):
    if p["op"] == "multiply":
        return p["a"] * p["b"]
    if p["op"] == "add":
        return p["a"] + p["b"]
    if p["op"] == "subtract":
        return p["a"] - p["b"]
    raise ValueError(f"unknown op {p['op']!r}")


def recompute(kind, params):
    """Independent recomputation of the true answer from parameters only.

    Returns the canonical answer-identity string. For multiple-choice
    tasks this is the correct option VALUE (identity), never its letter.
    """
    p = params
    if kind in ("arithmetic", "arithmetic_mc"):
        return _fmt_num(_arith_value(p))
    if kind == "unit_convert":
        val = p["value"] * UNIT_FACTORS[p["from_unit"]] / UNIT_FACTORS[p["to_unit"]]
        return _fmt_num(val)
    if kind == "date_offset":
        start = date.fromisoformat(p["start"])
        return (start + timedelta(days=p["offset_days"])).isoformat()
    if kind == "set_counting":
        return str(sum(1 for x in p["items"] if x == p["query"]))
    raise ValueError(f"unknown kind {kind!r}")


def _render(kind, p, template):
    """Render task text from parameters using a fixed template index."""
    if kind in ("arithmetic", "arithmetic_mc"):
        if kind == "arithmetic_mc":
            texts = [
                f"A crate holds {p['a']} rows of {p['b']} bottles. How many bottles in total?",
                f"There are {p['a']} rows, and each row contains {p['b']} bottles. What is the total number of bottles?",
            ]
        elif p["op"] == "multiply":
            texts = [
                f"A shop has {p['a']} boxes with {p['b']} items each. How many items in total?",
                f"There are {p['a']} boxes, and every box contains {p['b']} items. What is the total number of items?",
            ]
        elif p["op"] == "add":
            texts = [
                f"Sam has {p['a']} red pens and {p['b']} blue pens. How many pens in total?",
                f"Sam owns {p['a']} red pens plus {p['b']} blue pens. What is the total number of pens?",
            ]
        else:
            texts = [
                f"A team scored {p['a']} points, then lost {p['b']} points. How many points remain?",
                f"Starting from {p['a']} points, a team drops {p['b']} points. How many points are left?",
            ]
        return texts[template]
    if kind == "unit_convert":
        texts = [
            f"Convert {p['value']} {p['from_unit']} to {p['to_unit']}. Give the number only.",
            f"Express {p['value']} {p['from_unit']} in {p['to_unit']}. Give the number only.",
        ]
        return texts[template]
    if kind == "date_offset":
        texts = [
            f"What date is {p['offset_days']} days after {p['start']}? Give the date as YYYY-MM-DD.",
            f"Starting on {p['start']}, move forward {p['offset_days']} days. Which date do you reach? Give the date as YYYY-MM-DD.",
        ]
        return texts[template]
    if kind == "set_counting":
        joined = ", ".join(p["items"])
        texts = [
            f"In the list [{joined}], how many entries are '{p['query']}'?",
            f"Consider the list [{joined}]. Count the entries equal to '{p['query']}'.",
        ]
        return texts[template]
    raise ValueError(kind)


def mc_options(kind, params):
    """Deterministic multiple-choice options for a task.

    Returns (options, correct_letter) where options is a list of value
    strings in display order. The correct value sits at a position derived
    deterministically from the parameters, so a shuffle is reproducible.
    """
    correct = recompute(kind, params)
    c = float(correct)
    distractors = [_fmt_num(c + 1), _fmt_num(c - 1), _fmt_num(c + 10)]
    pos = (int(params["a"]) + int(params["b"])) % 4
    # Build display order so the correct value lands at index pos.
    ordered = distractors[:pos] + [correct] + distractors[pos:]
    return ordered, "ABCD"[pos]


def _stale_value(kind, params):
    """A deliberately wrong stored key: close to, but not, the truth."""
    true = recompute(kind, params)
    if kind == "date_offset":
        d = date.fromisoformat(true) + timedelta(days=1)
        return d.isoformat()
    return _fmt_num(float(true) + 1)


# --- Frozen task specifications -------------------------------------------
# defect: None (clean) | "stale" | "grader_frozen" | "solver_template"
#         | "solver_context"
# Each task carries exactly one planted defect (or none), so the planted
# ground-truth cause of every audited instance is unambiguous.
_SPECS = [
    # Clean controls (8) -- one or two per kind.
    dict(id="arith-clean-1", kind="arithmetic", params=dict(a=6, b=7, op="multiply"), defect=None),
    dict(id="arith-clean-2", kind="arithmetic", params=dict(a=14, b=9, op="add"), defect=None),
    dict(id="unit-clean-1", kind="unit_convert", params=dict(value=150, from_unit="cm", to_unit="m"), defect=None),
    dict(id="unit-clean-2", kind="unit_convert", params=dict(value=2, from_unit="km", to_unit="m"), defect=None),
    dict(id="date-clean-1", kind="date_offset", params=dict(start="2026-01-10", offset_days=5), defect=None),
    dict(id="date-clean-2", kind="date_offset", params=dict(start="2026-03-01", offset_days=20), defect=None),
    dict(id="set-clean-1", kind="set_counting",
         params=dict(items=["apple", "banana", "apple", "orange", "banana", "apple"], query="apple"), defect=None),
    dict(id="mc-clean-1", kind="arithmetic_mc", params=dict(a=4, b=8, op="multiply"), defect=None),
    # Stale keys (4) -- stored key disagrees with recomputation.
    dict(id="arith-stale-1", kind="arithmetic", params=dict(a=12, b=5, op="multiply"), defect="stale"),
    dict(id="unit-stale-1", kind="unit_convert", params=dict(value=250, from_unit="cm", to_unit="m"), defect="stale"),
    dict(id="date-stale-1", kind="date_offset", params=dict(start="2026-06-15", offset_days=10), defect="stale"),
    dict(id="set-stale-1", kind="set_counting",
         params=dict(items=["cat", "dog", "cat", "bird", "cat", "dog"], query="dog"), defect="stale"),
    # Brittle graders (4) -- the grader's expectation is frozen at the
    # original answer / original option position and never updated when a
    # mutation changes the true answer or shuffles the options.
    dict(id="arith-grader-1", kind="arithmetic", params=dict(a=9, b=6, op="multiply"), defect="grader_frozen"),
    dict(id="unit-grader-1", kind="unit_convert", params=dict(value=3, from_unit="m", to_unit="cm"), defect="grader_frozen"),
    dict(id="date-grader-1", kind="date_offset", params=dict(start="2026-09-01", offset_days=14), defect="grader_frozen"),
    dict(id="mc-grader-1", kind="arithmetic_mc", params=dict(a=7, b=3, op="multiply"), defect="grader_frozen"),
    # Brittle solvers (4) -- the task and grader are sound; the solver is
    # fragile to one semantics-preserving mutation type.
    dict(id="arith-solver-template-1", kind="arithmetic", params=dict(a=11, b=4, op="multiply"), defect="solver_template"),
    dict(id="date-solver-template-1", kind="date_offset", params=dict(start="2026-11-05", offset_days=9), defect="solver_template"),
    dict(id="arith-solver-context-1", kind="arithmetic", params=dict(a=18, b=6, op="add"), defect="solver_context"),
    dict(id="set-solver-context-1", kind="set_counting",
         params=dict(items=["red", "blue", "red", "green", "red"], query="red"), defect="solver_context"),
]


def build_tasks():
    """Build the frozen task set. Deterministic; returns fresh copies."""
    tasks = []
    for spec in _SPECS:
        params = copy.deepcopy(spec["params"])
        true = recompute(spec["kind"], params)
        task = {
            "id": spec["id"],
            "kind": spec["kind"],
            "params": params,
            "text": _render(spec["kind"], params, 0),
            "template": 0,
            "stored_key": _stale_value(spec["kind"], params) if spec["defect"] == "stale" else true,
            "defect": spec["defect"],
            # The grader's own expectation. Robust graders track the
            # recomputed truth; a frozen grader keeps the ORIGINAL truth.
            "grader_expected": true,
            "mutation": "control",
        }
        if spec["kind"] == "arithmetic_mc":
            options, letter = mc_options(spec["kind"], params)
            task["options"] = options
            task["grader_letter"] = letter
        tasks.append(task)
    return tasks


def render_text(kind, params, template):
    return _render(kind, params, template)


def planted_cause(task, mutation):
    """Ground truth: the cause PLANTED for this (task, mutation) pair.

    This is what the audit is scored against. It is derived from the
    task's planted defect and the mutation's semantics -- never from the
    audit's own output.
    """
    defect = task["defect"]
    key_updating = mutation in ("numeric_perturbation", "unit_change")
    answer_changing = mutation in ("numeric_perturbation", "unit_change")
    if defect == "stale" and not key_updating:
        return "STALE_KEY"
    if defect == "grader_frozen" and (answer_changing or mutation == "option_shuffle"):
        # A frozen expectation breaks whenever the true answer changes
        # (numeric / unit) or the correct option moves (shuffle).
        return "BRITTLE_GRADER"
    if defect == "solver_template" and mutation == "template_paraphrase":
        return "BRITTLE_SOLVER"
    if defect == "solver_context" and mutation == "irrelevant_context":
        return "BRITTLE_SOLVER"
    return "OK"


ARTIFACT_CAUSES = ("BRITTLE_GRADER", "STALE_KEY")
ALL_CAUSES = ("OK", "BRITTLE_GRADER", "BRITTLE_SOLVER", "STALE_KEY")
