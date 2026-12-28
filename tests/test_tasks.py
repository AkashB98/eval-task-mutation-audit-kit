"""Frozen task set and recomputation."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mutation_audit import build_tasks, recompute
from mutation_audit.solver import solve


def test_frozen_set_has_20_tasks_with_unique_ids():
    tasks = build_tasks()
    assert len(tasks) == 20
    assert len({t["id"] for t in tasks}) == 20


def test_build_is_deterministic():
    assert build_tasks() == build_tasks()


def test_all_five_kinds_present():
    kinds = {t["kind"] for t in build_tasks()}
    assert kinds == {"arithmetic", "unit_convert", "date_offset",
                     "set_counting", "arithmetic_mc"}


def test_recompute_matches_hand_computed_answers():
    by_id = {t["id"]: t for t in build_tasks()}
    assert recompute("arithmetic", by_id["arith-clean-1"]["params"]) == "42"      # 6*7
    assert recompute("unit_convert", by_id["unit-clean-1"]["params"]) == "1.5"    # 150 cm in m
    assert recompute("unit_convert", by_id["unit-clean-2"]["params"]) == "2000"   # 2 km in m
    assert recompute("date_offset", by_id["date-clean-1"]["params"]) == "2026-01-15"
    assert recompute("set_counting", by_id["set-clean-1"]["params"]) == "3"


def test_recompute_never_reads_stored_key():
    # Corrupting the stored key must not change the recomputed truth.
    task = build_tasks()[0]
    before = recompute(task["kind"], task["params"])
    task["stored_key"] = "definitely-wrong"
    assert recompute(task["kind"], task["params"]) == before


def test_exactly_four_planted_stale_keys_on_unmutated_set():
    stale = [t for t in build_tasks() if t["stored_key"] != recompute(t["kind"], t["params"])]
    assert len(stale) == 4
    assert all(t["defect"] == "stale" for t in stale)


def test_solver_agrees_with_recompute_on_clean_tasks():
    for task in build_tasks():
        if task["defect"] is None:
            answer = solve(task)
            if task["kind"] == "arithmetic_mc":
                assert task["options"]["ABCD".index(answer)] == recompute(task["kind"], task["params"])
            else:
                assert answer == recompute(task["kind"], task["params"])
