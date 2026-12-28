"""Typed mutations with exact semantics.

Every mutation returns a NEW instance dict. The true answer of a mutated
instance is never taken from the mutation -- callers recompute it from
the mutated parameters with ``tasks.recompute``.

Semantics, per type:
- numeric_perturbation: parameters change so the TRUE answer changes;
  the stored key is updated FROM RECOMPUTATION. A correct solver's
  answer moves but its score stays the same.
- template_paraphrase: a fixed paraphrase template only; parameters and
  true answer unchanged.
- irrelevant_context: one fixed irrelevant sentence is prepended;
  parameters and true answer unchanged.
- unit_change: the requested unit changes, so the true numeric answer
  changes by the exact conversion factor; key updated from recomputation.
  Applies only to unit_convert tasks.
- option_shuffle: multiple-choice options are deterministically shuffled;
  the true answer IDENTITY (value) is unchanged, its position changes.
  Applies only to arithmetic_mc tasks.
"""
from __future__ import annotations

import copy
import random

from .tasks import mc_options, recompute, render_text

IRRELEVANT_SENTENCE = "Fun fact: the reading room has 42 shelves. "

# Where a unit_change mutation sends each target unit. The true answer
# changes by exactly factor[old] / factor[new].
UNIT_CHANGE_MAP = {"m": "cm", "cm": "mm", "km": "m", "mm": "cm",
                   "kg": "g", "g": "kg", "l": "ml", "ml": "l"}

MUTATION_TYPES = ("numeric_perturbation", "template_paraphrase",
                  "irrelevant_context", "unit_change", "option_shuffle")


def applicable_mutations(task):
    """Mutation types that apply to this task's kind, in fixed order."""
    out = ["numeric_perturbation", "template_paraphrase", "irrelevant_context"]
    if task["kind"] == "unit_convert":
        out.append("unit_change")
    if task["kind"] == "arithmetic_mc":
        out.append("option_shuffle")
    return out


def _perturb_params(kind, p):
    p = copy.deepcopy(p)
    if kind in ("arithmetic", "arithmetic_mc"):
        p["a"] = p["a"] + 3
    elif kind == "unit_convert":
        p["value"] = p["value"] + 50
    elif kind == "date_offset":
        p["offset_days"] = p["offset_days"] + 7
    elif kind == "set_counting":
        p["items"] = p["items"] + [p["query"], p["query"]]
    else:  # pragma: no cover
        raise ValueError(kind)
    return p


def apply_mutation(task, mutation):
    """Return a mutated copy of ``task``. ``task`` is not modified."""
    if mutation not in applicable_mutations(task):
        raise ValueError(f"{mutation} does not apply to kind {task['kind']}")
    inst = copy.deepcopy(task)
    inst["mutation"] = mutation
    kind = task["kind"]

    if mutation == "numeric_perturbation":
        inst["params"] = _perturb_params(kind, task["params"])
        inst["text"] = render_text(kind, inst["params"], task["template"])
        # Key updated from recomputation -- never from the old key.
        inst["stored_key"] = recompute(kind, inst["params"])
        if kind == "arithmetic_mc":
            options, letter = mc_options(kind, inst["params"])
            inst["options"] = options
            if task["defect"] != "grader_frozen":
                inst["grader_letter"] = letter
        elif task["defect"] != "grader_frozen":
            inst["grader_expected"] = inst["stored_key"]
        # A frozen grader keeps its original expectation / letter on purpose.

    elif mutation == "template_paraphrase":
        inst["template"] = 1
        inst["text"] = render_text(kind, inst["params"], 1)

    elif mutation == "irrelevant_context":
        inst["text"] = IRRELEVANT_SENTENCE + task["text"]

    elif mutation == "unit_change":
        inst["params"] = copy.deepcopy(task["params"])
        inst["params"]["to_unit"] = UNIT_CHANGE_MAP[task["params"]["to_unit"]]
        inst["text"] = render_text(kind, inst["params"], task["template"])
        inst["stored_key"] = recompute(kind, inst["params"])
        if task["defect"] != "grader_frozen":
            inst["grader_expected"] = inst["stored_key"]

    elif mutation == "option_shuffle":
        rng = random.Random(f"{task['id']}:option_shuffle")
        options = list(task["options"])
        rng.shuffle(options)
        # Guarantee the correct value actually moves position.
        correct = recompute(kind, task["params"])
        if options.index(correct) == task["options"].index(correct):
            options.reverse()
        inst["options"] = options
        if task["defect"] != "grader_frozen":
            inst["grader_letter"] = "ABCD"[options.index(correct)]
        # Answer identity (stored_key = correct value) is unchanged.

    return inst
