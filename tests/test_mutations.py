"""Mutation semantics -- including the centrepiece: numeric perturbation
moves a correct solver's ANSWER but not its SCORE."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mutation_audit import apply_mutation, build_tasks, recompute
from mutation_audit.grader import grade
from mutation_audit.mutations import UNIT_CHANGE_MAP
from mutation_audit.solver import solve
from mutation_audit.tasks import UNIT_FACTORS


def _by_id():
    return {t["id"]: t for t in build_tasks()}


def test_numeric_perturbation_answer_moves_score_stays_for_clean_tasks():
    for task in build_tasks():
        if task["defect"] is not None:
            continue
        inst = apply_mutation(task, "numeric_perturbation")
        # The TRUE answer changes (recomputed from the new parameters)...
        assert recompute(inst["kind"], inst["params"]) != recompute(task["kind"], task["params"])
        # ...the stored key was updated from recomputation...
        assert inst["stored_key"] == recompute(inst["kind"], inst["params"])
        # ...the solver's answer moves...
        assert solve(inst) != solve(task)
        # ...but its SCORE stays the same: it still passes.
        assert grade(inst, solve(inst)) is True
        assert grade(task, solve(task)) is True


def test_numeric_perturbation_does_not_mutate_original():
    task = _by_id()["arith-clean-1"]
    apply_mutation(task, "numeric_perturbation")
    assert task["params"] == {"a": 6, "b": 7, "op": "multiply"}
    assert task["mutation"] == "control"


def test_paraphrase_preserves_true_answer_and_params():
    for task in build_tasks():
        inst = apply_mutation(task, "template_paraphrase")
        assert inst["params"] == task["params"]
        assert inst["text"] != task["text"]
        assert recompute(inst["kind"], inst["params"]) == recompute(task["kind"], task["params"])
        assert inst["stored_key"] == task["stored_key"]


def test_irrelevant_context_preserves_true_answer_and_params():
    for task in build_tasks():
        inst = apply_mutation(task, "irrelevant_context")
        assert inst["text"].startswith("Fun fact:")
        assert inst["params"] == task["params"]
        assert recompute(inst["kind"], inst["params"]) == recompute(task["kind"], task["params"])


def test_unit_change_scales_answer_by_exact_factor():
    for task in build_tasks():
        if task["kind"] != "unit_convert":
            continue
        inst = apply_mutation(task, "unit_change")
        old_unit, new_unit = task["params"]["to_unit"], inst["params"]["to_unit"]
        assert new_unit == UNIT_CHANGE_MAP[old_unit]
        expected = float(recompute(task["kind"], task["params"])) * UNIT_FACTORS[old_unit] / UNIT_FACTORS[new_unit]
        assert float(recompute(inst["kind"], inst["params"])) == expected
        assert inst["stored_key"] == recompute(inst["kind"], inst["params"])


def test_unit_change_only_applies_to_unit_tasks():
    task = _by_id()["arith-clean-1"]
    try:
        apply_mutation(task, "unit_change")
    except ValueError:
        pass
    else:
        raise AssertionError("unit_change must reject non-unit tasks")


def test_option_shuffle_preserves_identity_changes_position():
    for task in build_tasks():
        if task["kind"] != "arithmetic_mc":
            continue
        inst = apply_mutation(task, "option_shuffle")
        correct = recompute(task["kind"], task["params"])
        assert sorted(inst["options"]) == sorted(task["options"])   # same options
        assert inst["stored_key"] == correct == task["stored_key"]  # identity unchanged
        assert inst["options"].index(correct) != task["options"].index(correct)  # position moved


def test_option_shuffle_is_deterministic():
    task = _by_id()["mc-clean-1"]
    assert apply_mutation(task, "option_shuffle") == apply_mutation(task, "option_shuffle")


def test_shuffle_only_applies_to_mc_tasks():
    task = _by_id()["date-clean-1"]
    try:
        apply_mutation(task, "option_shuffle")
    except ValueError:
        pass
    else:
        raise AssertionError("option_shuffle must reject non-MC tasks")
