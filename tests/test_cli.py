"""CLI behaviour."""
import io
import json
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli import main as cli_main


def test_cli_demo_exits_zero_and_prints_headline():
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cli_main(["demo"])
    out = buf.getvalue()
    assert code == 0
    assert "BRITTLE_GRADER=6" in out and "STALE_KEY=12" in out


def test_cli_audit_writes_json_report(tmp_path):
    out = tmp_path / "report.json"
    assert cli_main(["audit", "--out", str(out)]) == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["instances"] == 86 and doc["tasks"] == 20


def test_cli_demo_is_deterministic():
    a, b = io.StringIO(), io.StringIO()
    with redirect_stdout(a):
        cli_main(["demo"])
    with redirect_stdout(b):
        cli_main(["demo"])
    assert a.getvalue() == b.getvalue()
