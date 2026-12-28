"""The grader under audit, plus the audit's probe.

``grade`` compares an answer against the grader's OWN expectation
(``grader_expected`` / ``grader_letter``), which is exactly what a real
grader does -- and exactly why a grader whose expectation was frozen
before a mutation grades a correct answer wrong.

``probe_answer`` is the audit's instrument: the known-correct answer,
recomputed from parameters, in the form a perfect solver would submit
(for MC: the letter of the correct option in the current order).
Feeding it directly to the grader separates grader faults from solver
faults: if even the known-correct answer fails, the solver is innocent.
"""
from __future__ import annotations

from .tasks import recompute


def grade(instance, answer):
    """Grade ``answer`` for ``instance`` using the grader's expectation."""
    if instance["kind"] == "arithmetic_mc":
        return answer == instance["grader_letter"]
    return answer == instance["grader_expected"]


def probe_answer(instance):
    """The known-correct answer for this instance, from recomputation."""
    true = recompute(instance["kind"], instance["params"])
    if instance["kind"] == "arithmetic_mc":
        return "ABCD"[instance["options"].index(true)]
    return true
