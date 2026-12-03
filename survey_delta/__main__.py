"""Command-line entry point."""

import argparse
from pathlib import Path
import sys

from . import __version__
from .comparison import compare
from .definitions import DefinitionError, load_definition
from .reports import VERDICTS, write_reports


EXIT_CODES = {"direct_merge": 0, "manual_review": 1, "blocked": 2}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="survey-delta", description="Compare XLSX survey definitions.")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(dest="command", required=True)
    diff = commands.add_parser("compare", help="Compare two XLSX definition workbooks")
    diff.add_argument("old", type=Path, help="previous definition workbook")
    diff.add_argument("new", type=Path, help="candidate definition workbook")
    diff.add_argument("--out", type=Path, required=True, metavar="DIRECTORY", help="directory for HTML and JSON")
    args = parser.parse_args(argv)
    try:
        report = compare(load_definition(args.old), load_definition(args.new))
        report["sources"] = {"old": args.old.name, "new": args.new.name}
        write_reports(args.out, report)
    except (DefinitionError, OSError) as exc:
        print(f"SurveyDelta: {exc}", file=sys.stderr)
        return 3
    decision = report["decision"]
    print(f"{VERDICTS[decision]} ({decision}) · {len(report['changes'])} changes")
    print(args.out / "report.html")
    print(args.out / "report.json")
    return EXIT_CODES[decision]


if __name__ == "__main__":
    raise SystemExit(main())
