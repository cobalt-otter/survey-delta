"""Deterministic label ordering and Markdown summary export tests."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from survey_delta.reports import render_markdown, write_markdown

ROOT = Path(__file__).resolve().parents[1]


class MarkdownV11Tests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_label_order_is_independent_of_pythonhashseed(self):
        old = {"schema_version": 1, "questions": [
            {"question_id": "Q1", "type": "single_choice", "wording": "Pick"}
        ], "options": [
            {"question_id": "Q1", "code": "1", "label": "甲"},
            {"question_id": "Q1", "code": "2", "label": "乙"},
            {"question_id": "Q1", "code": "3", "label": "丙"},
        ]}
        new = {"schema_version": 1, "questions": old["questions"], "options": [
            {"question_id": "Q1", "code": "4", "label": "乙"},
            {"question_id": "Q1", "code": "5", "label": "甲"},
            {"question_id": "Q1", "code": "6", "label": "丁"},
        ]}
        before = self.root / "before.json"
        after = self.root / "after.json"
        before.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
        after.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        snapshots = []
        labels = None
        for seed in ("1", "2", "12345"):
            out = self.root / f"out-{seed}"
            env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONIOENCODING": "utf-8"}
            run = subprocess.run(
                [sys.executable, "-B", "-m", "survey_delta", "compare", str(before), str(after), "--out", str(out)],
                cwd=ROOT, capture_output=True, encoding="utf-8", env=env, timeout=30,
            )
            self.assertIn(run.returncode, (1, 2), run.stderr)
            report = json.loads((out / "report.json").read_text(encoding="utf-8"))
            snapshots.append(report["changes"])
            labels = [c["label"] for c in report["changes"] if c["kind"] == "label_recoded"]
        self.assertEqual(snapshots[0], snapshots[1])
        self.assertEqual(snapshots[0], snapshots[2])
        self.assertEqual(labels, ["甲", "乙"])

    def test_markdown_escapes_html_pipes_and_multiline(self):
        report = {
            "decision": "manual_review", "severity": "review", "explanation": "check <b>x</b>",
            "sources": {"old": "old.md", "new": "new.md"},
            "changes": [{
                "question_id": "Q|1", "kind": "wording_changed", "decision": "manual_review",
                "severity": "review", "before": "line1\n<script>", "after": "a`b|c", "label": "L",
            }],
        }
        zh = render_markdown(report, "zh-CN")
        self.assertIn("# 问卷定义对比", zh)
        self.assertIn("Q\\|1", zh)
        self.assertNotIn("<script>", zh)
        self.assertIn("&lt;script&gt;", zh)
        self.assertIn("<br>", zh)
        en = render_markdown(report, "en")
        self.assertIn("wording_changed", en)
        self.assertIn("Review needed", en)

    def test_cli_writes_markdown_preserves_exit_and_stdout_contract(self):
        before = ROOT / "examples/example-zh.xlsx"
        after = ROOT / "examples/acceptance/q7-code-meaning-changed.xlsx"
        out = self.root / "reports"
        md = self.root / "summary.md"
        run = subprocess.run(
            [sys.executable, "-B", "-m", "survey_delta", "compare", str(before), str(after),
             "--out", str(out), "--markdown", str(md), "--lang", "zh-CN"],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(run.returncode, 2, run.stderr)
        self.assertEqual(len(run.stdout.strip().splitlines()), 4, run.stdout)
        self.assertTrue(md.read_text(encoding="utf-8").startswith("# 问卷定义对比"))
        for name in ("report.json", "report.csv", "report.html"):
            self.assertTrue((out / name).is_file())

        again = subprocess.run(
            [sys.executable, "-B", "-m", "survey_delta", "compare", str(before), str(after),
             "--out", str(out), "--markdown", str(md)],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(again.returncode, 3)
        self.assertIn("output already exists", again.stderr)

    def test_rejected_markdown_target_does_not_touch_existing_reports(self):
        before = ROOT / "examples/example-zh.xlsx"
        after = ROOT / "examples/acceptance/option-reordered.xlsx"
        out = self.root / "reports-clean"
        md = self.root / "existing.md"
        md.write_text("keep me", encoding="utf-8")
        first = subprocess.run(
            [sys.executable, "-B", "-m", "survey_delta", "compare", str(before), str(after), "--out", str(out)],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(first.returncode, 0, first.stderr)
        prior = {p.name: p.read_bytes() for p in out.iterdir()}
        second = subprocess.run(
            [sys.executable, "-B", "-m", "survey_delta", "compare", str(before), str(after),
             "--out", str(out), "--markdown", str(md)],
            cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(second.returncode, 3)
        self.assertEqual(prior, {p.name: p.read_bytes() for p in out.iterdir()})
        self.assertEqual(md.read_text(encoding="utf-8"), "keep me")

    def test_write_markdown_refuses_symlink(self):
        target = self.root / "target.md"
        target.write_text("keep", encoding="utf-8")
        link = self.root / "link.md"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("symlink unavailable")
        report = {"decision": "direct_merge", "sources": {}, "changes": []}
        with self.assertRaises(OSError):
            write_markdown(link, report)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
