"""
List failed dbt tests and freshness checks as markdown. Prints nothing if all passed.

    python -m pipeline.report_failures

CI uses the output as the body of a GitHub issue.
"""

import json
from pathlib import Path

from pipeline.load.load_raw import ROOT

TARGET = ROOT / "dbt" / "target"


def read_results(path: Path) -> list[dict]:
    # A file is missing when its step never ran, for example after an earlier failure.
    return json.loads(path.read_text())["results"] if path.exists() else []


def short_name(unique_id: str) -> str:
    """test.lumina.my_test.a1b2c3 -> my_test, source.lumina.raw.events -> raw.events"""
    kind, _, *rest = unique_id.split(".")
    return ".".join(rest) if kind == "source" else rest[0]


def build_report(target: Path = TARGET) -> str:
    lines = []
    for result in read_results(target / "run_results.json"):
        if result["status"] in ("fail", "error"):
            detail = " ".join((result.get("message") or "").split())
            lines.append(f"- **{short_name(result['unique_id'])}**: {detail}")
    for result in read_results(target / "sources.json"):
        if result["status"] in ("error", "runtime error"):
            lines.append(f"- **Freshness of {short_name(result['unique_id'])}**: "
                         f"last loaded {result.get('max_loaded_at', 'unknown')}")
    if not lines:
        return ""
    return "\n".join(["These data checks failed on the simulated pipeline:", "", *lines])


if __name__ == "__main__":
    report = build_report()
    if report:
        print(report)
