"""Write the JSON and self-contained HTML views of one comparison."""

from collections import Counter
from contextlib import contextmanager
import fcntl
from html import escape
import json
import os
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory


VERDICTS = {
    "direct_merge": "可直接合并",
    "manual_review": "需人工确认",
    "blocked": "禁止直接合并",
}
KINDS = {
    "question_added": "新增题目",
    "question_removed": "删除题目",
    "type_changed": "题型改动",
    "wording_changed": "措辞变化，请人工核对含义",
    "option_added": "新增选项",
    "option_removed": "删除选项",
    "option_reordered": "共有选项重排",
    "code_label_changed": "同一编码的标签改变",
    "label_recoded": "同一标签换码",
    "label_recode_ambiguous": "重复标签涉及多组编码，需核对对应关系",
}
CSS = """
* { box-sizing: border-box; } body { margin: 0; background: #f2f4f2; color: #192d28;
font: 16px/1.6 system-ui, sans-serif; } main { max-width: 62rem; margin: auto; padding: 2rem 1.25rem; }
h1 { font-size: clamp(1.8rem, 4vw, 2.8rem); line-height: 1.2; margin: .4rem 0; }
h2, h3 { line-height: 1.35; } h3 { margin: .3rem 0 .75rem; } header, article { background: white;
padding: 1.3rem; margin: .8rem 0; border: 1px solid #cad5cc; border-radius: .55rem; }
header { border-top: .35rem solid #375c51; } .result { font-size: 1.2rem; font-weight: 650; }
.direct_merge { color: #136342; } .manual_review { color: #795000; } .blocked { color: #9a2929; }
ul { display: flex; gap: .5rem 1.4rem; flex-wrap: wrap; padding: 0; list-style: none; }
dl { display: grid; grid-template-columns: 1fr 1fr; gap: .8rem; margin: .8rem 0 0; }
dt { color: #4a5c55; } dd { margin: .2rem 0 0; } dl div { background: #f5f7f3; padding: .6rem; }
pre, p, h3, dd { white-space: pre-wrap; overflow-wrap: anywhere; } pre { margin: 0; font: inherit; }
code { font-size: .95em; } @media (max-width: 35rem) { dl { grid-template-columns: 1fr; } }
@media print { body { background: white; } article { break-inside: avoid; } }
"""


def _display(value):
    if value is None:
        return "—"
    if isinstance(value, str):
        return escape(value)
    return escape(json.dumps(value, ensure_ascii=False, indent=2))


def _card(change):
    verdict = change["decision"]
    detail = ""
    for key, title in (("code", "编码"), ("label", "标签")):
        if key in change:
            detail += f"<p>{title} <code>{_display(change[key])}</code></p>"
    return (f'<article><strong class="{verdict}">{VERDICTS[verdict]}</strong>'
            f'<h3>{_display(change["question_id"])} · {KINDS[change["kind"]]}</h3>{detail}'
            f'<dl><div><dt>旧版</dt><dd><pre>{_display(change["before"])}</pre></dd></div>'
            f'<div><dt>新版</dt><dd><pre>{_display(change["after"])}</pre></dd></div></dl></article>')


def render_html(report):
    verdict, changes = report["decision"], report["changes"]
    counts = Counter(item["decision"] for item in changes)
    totals = "".join(f'<li class="{key}">{label} · {counts[key]}</li>'
                     for key, label in VERDICTS.items())
    cards = "".join(_card(item) for item in changes) or "<p>两版题目定义一致。</p>"
    sources = report["sources"]
    return (f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>SurveyDelta · 题目定义对比</title><style>{CSS}</style></head><body><main>'
            f'<header><b>SurveyDelta v0.1</b><h1>题目定义对比</h1>'
            f'<p>旧版 {_display(sources["old"])}<br>新版 {_display(sources["new"])}</p>'
            f'<p class="result {verdict}">整体结论 · {VERDICTS[verdict]}</p>'
            f'<ul>{totals}</ul><p>结论适用于按题目 ID 与文本编码对齐定义。'
            f'措辞的含义需由人核对。</p></header>'
            f'<h2>变更明细 · {len(changes)}</h2>{cards}</main></body></html>\n')


@contextmanager
def _output_lock(directory):
    # Directory locks serialize writers without leaving a lock file after a crash.
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def write_reports(directory, report):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    content = {"report.json": json.dumps(report, ensure_ascii=False, indent=2) + "\n",
               "report.html": render_html(report)}
    with _output_lock(directory), TemporaryDirectory(dir=directory) as staging:
        stage = Path(staging)
        for name, body in content.items():
            target = directory / name
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise OSError(f"{name}: expected a regular output file")
            (stage / name).write_text(body, encoding="utf-8")
            if target.exists():
                copyfile(target, stage / (name + ".previous"))
        replaced = []
        try:
            for name in content:
                os.replace(stage / name, directory / name)
                replaced.append(name)
        except OSError:
            for name in replaced:
                backup = stage / (name + ".previous")
                if backup.exists():
                    os.replace(backup, directory / name)
                else:
                    (directory / name).unlink()
            raise
