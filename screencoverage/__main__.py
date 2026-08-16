"""screencoverage — CLI.

Usage:
    screencoverage SCRIPT.txt [--project NAME] [--out out.pdf] [--json out.json]
    python -m screencoverage SCRIPT.txt ...

Outputs a terminal summary and a PDF coverage report (shot list,
continuity check, budget estimate). --json also dumps the raw report.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .coverage import CoverageReport
from .report_pdf import build_pdf


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="screencoverage",
        description="Screenplay text -> shot list, continuity report, "
                    "budget estimate + PDF.")
    ap.add_argument("script", help="path to screenplay .txt (Fountain-ish)")
    ap.add_argument("--project", default=None,
                    help="project name (default: script filename)")
    ap.add_argument("--out", default=None,
                    help="output PDF path (default: <script>_coverage.pdf)")
    ap.add_argument("--json", default=None, metavar="PATH",
                    help="also write the raw report as JSON to PATH")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress terminal summary")
    ap.add_argument("--version", action="version",
                    version=f"screencoverage {__version__}")
    args = ap.parse_args(argv)

    src = Path(args.script)
    if not src.exists():
        print(f"error: script not found: {src}", file=sys.stderr)
        return 2

    text = src.read_text(encoding="utf-8", errors="replace")
    project = args.project or src.stem.replace("_", " ").replace("-", " ").title()

    report = CoverageReport(project).build(text)

    out_pdf = Path(args.out) if args.out else src.with_name(
        f"{src.stem}_coverage.pdf")
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    build_pdf(report, str(out_pdf))

    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2))

    if not args.quiet:
        print_summary(report, out_pdf)

    return 0


def print_summary(report: dict, out_pdf: Path) -> None:
    s = report["summary"]
    b = report["budget_estimate"]
    bar = "─" * 62
    print(bar)
    print(f"  SCREENCOVERAGE — {report['project_name']}")
    print(bar)
    print(f"  scenes {s['total_scenes']}  ·  pages {s['total_pages']:g}  ·  "
          f"locations {s['total_locations']}  ·  "
          f"characters {s['total_characters']}  ·  shots {s['total_shots']}")
    print()
    print("  SHOT LIST (first shot per scene)")
    for sc in report["scenes"]:
        first = sc["shots"][0]["subject"] if sc["shots"] else "—"
        print(f"    {sc['number']:>3}. {sc['heading'][:44]:<46} "
              f"{sc['shot_count']:>2} shots")
        print(f"         e.g. {first[:52]}")
    print()
    print("  CONTINUITY")
    issues = report["continuity_issues"]
    if not issues:
        print("    ✓ clean — no continuity issues detected")
    else:
        width = 76
        for it in issues:
            tag = it.get("severity", "info").upper()
            note = it["note"] if len(it["note"]) <= width else \
                it["note"][:width - 3] + "..."
            print(f"    [{tag}] {it['type']}: {note}")
    print()
    print("  BUDGET ESTIMATE (indie rates)")
    print(f"    total ${b['estimated_total']:,}  ·  "
          f"{b['estimated_shoot_days']:g} shoot days  ·  "
          f"{b['estimated_runtime_minutes']:g} min runtime")
    for k, v in b["cost_breakdown"].items():
        print(f"      {k:<18} ${v:,}")
    print()
    print(f"  PDF report → {out_pdf}")
    print(bar)


if __name__ == "__main__":
    raise SystemExit(main())
