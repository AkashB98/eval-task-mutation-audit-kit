"""Cause separation: probe, stale-key check, solver check."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mutation_audit import apply_mutation, build_tasks, run_audit
from mutation_audit.audit import audit_instance
from mutation_audit.grader import grade, probe_answer


def _by_id():
    return {t["id"]: t for t in build_tasks()}


def _record(report, task_id, mutation):
    return next(r for r in report["records"]
                if r["task_id"] == task_id and r["mutation"] == mutation)


def test_headline_counts_pinned():
    report = run_audit()
    assert report["tasks"] == 20
    assert report["instances"] == 86
    assert report["per_cause"] == {"OK": 64, "BRITTLE_GRADER": 6,
                                   "BRITTLE_SOLVER": 4, "STALE_KEY": 12}


def test_audit_cause_matches_planted_cause_on_every_instance():
    report = run_audit()
    for r in report["records"]:
        assert r["cause"] == r["planted_cause"], r


def test_overall_precision_recall_perfect():
    pr = run_audit()["overall_precision_recall"]
    assert pr == {"tp": 18, "fp": 0, "fn": 0, "precision": 1.0, "recall": 1.0}


def test_per_mutation_precision_recall_perfect():
    for row in run_audit()["per_mutation"].values():
        assert row["precision"] == 1.0 and row["recall"] == 1.0


def test_probe_detects_brittle_grader_on_numeric_perturbation():
    task = _by_id()["arith-grader-1"]
    inst = apply_mutation(task, "numeric_perturbation")
    # Even the known-correct answer fails this grader.
    assert grade(inst, probe_answer(inst)) is False
    rec = audit_instance(task, inst)
    assert rec["cause"] == "BRITTLE_GRADER" and rec["artifact_flag"] is True


def test_probe_passes_but_solver_fails_means_brittle_solver_not_artifact():
    report = run_audit()
    rec = _record(report, "arith-solver-template-1", "template_paraphrase")
    assert rec["probe_pass"] is True and rec["solver_pass"] is False
    assert rec["cause"] == "BRITTLE_SOLVER" and rec["artifact_flag"] is False


def test_context_brittle_solver_grabs_irrelevant_number():
    report = run_audit()
    rec = _record(report, "arith-solver-context-1", "irrelevant_context")
    assert rec["solver_answer"] == "42"  # the number in the irrelevant sentence
    assert rec["cause"] == "BRITTLE_SOLVER"


def test_stale_key_detected_on_clean_control():
    report = run_audit()
    rec = _record(report, "date-stale-1", "control")
    assert rec["stale_key"] is True and rec["cause"] == "STALE_KEY"
    assert rec["artifact_flag"] is True


def test_stale_key_cleared_when_numeric_perturbation_updates_key():
    # The mutation rebuilds the key from recomputation, so the planted
    # staleness is gone -- and the audit must say OK, not STALE_KEY.
    report = run_audit()
    rec = _record(report, "arith-stale-1", "numeric_perturbation")
    assert rec["stale_key"] is False and rec["cause"] == "OK"


def test_shuffle_breaks_frozen_position_grader():
    report = run_audit()
    rec = _record(report, "mc-grader-1", "option_shuffle")
    assert rec["probe_pass"] is False and rec["cause"] == "BRITTLE_GRADER"
    # The clean MC task's grader tracks the shuffle and stays OK.
    clean = _record(report, "mc-clean-1", "option_shuffle")
    assert clean["cause"] == "OK" and clean["solver_pass"] is True


def test_clean_controls_are_all_ok():
    report = run_audit()
    for r in report["records"]:
        task_defect = _by_id()[r["task_id"]]["defect"]
        if task_defect is None:
            assert r["cause"] == "OK", r


def test_per_mutation_instance_counts():
    pm = run_audit()["per_mutation"]
    assert pm["control"]["instances"] == 20
    assert pm["numeric_perturbation"]["instances"] == 20
    assert pm["template_paraphrase"]["instances"] == 20
    assert pm["irrelevant_context"]["instances"] == 20
    assert pm["unit_change"]["instances"] == 4
    assert pm["option_shuffle"]["instances"] == 2
