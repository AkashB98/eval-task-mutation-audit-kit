"""Golden evals for eval-task-mutation-audit-kit.

SYNTHETIC DATA ONLY. Deterministic: eval_report.json must be
byte-identical across runs. No timestamps or temp paths in the report.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli import main as cli_main  # noqa: E402
from mutation_audit import apply_mutation, build_tasks, recompute, run_audit  # noqa: E402
from mutation_audit.grader import grade, probe_answer  # noqa: E402
from mutation_audit.solver import solve  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = []
REPORT = run_audit()
BY_ID = {t["id"]: t for t in build_tasks()}


def check(name, passed, detail=""):
    RESULTS.append({"name": name, "passed": bool(passed), "detail": detail})
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    return passed


def rec(task_id, mutation):
    return next(r for r in REPORT["records"]
                if r["task_id"] == task_id and r["mutation"] == mutation)


def main():
    print("== golden evals: eval-task-mutation-audit-kit ==")

    md5 = hashlib.md5(json.dumps(REPORT, sort_keys=True).encode()).hexdigest()
    check("E1 audit determinism (report md5 pinned)",
          json.dumps(run_audit(), sort_keys=True) == json.dumps(REPORT, sort_keys=True)
          and md5 == "f1e2bc1595060e8c784f6b7a86040049", f"md5={md5}")

    check("E2 frozen set pinned (20 tasks, 86 instances)",
          REPORT["tasks"] == 20 and REPORT["instances"] == 86)

    check("E3 headline per-cause counts pinned (OK 64, GRADER 6, SOLVER 4, STALE 12)",
          REPORT["per_cause"] == {"OK": 64, "BRITTLE_GRADER": 6,
                                  "BRITTLE_SOLVER": 4, "STALE_KEY": 12})

    check("E4 audit cause equals planted cause on all 86 instances",
          all(r["cause"] == r["planted_cause"] for r in REPORT["records"]))

    check("E5 overall artifact precision/recall pinned (tp 18, fp 0, fn 0, P=R=1.0)",
          REPORT["overall_precision_recall"] == {"tp": 18, "fp": 0, "fn": 0,
                                                 "precision": 1.0, "recall": 1.0})

    check("E6 per-mutation precision/recall all 1.0",
          all(row["precision"] == 1.0 and row["recall"] == 1.0
              for row in REPORT["per_mutation"].values()))

    clean = BY_ID["arith-clean-1"]
    inst = apply_mutation(clean, "numeric_perturbation")
    check("E7 numeric perturbation centrepiece (answer 42->63, score stays pass)",
          recompute(clean["kind"], clean["params"]) == "42"
          and recompute(inst["kind"], inst["params"]) == "63"
          and solve(clean) == "42" and solve(inst) == "63"
          and grade(clean, solve(clean)) and grade(inst, solve(inst)))

    check("E8 paraphrase and irrelevant context never change the true answer",
          all(recompute(i["kind"], i["params"]) == recompute(t["kind"], t["params"])
              for t in build_tasks()
              for i in (apply_mutation(t, "template_paraphrase"),
                        apply_mutation(t, "irrelevant_context"))))

    unit = BY_ID["unit-clean-1"]
    uinst = apply_mutation(unit, "unit_change")
    check("E9 unit change exact factor (150 cm->m = 1.5 becomes 150 cm->cm = 150)",
          recompute(unit["kind"], unit["params"]) == "1.5"
          and recompute(uinst["kind"], uinst["params"]) == "150")

    mc = BY_ID["mc-clean-1"]
    sinst = apply_mutation(mc, "option_shuffle")
    check("E10 shuffle preserves answer identity, moves position, clean MC still passes",
          sinst["stored_key"] == mc["stored_key"]
          and sinst["options"].index(sinst["stored_key"]) != mc["options"].index(mc["stored_key"])
          and rec("mc-clean-1", "option_shuffle")["cause"] == "OK")

    check("E11 probe separates grader from solver (frozen grader fails the known-correct answer)",
          grade(apply_mutation(BY_ID["arith-grader-1"], "numeric_perturbation"),
                probe_answer(apply_mutation(BY_ID["arith-grader-1"], "numeric_perturbation"))) is False
          and rec("arith-grader-1", "numeric_perturbation")["cause"] == "BRITTLE_GRADER")

    check("E12 solver brittleness is not an artifact (probe passes, solver fails, no flag)",
          rec("arith-solver-template-1", "template_paraphrase")["probe_pass"] is True
          and rec("arith-solver-template-1", "template_paraphrase")["cause"] == "BRITTLE_SOLVER"
          and rec("arith-solver-template-1", "template_paraphrase")["artifact_flag"] is False
          and rec("arith-solver-context-1", "irrelevant_context")["solver_answer"] == "42")

    check("E13 stale keys pinned (4 on controls, 12 stale instances, cleared by key-updating mutations)",
          REPORT["per_mutation"]["control"]["causes"]["STALE_KEY"] == 4
          and REPORT["per_cause"]["STALE_KEY"] == 12
          and rec("arith-stale-1", "numeric_perturbation")["cause"] == "OK")

    check("E14 clean tasks are OK under every mutation",
          all(r["cause"] == "OK" for r in REPORT["records"]
              if BY_ID[r["task_id"]]["defect"] is None))

    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cli_main(["demo"])
    check("E15 CLI demo exit 0 and deterministic",
          code == 0 and "BRITTLE_GRADER=6" in buf.getvalue())

    passed = sum(1 for r in RESULTS if r["passed"])
    total_n = len(RESULTS)
    doc = {"passed": passed, "total": total_n, "all_passed": passed == total_n, "evals": RESULTS}
    with open(os.path.join(HERE, "eval_report.json"), "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, sort_keys=True) + "\n")
    print(f"\n{passed}/{total_n} evals passed -> evals/eval_report.json")
    return 0 if passed == total_n else 1


if __name__ == "__main__":
    sys.exit(main())
