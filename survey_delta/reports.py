"""Offline, UTF-8 report writers for the CLI."""

import csv
from collections import Counter
from contextlib import contextmanager
from html import escape
import json
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

VERDICTS = {"direct_merge": "可直接合并", "manual_review": "需人工确认", "blocked": "禁止直接合并"}
EN_VERDICTS = {"direct_merge": "Compatible", "manual_review": "Review needed", "blocked": "Unsafe"}
KINDS = {
    "question_added": "新增题目", "question_removed": "删除题目", "question_moved": "题目移动",
    "type_changed": "题型改动", "wording_changed": "措辞变化", "option_added": "新增选项",
    "option_removed": "删除选项", "option_reordered": "共有选项重排", "code_label_changed": "同码标签改变",
    "label_recoded": "同标签换码", "label_recode_ambiguous": "换码对应关系待确认",
    "duplicate_label": "重复标签", "required_changed": "必答设置改变",
    "scale_changed": "量表改变", "metadata_changed": "元数据改变",
}
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f3f5f1;color:#172923;font:16px/1.55 system-ui,sans-serif}
main{max-width:64rem;margin:auto;padding:2rem 1rem}header,article,details{padding:1.15rem;margin:.85rem 0;background:white;border:1px solid #c6cfc8;border-radius:.5rem}
header{border-top:.35rem solid #38594f}h1,h2,h3{line-height:1.2}h1{font-size:clamp(1.85rem,5vw,3rem)}
h3{margin:.4rem 0}.direct_merge{color:#165b42}.manual_review{color:#754b08}.blocked{color:#942521}
dl{display:grid;grid-template-columns:1fr 1fr;gap:1rem}dl div{padding:.65rem;background:#f0f4f0}
dd{margin:0}pre,dd,summary,h3,td,p{overflow-wrap:anywhere;white-space:pre-wrap}pre{margin:0;font:inherit}
table{width:100%;border-collapse:collapse}td,th{padding:.4rem;text-align:left;border-bottom:1px solid #d4ddd6}
summary{cursor:pointer;font-weight:650}summary:focus-visible,a:focus-visible{outline:3px solid #216252}
@media(max-width:38rem){dl{grid-template-columns:1fr}}@media print{article{break-inside:avoid}}
"""


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def _display(value):
    if value is None:
        return "—"
    return escape(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2))


def _write_csv(stream, report):
    writer = csv.writer(stream)
    writer.writerow(("record", "question_id_json", "kind", "severity", "code_json",
                     "label_json", "before_json", "after_json"))
    for event in report["changes"]:
        writer.writerow(("change", _json(event["question_id"]), event["kind"], event.get("severity", ""),
                         _json(event.get("code")), _json(event.get("label")),
                         _json(event["before"]), _json(event["after"])))
    for table in report.get("code_table", []):
        for side in ("before", "after"):
            for opt in table[side]:
                writer.writerow(("code_table", _json(table["question_id"]), side, "",
                                 _json(opt["code"]), _json(opt["label"]), "null", "null"))


def _html_parts(report, lang, include_code_table=True):
    zh = lang == "zh-CN"
    labels = VERDICTS if zh else EN_VERDICTS
    title = "题目定义对比" if zh else "Survey definition comparison"
    before, after = ("旧版", "新版") if zh else ("Before", "After")
    verdict = report["decision"]
    changes = report["changes"]
    totals = Counter(item["decision"] for item in changes)
    yield (f'<!doctype html><html lang="{lang}"><meta charset="utf-8">'
           f'<meta name="viewport" content="width=device-width, initial-scale=1">'
           f'<title>SurveyDelta · {title}</title><style>{CSS}</style><main>'
           f'<header><b>SurveyDelta 1.0</b><h1>{title}</h1>'
           f'<p>{before} · {_display(report["sources"]["old"])}<br>{after} · {_display(report["sources"]["new"])}</p>'
           f'<h2 class="{verdict}">{"整体结论" if zh else "Overall result"} · {labels[verdict]}</h2>')
    yield "<p>" + " · ".join(f"{name} {totals[key]}" for key, name in labels.items()) + "</p>"
    yield f'<p>{_display(report.get("explanation", ""))}</p></header>'
    yield f'<h2>{"变更明细" if zh else "Changes"} · {len(changes)}</h2>'
    if not changes:
        yield "<p>两版定义一致。</p>" if zh else "<p>The two definitions match.</p>"
    for item in changes:
        category = item["decision"]
        kind = item["kind"]
        title = KINDS.get(kind, kind) if zh else kind.replace("_", " ").capitalize()
        yield (f'<article><strong class="{category}">{labels[category]}</strong>'
               f'<h3>{_display(item["question_id"])} · {_display(title)}</h3>')
        for key, caption in (("code", "编码" if zh else "Code"), ("label", "标签" if zh else "Label")):
            if key in item:
                yield f'<p>{caption} · <code>{_display(item[key])}</code></p>'
        yield (f'<p>{_display(item.get("explanation", ""))}</p>'
               f'<dl><div><dt>{before}</dt><dd><pre>{_display(item["before"])}</pre></dd></div>'
               f'<div><dt>{after}</dt><dd><pre>{_display(item["after"])}</pre></dd></div></dl></article>')
    yield '<h2>' + ("编码对照" if zh else "Code tables") + '</h2>'
    if not include_code_table:
        yield '<p>' + ("代码对照表已省略（JSON/CSV 仍保留完整编码表）。" if zh else
                       "Code tables omitted from HTML (still present in JSON and CSV).") + '</p></main></html>\n'
        return
    any_codes = False
    for table in report.get("code_table", []):
        if not (table["before"] or table["after"]):
            continue
        any_codes = True
        yield f'<details><summary>{_display(table["question_id"])}</summary>'
        for key, caption in (("before", before), ("after", after)):
            yield f'<table><caption>{caption}</caption><tr><th scope="col">Code</th><th scope="col">Label</th></tr>'
            for opt in table[key]:
                yield f'<tr><td><code>{_display(opt["code"])}</code></td><td>{_display(opt["label"])}</td></tr>'
            yield '</table>'
        yield '</details>'
    if not any_codes:
        yield '<p>' + ("没有选项编码。" if zh else "No option codes.") + '</p>'
    yield '</main></html>\n'


def render_html(report, lang="zh-CN", include_code_table=True):
    return "".join(_html_parts(report, lang, include_code_table))


def render_markdown(report, lang="zh-CN"):
    """Render a standalone Markdown review summary with escaped table cells."""
    zh = lang == "zh-CN"
    labels = VERDICTS if zh else EN_VERDICTS
    verdict = report["decision"]
    changes = report["changes"]

    def md_cell(value):
        if value is None:
            text = "—"
        elif isinstance(value, str):
            text = value
        else:
            text = json.dumps(value, ensure_ascii=False, sort_keys=True)
        text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        text = text.replace("\\", "\\\\").replace("`", "\\`").replace("|", "\\|")
        return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")

    title = "问卷定义对比" if zh else "Survey definition comparison"
    lines = [
        f"# {title}", "",
        f"- {'旧版' if zh else 'Before'}: {md_cell(report.get('sources', {}).get('old', ''))}",
        f"- {'新版' if zh else 'After'}: {md_cell(report.get('sources', {}).get('new', ''))}",
        f"- {'整体结论' if zh else 'Overall result'}: {labels[verdict]} (`{verdict}`)",
        f"- {'变更数量' if zh else 'Changes'}: {len(changes)}", "",
    ]
    explanation = report.get("explanation", "")
    if explanation:
        lines.extend([md_cell(explanation), ""])
    if changes:
        headers = ("题目 ID", "类型", "严重度", "编码", "标签", "旧值", "新值") if zh else (
            "Question ID", "Kind", "Severity", "Code", "Label", "Before", "After"
        )
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for item in changes:
            row = (
                md_cell(item.get("question_id", "")),
                md_cell(KINDS.get(item.get("kind"), item.get("kind", "")) if zh else item.get("kind", "")),
                md_cell(labels.get(item.get("decision"), item.get("severity", ""))),
                md_cell(item.get("code")) if "code" in item else "—",
                md_cell(item.get("label")) if "label" in item else "—",
                md_cell(item.get("before")),
                md_cell(item.get("after")),
            )
            lines.append("| " + " | ".join(row) + " |")
    else:
        lines.append("两版定义一致。" if zh else "The two definitions match.")
    return "\n".join(lines) + "\n"


def preflight_markdown(path, inputs=()):
    target = Path(path)
    if target.is_symlink() or target.exists():
        raise OSError(f"{target.name}: output already exists")
    if not target.parent.is_dir():
        raise OSError(f"{target.parent}: parent directory does not exist")
    resolved = target.resolve()
    for source in inputs:
        if resolved == source.resolve() or (source.is_dir() and any(
            source.resolve().samefile(p) for p in (resolved.parent, *resolved.parents)
        )):
            raise OSError(f"{target.name}: would overlap an input file or CSV bundle")


def write_markdown(path, report, lang="zh-CN", *, inputs=()):
    """Write a new Markdown summary without overwriting any existing file."""
    target = Path(path)
    preflight_markdown(target, inputs)
    content = render_markdown(report, lang)
    created = False
    try:
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            created = True
            stream.write(content)
    except BaseException:
        if created:
            try:
                target.unlink()
            except OSError:
                pass
        raise


@contextmanager
def _output_lock(directory):
    if os.name == "nt":
        import msvcrt
        # Windows releases byte-range locks when a writer exits. Keep the lock inode stable.
        path = directory / ".survey-delta.lock"
        if path.is_symlink():
            raise OSError("Invalid output lock file")
        with path.open("a+b") as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fd = os.open(directory, os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


def write_reports(directory, report, lang="zh-CN", *, inputs=(), include_code_table=True):
    """Stage all views and restore prior regular files on a failed replacement."""
    directory = Path(directory)
    # CSV inputs accept exactly two files. Even mkdir would invalidate the bundle.
    for source in inputs:
        if source.is_dir():
            parent = directory.absolute()
            while not parent.exists() and parent != parent.parent:
                parent = parent.parent
            if parent.samefile(source):
                raise OSError("Choose an --out directory outside the input CSV bundle.")
    directory.mkdir(parents=True, exist_ok=True)
    names = ("report.json", "report.csv", "report.html")

    def check_targets():
        for name in names:
            target = directory / name
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise OSError(f"{name}: expected a regular output file")
            if target.exists():
                if any(target.samefile(source) for source in inputs):
                    raise OSError(f"{name}: would overwrite an input file. Choose a different --out directory.")

    # Validate before taking the directory lock so rejected comparisons do not
    # leave a persistent .survey-delta.lock beside input files on Windows.
    check_targets()
    with _output_lock(directory), TemporaryDirectory(dir=directory) as temp:
        stage = Path(temp)
        check_targets()
        for name in names:
            target = directory / name
            if target.exists():
                copyfile(target, stage / (name + ".previous"))
        with (stage / "report.json").open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        with (stage / "report.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            _write_csv(stream, report)
        with (stage / "report.html").open("w", encoding="utf-8", newline="\n") as stream:
            stream.writelines(_html_parts(report, lang, include_code_table))
        published = []
        try:
            for name in names:
                os.replace(stage / name, directory / name)
                published.append(name)
        except OSError:
            for name in published:
                backup = stage / (name + ".previous")
                if backup.exists():
                    os.replace(backup, directory / name)
                else:
                    (directory / name).unlink()
            raise
