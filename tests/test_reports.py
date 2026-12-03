import json
from pathlib import Path
import tempfile
import unittest

from survey_delta.reports import write_reports


ROOT = Path(__file__).resolve().parents[1]


class ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.report = {"schema_version": 1, "decision": "direct_merge", "changes": [],
                       "sources": {"old": "甲.xlsx", "new": "乙.xlsx"}}

    def test_repeat_replaces_both_reports_and_preserves_other_files(self):
        keep = self.out / "notes.txt"
        keep.write_text("keep", encoding="utf-8")
        write_reports(self.out, self.report)
        self.report["sources"]["new"] = "<New>.xlsx"
        write_reports(self.out, self.report)
        data = json.loads((self.out / "report.json").read_text(encoding="utf-8"))
        page = (self.out / "report.html").read_text(encoding="utf-8")
        self.assertEqual(data, self.report)
        self.assertIn("&lt;New&gt;.xlsx", page)
        self.assertNotIn("<New>", page)
        for verdict in ("可直接合并", "需人工确认", "禁止直接合并"):
            self.assertIn(verdict, page)
        self.assertEqual(keep.read_text(encoding="utf-8"), "keep")

    def test_invalid_output_target_preserves_prior_report(self):
        (self.out / "report.json").write_text("prior", encoding="utf-8")
        (self.out / "report.html").mkdir()
        with self.assertRaises(OSError):
            write_reports(self.out, self.report)
        self.assertEqual((self.out / "report.json").read_text(encoding="utf-8"), "prior")
