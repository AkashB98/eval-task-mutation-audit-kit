#!/usr/bin/env python3
"""Demo: run the mutation audit over the frozen task set and print the
per-mutation-type fragility report."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mutation_audit import format_report, run_audit


def main():
    print(format_report(run_audit()), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
