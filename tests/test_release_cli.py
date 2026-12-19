"""Release commands and transport-safe report regression tests."""

import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from survey_delta.reports import write_reports


ROOT = Path(__file__).resolve().parents[1]


class ReleaseCommands(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "survey_delta", *map(str, args)],
                              cwd=ROOT, capture_output=True, encoding="utf-8", timeout=30)

    def test_template_validate_preview_and_compare(self):
        for fmt, ext in (("json", "json"), ("xlsx", "xlsx"), ("csv", "zip")):
            with self.subTest(fmt=fmt):
                path = self.out / ("blank." + ext)
                made = self.cli("template", path, "--format", fmt)
                self.assertEqual(made.returncode, 0, made.stderr)
                checked = self.cli("validate", path)
                self.assertEqual(checked.returncode, 0, checked.stderr)
                self.assertEqual(json.loads(checked.stdout)["questions"], 0)
                result = self.cli("compare", path, path, "--out", self.out / fmt)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue((self.out / fmt / "report.csv").is_file())
        preview = self.cli("preview", self.out / "blank.zip")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("question_id", json.loads(preview.stdout)["questions"])

    def test_redirected_json_output_is_utf8_with_legacy_console_encoding(self):
        result = subprocess.run(
            [sys.executable, "-m", "survey_delta", "preview", "tests/golden/non-native-bom.zip"],
            cwd=ROOT, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "ascii"},
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("题号", json.loads(result.stdout)["questions"])

    def test_template_preserves_existing_user_file(self):
        target = self.out / "existing.json"
        target.write_text("keep", encoding="utf-8")
        self.assertEqual(self.cli("template", target, "--format", "json").returncode, 3)
        self.assertEqual(target.read_text(encoding="utf-8"), "keep")

    def test_compare_preserves_definition_and_mapping_at_report_paths(self):
        definition = b'{"schema_version":1,"questions":[],"options":[]}'
        mapping = (ROOT / "tests/golden/csv-mapping.json").read_bytes()
        bundle = ROOT / "tests/golden/non-native-bom.zip"
        definition_path = self.out / "definitions/report.json"
        mapping_path = self.out / "headers/report.csv"
        for source, data, args in (
            (definition_path, definition, [definition_path, definition_path]),
            (mapping_path, mapping, [bundle, bundle, "--old-map", mapping_path, "--new-map", mapping_path]),
        ):
            with self.subTest(name=source.name):
                directory = source.parent
                directory.mkdir()
                source.write_bytes(data)
                result = self.cli("compare", *args, "--out", directory)
                self.assertEqual(source.read_bytes(), data)
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertIn(source.name, result.stderr)
                self.assertIn("--out", result.stderr)
                self.assertEqual(list(directory.iterdir()), [source])

    def test_compare_keeps_csv_input_directories_reusable(self):
        tables = {"questions.csv": b"question_id,type,wording\nQ1,text,Name\n",
                  "options.csv": b"question_id,code,label\n"}
        old, new = self.out / "old", self.out / "new"
        for source in (old, new):
            source.mkdir()
            for name, data in tables.items():
                (source / name).write_bytes(data)
        other = self.out / "other.json"
        other.write_bytes(b'{"schema_version":1,"questions":[],"options":[]}')
        for source, target, pair in ((old, old, (old, other)),
                                     (new, new / "nested" / "reports", (other, new))):
            with self.subTest(output=target):
                result = self.cli("compare", *pair, "--out", target)
                self.assertEqual(result.returncode, 3, result.stdout)
                self.assertIn("--out", result.stderr)
                self.assertEqual({p.name: p.read_bytes() for p in source.iterdir()}, tables)
                self.assertEqual(self.cli("validate", source).returncode, 0)

    def test_offline_ui_exports_entry_and_dependencies(self):
        export = self.out / "viewer"
        result = self.cli("ui", "--output", export)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((export / "index.html").is_file())
        self.assertTrue((export / "comparison.js").is_file())
        self.assertTrue((export / "imports.js").is_file())

    def test_csv_preserves_text_and_html_escapes_user_data(self):
        report = {
            "decision": "blocked", "severity": "unsafe", "schema_version": 1,
            "explanation": "Inspect changed labels.",
            "sources": {"old": "A.xlsx", "new": "B.xlsx"},
            "changes": [{"question_id": "=ID", "kind": "code_label_changed",
                         "severity": "unsafe", "decision": "blocked", "code": "01",
                         "before": "<img>", "after": "=field", "explanation": "Review."}],
            "code_table": [{"question_id": "=ID",
                            "before": [{"code": "01", "label": "<img>"}],
                            "after": [{"code": "01", "label": "=field"}]}],
        }
        write_reports(self.out, report)
        rows = list(csv.DictReader(io.StringIO((self.out / "report.csv").read_text("utf-8-sig"))))
        self.assertEqual([x["record"] for x in rows], ["change", "code_table", "code_table"])
        self.assertEqual(json.loads(rows[0]["question_id_json"]), "=ID")
        self.assertEqual(json.loads(rows[0]["code_json"]), "01")
        self.assertEqual(json.loads(rows[2]["label_json"]), "=field")
        self.assertFalse(any(cell.startswith(("=", "+", "@")) for row in rows for cell in row.values()))
        html = (self.out / "report.html").read_text("utf-8")
        self.assertIn("Review.", html)
        self.assertIn("&lt;img&gt;", html)
        self.assertNotIn("<img>", html)
