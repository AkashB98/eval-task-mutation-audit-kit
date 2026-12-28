#!/usr/bin/env python3
"""CLI: demo / audit. Stdlib only, exit 0 on success, 2 on error."""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mutation_audit import format_report, run_audit  # noqa: E402

EXIT_OK, EXIT_ERROR = 0, 2


def demo_text() -> str:
    return format_report(run_audit())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="cli.py")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo")
    p_audit = sub.add_parser("audit")
    p_audit.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "demo":
            sys.stdout.write(demo_text())
            return EXIT_OK
        if args.cmd == "audit":
            report = run_audit()
            if args.out:
                with open(args.out, "w", encoding="utf-8") as fh:
                    fh.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
            else:
                sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
            return EXIT_OK
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
