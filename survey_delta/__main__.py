"""SurveyDelta's installed offline command line."""

import argparse
import json
from pathlib import Path
from shutil import copytree
import sys
import webbrowser

from . import __version__


EXIT_CODES = {"direct_merge": 0, "manual_review": 1, "blocked": 2}


def _parser():
    parser = argparse.ArgumentParser(prog="survey-delta", description="Compare survey definitions offline / 离线对比问卷定义")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(dest="command", required=True)
    diff = commands.add_parser("compare", help="Compare two definitions / 对比两版定义")
    diff.add_argument("old", type=Path, help="baseline XLSX, JSON or CSV bundle")
    diff.add_argument("new", type=Path, help="candidate XLSX, JSON or CSV bundle")
    diff.add_argument("--out", type=Path, metavar="DIR", required=True)
    diff.add_argument("--old-map", type=Path, help="baseline CSV header mapping JSON")
    diff.add_argument("--new-map", type=Path, help="candidate CSV header mapping JSON")
    diff.add_argument("--lang", choices=("zh-CN", "en"), default="zh-CN", help="HTML report language")
    diff.add_argument("--no-code-table", action="store_true",
                      help="omit code table details from HTML only (JSON/CSV keep full tables)")
    diff.add_argument("--markdown", type=Path, metavar="FILE",
                      help="also write a new Markdown change summary (never overwrites an existing file)")
    valid = commands.add_parser("validate", help="Validate one definition / 校验定义")
    valid.add_argument("input", type=Path)
    valid.add_argument("--map", type=Path, dest="mapping", help="CSV header mapping JSON")
    preview = commands.add_parser("preview", help="Inspect raw CSV bundle headers / 预览 CSV 表头")
    preview.add_argument("input", type=Path)
    blank = commands.add_parser("template", help="Create a blank definition / 生成空白模板")
    blank.add_argument("output", type=Path)
    blank.add_argument("--format", required=True, choices=("xlsx", "csv", "json"), help="csv writes a ZIP bundle")
    ui = commands.add_parser("ui", help="Open or export the offline browser app / 打开或导出离线界面")
    ui.add_argument("--output", type=Path, help="copy the app into a new directory without opening a browser")
    ui.add_argument("--no-open", action="store_true", help="print the entry path without opening a browser")
    return parser


def _ui(args):
    assets = Path(__file__).resolve().with_name("web")
    if not (assets / "index.html").is_file():
        raise OSError("Missing browser assets; reinstall the SurveyDelta wheel.")
    if args.output:
        copytree(assets, args.output)
        entry = args.output / "index.html"
    else:
        entry = assets / "index.html"
    print(entry)
    if not (args.no_open or args.output) and not webbrowser.open(entry.as_uri()):
        print("Open the local HTML file above in a browser.", file=sys.stderr)
    return 0


def _run(args):
    if args.command == "ui":
        return _ui(args)

    from .definitions import load_definition
    from .formats import load_mapping, preview_headers, template

    if args.command == "preview":
        print(json.dumps(preview_headers(args.input), ensure_ascii=False, indent=2))
        return 0
    if args.command == "template":
        if args.output.exists() or args.output.is_symlink():
            raise OSError(f"{args.output.name}: output already exists")
        template(args.output, args.format)
        print(args.output)
        return 0
    if args.command == "validate":
        definition = load_definition(args.input, load_mapping(args.mapping) if args.mapping else None)
        print(json.dumps({"valid": True, "questions": len(definition),
                          "options": sum(len(q["options"]) for q in definition.values())}))
        return 0

    from .comparison import compare
    from .reports import VERDICTS, preflight_markdown, write_markdown, write_reports

    old = load_definition(args.old, load_mapping(args.old_map) if args.old_map else None)
    new = load_definition(args.new, load_mapping(args.new_map) if args.new_map else None)
    report = compare(old, new)
    report["sources"] = {"old": args.old.name, "new": args.new.name}
    inputs = [path for path in (args.old, args.new, args.old_map, args.new_map) if path is not None]
    if args.markdown is not None:
        preflight_markdown(args.markdown, inputs)
    write_reports(args.out, report, args.lang, inputs=inputs,
                  include_code_table=not args.no_code_table)
    if args.markdown is not None:
        write_markdown(args.markdown, report, args.lang, inputs=inputs)
    decision = report["decision"]
    print(f"{VERDICTS[decision]} ({decision}) · {len(report['changes'])} changes")
    for name in ("report.html", "report.json", "report.csv"):
        print(args.out / name)
    return EXIT_CODES[decision]


def main(argv=None):
    # JSON output and diagnostics stay UTF-8 when Windows or a pipeline selects a legacy codec.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty() and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    try:
        return _run(args)
    except (ValueError, OSError) as exc:
        print(f"SurveyDelta: {exc}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("SurveyDelta: cancelled / 已取消", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
