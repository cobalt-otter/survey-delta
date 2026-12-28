"""Round 2 tests for HTML-only code table omission."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NoCodeTableTests(unittest.TestCase):
    def test_compare_no_code_table_keeps_json_and_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            full = root / "full"
            lean = root / "lean"
            cmd = [sys.executable, "-B", "-m", "survey_delta", "compare",
                   "examples/example-zh.xlsx", "examples/acceptance/q7-code-meaning-changed.xlsx"]
            a = subprocess.run(cmd + ["--out", str(full)], cwd=ROOT,
                               capture_output=True, encoding="utf-8", timeout=30)
            b = subprocess.run(cmd + ["--out", str(lean), "--no-code-table"], cwd=ROOT,
                               capture_output=True, encoding="utf-8", timeout=30)
            self.assertEqual(a.returncode, 2, a.stderr)
            self.assertEqual(b.returncode, 2, b.stderr)
            self.assertEqual(a.stdout.splitlines()[0], b.stdout.splitlines()[0])
            self.assertEqual((full / "report.json").read_bytes(), (lean / "report.json").read_bytes())
            self.assertEqual((full / "report.csv").read_bytes(), (lean / "report.csv").read_bytes())
            full_html = (full / "report.html").read_text(encoding="utf-8")
            lean_html = (lean / "report.html").read_text(encoding="utf-8")
            self.assertIn("<details>", full_html)
            self.assertNotIn("<details>", lean_html)
            self.assertIn("代码对照表已省略", lean_html)
            self.assertLess(len(lean_html), len(full_html))


if __name__ == "__main__":
    unittest.main()
