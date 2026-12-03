"""Exercise the public comparison command with real, synthetic workbooks."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = Path("examples")
BASELINE = EXAMPLES / "example-zh.xlsx"
FIXTURES = EXAMPLES / "acceptance"
HTML_VERDICTS = {
    "direct_merge": "可直接合并",
    "manual_review": "需人工确认",
    "blocked": "禁止直接合并",
}


class CompareAcceptanceTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(
            prefix=".survey-delta-test-", dir=ROOT
        )
        self.addCleanup(directory.cleanup)
        self.temp = Path(directory.name).relative_to(ROOT)
        self.out = self.temp / "reports"

    def compare(self, candidate, baseline=BASELINE):
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "survey_delta",
                "compare",
                str(baseline),
                str(candidate),
                "--out",
                str(self.out),
            ],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
            check=False,
        )

    def read_reports(self, candidate, code, decision, baseline=BASELINE):
        result = self.compare(candidate, baseline)
        self.assertEqual(result.returncode, code, result.stderr)
        report = json.loads((ROOT / self.out / "report.json").read_text("utf-8"))
        html = (ROOT / self.out / "report.html").read_text("utf-8")
        self.assertEqual(report["decision"], decision)
        self.assertIn("SurveyDelta", html)
        self.assertRegex(html, rf"整体结论[^<]*{HTML_VERDICTS[decision]}")
        return report["changes"], html

    def workbook_variant(self, name, sheet, cell, value, number_format=None):
        candidate = self.temp / f"{name}.xlsx"
        workbook = load_workbook(ROOT / BASELINE)
        try:
            target = workbook[sheet][cell]
            target.value = value
            if number_format is not None:
                target.number_format = number_format
            workbook.save(ROOT / candidate)
        finally:
            workbook.close()
        return candidate

    def assert_invalid(self, candidate, location):
        result = self.compare(candidate)
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn(candidate.name, result.stderr)
        self.assertIn(location, result.stderr)
        self.assertFalse((ROOT / self.out / "report.json").exists())
        self.assertFalse((ROOT / self.out / "report.html").exists())

    def test_unchanged_definitions_can_merge_directly(self):
        changes, _ = self.read_reports(FIXTURES / "unchanged.xlsx", 0, "direct_merge")

        self.assertEqual(changes, [])

    def test_reordered_options_can_merge_directly(self):
        changes, _ = self.read_reports(
            FIXTURES / "option-reordered.xlsx", 0, "direct_merge"
        )

        self.assertEqual(len(changes), 1)
        change = changes[0]
        self.assertEqual(change["kind"], "option_reordered")
        self.assertEqual(change["question_id"], "Q7")
        self.assertEqual(change["decision"], "direct_merge")
        self.assertEqual(change["before"], ["1", "2", "3"])
        self.assertEqual(change["after"], ["3", "1", "2"])

    def test_q7_code_one_with_a_new_label_blocks_direct_merge(self):
        changes, html = self.read_reports(
            FIXTURES / "q7-code-meaning-changed.xlsx", 2, "blocked"
        )

        self.assertEqual(len(changes), 1)
        change = changes[0]
        self.assertEqual(change["kind"], "code_label_changed")
        self.assertEqual(change["question_id"], "Q7")
        self.assertEqual(change["code"], "1")
        self.assertEqual(change["decision"], "blocked")
        self.assertEqual(change["before"], "不同意")
        self.assertEqual(change["after"], "同意")
        self.assertIn("Q7", html)
        self.assertIn("不同意", html)
        self.assertIn("同意", html.replace("不同意", ""))

    def test_duplicate_option_code_identifies_second_occurrence(self):
        self.assert_invalid(FIXTURES / "duplicate-code.xlsx", "Options!B5")

    def test_leading_zero_codes_stay_distinct_in_the_order_report(self):
        changes, _ = self.read_reports(FIXTURES / "leading-zero.xlsx", 0, "direct_merge")

        self.assertEqual(len(changes), 1)
        change = changes[0]
        self.assertEqual(change["kind"], "option_reordered")
        self.assertEqual(change["question_id"], "Q8")
        self.assertEqual(change["before"], ["01", "1"])
        self.assertEqual(change["after"], ["1", "01"])

    def test_wording_only_change_requires_manual_review(self):
        before = "我愿意继续使用这个服务。"
        after = "我愿意继续使用这个服务？"
        candidate = self.workbook_variant("wording", "Questions", "C2", after)
        changes, html = self.read_reports(candidate, 1, "manual_review")

        self.assertEqual(len(changes), 1)
        change = changes[0]
        self.assertEqual(change["kind"], "wording_changed")
        self.assertEqual(change["question_id"], "Q7")
        self.assertEqual(change["decision"], "manual_review")
        self.assertEqual(change["before"], before)
        self.assertEqual(change["after"], after)
        self.assertIn(before, html)
        self.assertIn(after, html)

    def test_same_label_with_a_new_code_blocks_direct_merge(self):
        candidate = self.workbook_variant("recode", "Options", "B2", "01")
        changes, _ = self.read_reports(candidate, 2, "blocked")

        recodes = [change for change in changes if change["kind"] == "label_recoded"]
        self.assertEqual(len(recodes), 1)
        self.assertEqual(recodes[0]["question_id"], "Q7")
        self.assertEqual(recodes[0]["decision"], "blocked")
        self.assertEqual(recodes[0]["before"], "1")
        self.assertEqual(recodes[0]["after"], "01")

    def test_question_type_change_blocks_direct_merge(self):
        candidate = self.workbook_variant("type", "Questions", "B2", "multiple_choice")
        changes, _ = self.read_reports(candidate, 2, "blocked")

        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["kind"], "type_changed")
        self.assertEqual(changes[0]["question_id"], "Q7")
        self.assertEqual(changes[0]["decision"], "blocked")

    def test_same_wording_does_not_align_questions_with_different_ids(self):
        candidate = self.workbook_variant("different-id", "Questions", "A4", "Q10")
        changes, _ = self.read_reports(candidate, 2, "blocked")

        self.assertCountEqual(
            [(change["kind"], change["question_id"]) for change in changes],
            [("question_removed", "Q9"), ("question_added", "Q10")],
        )

    def test_validation_errors_point_to_the_exact_cell(self):
        cases = [
            ("duplicate-id", "Questions", "A4", "Q7", None),
            ("empty-code", "Options", "B2", None, None),
            ("bad-header", "Options", "B1", "option_code", None),
            ("numeric-code", "Options", "B2", 1, "00"),
            ("formula-code", "Options", "B2", '="1"', None),
        ]
        for name, sheet, cell, value, number_format in cases:
            with self.subTest(case=name):
                candidate = self.workbook_variant(name, sheet, cell, value, number_format)
                self.assert_invalid(candidate, f"{sheet}!{cell}")

    def test_html_escapes_workbook_wording(self):
        candidate = self.workbook_variant(
            "html-punctuation", "Questions", "C2", "What does <b>example</b> & mean?"
        )
        _, html = self.read_reports(candidate, 1, "manual_review")

        self.assertIn("&lt;b&gt;example&lt;/b&gt; &amp;", html)
        self.assertNotIn("<b>example</b>", html)

    def test_english_example_is_a_valid_definition(self):
        workbook = EXAMPLES / "example-en.xlsx"
        changes, _ = self.read_reports(workbook, 0, "direct_merge", workbook)

        self.assertEqual(changes, [])

    def test_blank_template_is_a_valid_empty_definition(self):
        workbook = EXAMPLES / "template.xlsx"
        changes, _ = self.read_reports(workbook, 0, "direct_merge", workbook)

        self.assertEqual(changes, [])


if __name__ == "__main__":
    unittest.main()
