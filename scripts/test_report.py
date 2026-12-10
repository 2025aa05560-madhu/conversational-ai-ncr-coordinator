"""Run the test suite and write a Markdown results table for the D4 report.

Owner: Member 4 (Data & Testing)

    python scripts/test_report.py
    -> evidence/test_results.md   (paste into the report)
    -> evidence/junit.xml         (raw pytest output)
"""

from __future__ import annotations

import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"


def main() -> int:
    EVIDENCE.mkdir(exist_ok=True)
    junit = EVIDENCE / "junit.xml"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", f"--junitxml={junit}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    print(proc.stdout[-2000:])

    root = ET.parse(junit).getroot()
    suite = root if root.tag == "testsuite" else root.find("testsuite")
    rows, counts = [], {"PASS": 0, "FAIL": 0, "SKIP": 0}
    for case in suite.iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            result = "FAIL"
        elif case.find("skipped") is not None:
            result = "SKIP"
        else:
            result = "PASS"
        counts[result] += 1
        module = case.get("classname", "").split(".")[-1]
        name = case.get("name", "")
        if not module:  # a whole file skipped at collection, e.g. tests.test_scenarios
            module, name = name.split(".")[-1], "(whole file)"
        rows.append(f"| {len(rows) + 1} | `{module}` | `{name}` | {result} | "
                    f"{float(case.get('time', 0)):.3f}s |")

    try:
        import pytest  # noqa: WPS433
        pytest_version = pytest.__version__
    except ImportError:  # pragma: no cover
        pytest_version = "?"

    md = [
        "# Test results (auto-generated)",
        "",
        f"- Run at: {datetime.now().isoformat(timespec='seconds')}",
        f"- Machine: {platform.node()} ({platform.system()} {platform.release()})",
        f"- Python {platform.python_version()}, pytest {pytest_version}",
        f"- Summary: **{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped**",
        "",
        "| # | Module | Test | Result | Time |",
        "|---|---|---|---|---|",
        *rows,
        "",
    ]
    out = EVIDENCE / "test_results.md"
    out.write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)}")
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
