# eval-task-mutation-audit-kit

**When a mutated eval task fails, whose fault is it — the solver's, the
grader's, or the answer key's?** This kit mutates a frozen set of eval
tasks and separates those three causes instead of lumping every failure
into "the model got it wrong."

Pure Python standard library. **No LLM anywhere** — no model calls, no
network, no API keys. All tasks are synthetic and defined by structured
parameters, so the true answer is always recomputed, never trusted.

## What it proves

A score drop after a task is reworded, renumbered, or reshuffled can mean
three very different things: the task stopped measuring capability and
started measuring a grading artifact, the solver is genuinely fragile,
or the answer key went stale. This kit plants each defect in known tasks,
runs an auditor that never sees the planted labels, and scores the
auditor's cause labels against the planted ground truth.

## How it works

1. **Frozen tasks (20).** Five kinds — arithmetic word problems, unit
   conversions, date offsets, set/counting, and multiple-choice
   arithmetic — each defined by **structured parameters**. An independent
   `recompute()` derives the true answer from the parameters alone; it
   never reads a stored key, a mutation label, or a grader expectation.
   Each task also carries a stored answer key, and 4 of the 20 keys are
   deliberately stale.
2. **A deterministic scripted solver** solves each task from its
   text/parameters. Two planted solver variants are fragile by design
   (see below); the rest are robust.
3. **Typed mutations** are applied to every task they fit, producing
   86 audited instances (20 clean controls + 66 mutated).
4. **Cause separation.** For each instance the auditor, in this order:
   - compares the stored key against recomputation → **STALE_KEY**;
   - feeds the known-correct answer **directly to the grader** as a
     probe → if even that fails grading, **BRITTLE_GRADER** (a grading
     artifact);
   - only then grades the solver → if the probe passed but the solver
     failed, **BRITTLE_SOLVER** (a real solver failure, *not* an
     artifact).

## The mutations, with exact semantics

| Mutation | What changes | True answer |
|---|---|---|
| `numeric_perturbation` | Parameters change (e.g. a factor, a value, an offset) | **Changes** — and the stored key is updated *from recomputation* |
| `template_paraphrase` | Wording, using one fixed paraphrase template per kind (no free-form rewriting) | Unchanged |
| `irrelevant_context` | One fixed irrelevant sentence is prepended | Unchanged |
| `unit_change` | Requested unit changes (e.g. m → cm) | Changes by the exact conversion factor; key updated from recomputation |
| `option_shuffle` | Multiple-choice option order (deterministic shuffle) | Identity unchanged; only its position moves |

The centrepiece, pinned in tests and evals: under
`numeric_perturbation` a correct solver's **answer moves but its score
stays the same** (e.g. 42 → 63 on the pinned arithmetic task, still a
pass). A kit that expected the old answer after renumbering would be
measuring its own key, not the solver.

## Planted defects

- **Stale keys (4 tasks)** — the stored key disagrees with recomputation,
  including on the unmutated control.
- **Brittle graders (4 tasks)** — the grader's expectation is frozen at
  the original answer (or, for multiple choice, the original option
  position) and never updated, so it marks correct answers wrong after
  an answer-changing mutation or a shuffle. The probe catches these:
  the known-correct answer itself fails.
- **Brittle solvers (4 tasks)** — the task and grader are sound, but the
  solver pattern-matches the original template wording (breaks under
  paraphrase) or grabs the first number in the text (the irrelevant
  sentence's 42 breaks it). The probe passes; the solver fails.

## Measured results (deterministic demo)

20 tasks → 86 instances. Per-cause counts: **OK 64 · BRITTLE_GRADER 6 ·
BRITTLE_SOLVER 4 · STALE_KEY 12** — 18 grading artifacts in total.

| Mutation | n | Artifacts | Brittle grader | Brittle solver | Stale key | Precision | Recall |
|---|---|---|---|---|---|---|---|
| control | 20 | 4 | 0 | 0 | 4 | 1.0 | 1.0 |
| numeric_perturbation | 20 | 4 | 4 | 0 | 0 | 1.0 | 1.0 |
| template_paraphrase | 20 | 4 | 0 | 2 | 4 | 1.0 | 1.0 |
| irrelevant_context | 20 | 4 | 0 | 2 | 4 | 1.0 | 1.0 |
| unit_change | 4 | 1 | 1 | 0 | 0 | 1.0 | 1.0 |
| option_shuffle | 2 | 1 | 1 | 0 | 0 | 1.0 | 1.0 |

Overall artifact-flag precision/recall against planted ground truth:
**1.0 / 1.0** (tp 18, fp 0, fn 0), and the audit's cause label matches
the planted cause on all 86 instances. Note the stale-key row: stale
keys survive paraphrase and irrelevant-context mutations (12 stale
instances) but are *cleared* by numeric perturbation and unit change,
because those mutations rebuild the key from recomputation — the audit
reports exactly that, rather than flagging staleness forever.

## How this differs from benchmark-credibility-audit-kit

The sibling kit, **benchmark-credibility-audit-kit**, audits a benchmark
from *response patterns* (difficulty, discrimination, verbatim leakage)
and by its own disclosure cannot detect paraphrase effects. This kit
takes the opposite route: it **mutates the tasks themselves** and, with
the grader probe, **separates grader, solver, and key causes** for every
failure — so a paraphrase fragility is measured directly, and a failure
is never blamed on the solver when the grader or the key caused it.

## Quick start

```bash
python3 run_demo.py            # per-mutation fragility report
python3 cli.py demo            # same report via the CLI
python3 cli.py audit --out report.json   # full JSON audit report
python3 -m pytest tests        # 32 tests
python3 evals/run_evals.py     # 15 golden evals -> evals/eval_report.json
```

`evals/eval_report.json` is byte-stable across runs (md5
`f58bbed6068edec0a4448e5d73dd7186` over three consecutive runs at build
time); the audit report's canonical-JSON md5 is pinned inside the evals.

## Project layout

```
mutation_audit/
  tasks.py      frozen tasks, structured parameters, recompute(), planted ground truth
  mutations.py  the five typed mutations with exact semantics
  solver.py     deterministic scripted solver (+ two planted fragile variants)
  grader.py     the grader under audit + the known-correct-answer probe
  audit.py      cause separation, per-mutation fragility report, precision/recall
cli.py          demo / audit commands
run_demo.py     demo entry point
evals/run_evals.py   15 golden evals, report at evals/eval_report.json
tests/          32 pytest tests
```

## Honest scope

This is a personal portfolio project on synthetic data only. The
"solver" and "grader" are deterministic scripts with planted
fragilities, not real models or production graders; the numbers measure
the *auditor's* cause separation against planted ground truth, not any
real system's quality. The paraphrase mutation uses one fixed template
per task kind — it shows the method, not the full space of rewordings a
real benchmark would face.

## License

MIT — see `LICENSE`.
