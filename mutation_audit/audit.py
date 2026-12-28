"""The mutation audit: separate the three failure causes.

For every task instance (clean control + each applicable mutation):

1. Recompute the true answer from the structured parameters.
2. STALE_KEY check -- the stored key disagrees with recomputation.
3. Probe -- feed the known-correct answer DIRECTLY to the grader.
   If it fails grading, the cause is BRITTLE_GRADER (a grading
   artifact), whatever the solver did.
4. Only if the probe passes: grade the solver's answer. If the solver
   fails a task whose key and grader are both sound, the cause is
   BRITTLE_SOLVER (a real solver failure, not an artifact).

Cause precedence is exactly that order, so the three causes never blur.
An instance is flagged as an ARTIFACT iff its cause is BRITTLE_GRADER
or STALE_KEY. Per-mutation-type precision/recall score those flags
against the planted ground truth (``tasks.planted_cause``).
"""
from __future__ import annotations

from .grader import grade, probe_answer
from .mutations import applicable_mutations, apply_mutation
from .solver import solve
from .tasks import ARTIFACT_CAUSES, ALL_CAUSES, build_tasks, planted_cause, recompute


def audit_instance(task, instance):
    """Audit one instance of ``task`` and return its record."""
    true = recompute(instance["kind"], instance["params"])
    stale = instance["stored_key"] != true
    probe_pass = grade(instance, probe_answer(instance))
    solver_answer = solve(instance)
    solver_pass = grade(instance, solver_answer)

    if stale:
        cause = "STALE_KEY"
    elif not probe_pass:
        cause = "BRITTLE_GRADER"
    elif not solver_pass:
        cause = "BRITTLE_SOLVER"
    else:
        cause = "OK"

    return {
        "task_id": task["id"],
        "kind": instance["kind"],
        "mutation": instance["mutation"],
        "true_answer": true,
        "stored_key": instance["stored_key"],
        "stale_key": stale,
        "probe_pass": probe_pass,
        "solver_answer": solver_answer,
        "solver_pass": solver_pass,
        "cause": cause,
        "artifact_flag": cause in ARTIFACT_CAUSES,
        "planted_cause": planted_cause(task, instance["mutation"]),
    }


def all_instances(task):
    """The clean control instance plus every applicable mutation."""
    yield task
    for mutation in applicable_mutations(task):
        yield apply_mutation(task, mutation)


def _precision_recall(records):
    tp = sum(1 for r in records if r["artifact_flag"] and r["planted_cause"] in ARTIFACT_CAUSES)
    fp = sum(1 for r in records if r["artifact_flag"] and r["planted_cause"] not in ARTIFACT_CAUSES)
    fn = sum(1 for r in records if not r["artifact_flag"] and r["planted_cause"] in ARTIFACT_CAUSES)
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 4), "recall": round(recall, 4)}


def run_audit(tasks=None):
    """Run the full audit. Deterministic; returns the report dict."""
    tasks = tasks if tasks is not None else build_tasks()
    records = []
    for task in tasks:
        for instance in all_instances(task):
            records.append(audit_instance(task, instance))

    per_cause = {c: 0 for c in ALL_CAUSES}
    for r in records:
        per_cause[r["cause"]] += 1

    mutation_order = ["control", "numeric_perturbation", "template_paraphrase",
                      "irrelevant_context", "unit_change", "option_shuffle"]
    per_mutation = {}
    for mutation in mutation_order:
        subset = [r for r in records if r["mutation"] == mutation]
        if not subset:
            continue
        causes = {c: 0 for c in ALL_CAUSES}
        for r in subset:
            causes[r["cause"]] += 1
        per_mutation[mutation] = {
            "instances": len(subset),
            "causes": causes,
            "artifacts": sum(1 for r in subset if r["artifact_flag"]),
            **_precision_recall(subset),
        }

    return {
        "tasks": len(tasks),
        "instances": len(records),
        "per_cause": per_cause,
        "per_mutation": per_mutation,
        "overall_precision_recall": _precision_recall(records),
        "records": records,
    }


def format_report(report):
    """Human-readable per-mutation-type fragility report."""
    lines = [
        "== eval-task-mutation-audit-kit ==",
        f"tasks={report['tasks']} instances={report['instances']}",
        "per-cause counts: " + "  ".join(
            f"{c}={report['per_cause'][c]}" for c in ALL_CAUSES),
        "",
        f"{'mutation':<24}{'n':>4}{'artifacts':>10}{'BRITTLE_GRADER':>16}"
        f"{'BRITTLE_SOLVER':>16}{'STALE_KEY':>10}{'P':>7}{'R':>7}",
    ]
    for mutation, row in report["per_mutation"].items():
        lines.append(
            f"{mutation:<24}{row['instances']:>4}{row['artifacts']:>10}"
            f"{row['causes']['BRITTLE_GRADER']:>16}{row['causes']['BRITTLE_SOLVER']:>16}"
            f"{row['causes']['STALE_KEY']:>10}{row['precision']:>7}{row['recall']:>7}")
    pr = report["overall_precision_recall"]
    lines.append(f"overall artifact-flag precision={pr['precision']} recall={pr['recall']} "
                 f"(tp={pr['tp']} fp={pr['fp']} fn={pr['fn']})")
    return "\n".join(lines) + "\n"
