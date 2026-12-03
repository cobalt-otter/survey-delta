"""Exercise the public CLI against shared, synthetic browser parity cases."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "tests" / "golden" / "cases.json"
CASES = json.loads(MANIFEST.read_text(encoding="utf-8"))
BEFORE = "examples/v1/before.xlsx"
DECISIONS = {"compatible": "direct_merge", "review": "manual_review", "unsafe": "blocked"}
COMPARE_FIELDS = ("schema_version", "decision", "severity", "explanation", "changes", "code_table")


def project_path(path):
    return ROOT / path


def compare_cli(case, output):
    args = [
        sys.executable, "-m", "survey_delta", "compare",
        str(project_path(case.get("old", BEFORE))), str(project_path(case["new"])),
        "--out", str(output),
    ]
    for side in ("old", "new"):
        if side + "_map" in case:
            args.extend([f"--{side}-map", str(project_path(case[side + "_map"]))])
    return subprocess.run(
        args, cwd=ROOT, capture_output=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=30, check=False,
    )


def verify_cli(test, case, output):
    result = compare_cli(case, output)
    test.assertEqual(result.returncode, case["exit"], result.stderr)
    if "location" in case:
        test.assertIn(Path(case["new"]).name, result.stderr)
        test.assertIn(case["location"], result.stderr)
        for extension in ("json", "csv", "html"):
            test.assertFalse((output / f"report.{extension}").exists())
        return None

    for extension in ("json", "csv", "html"):
        path = output / f"report.{extension}"
        test.assertTrue(path.is_file() and path.stat().st_size > 0, f"Missing {path.name}: {result.stderr}")
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    verify_report(test, case, report)
    return report


def verify_report(test, case, report):
    test.assertEqual(report["schema_version"], 1)
    test.assertEqual(report["severity"], case["severity"])
    test.assertEqual(report["decision"], DECISIONS[case["severity"]])
    test.assertTrue(report["explanation"].strip())
    changes = report["changes"]
    if "changes" in case:
        test.assertCountEqual(
            [(change["question_id"], change["kind"]) for change in changes],
            [(change["question_id"], change["kind"]) for change in case["changes"]],
        )
    for expected in case.get("changes", case.get("selected_changes", [])):
        matching = [
            change for change in changes if all(change.get(key) == value for key, value in expected.items())
        ]
        test.assertEqual(len(matching), 1, (expected, changes))
        test.assertTrue(matching[0]["explanation"].strip())
    if "q7_codes" in case:
        q7 = next(row for row in report["code_table"] if row["question_id"] == "Q7")
        test.assertEqual([row["code"] for row in q7["before"]], ["01", "1", "2"])
        test.assertEqual([row["code"] for row in q7["after"]], case["q7_codes"])
        if "q7_after_labels" in case:
            test.assertEqual([row["label"] for row in q7["after"]], case["q7_after_labels"])


def canonical_report(report):
    return {field: report[field] for field in COMPARE_FIELDS}


def large_case(folder):
    """Build a substantial bounded case while keeping binaries out of the repository."""
    questions = [
        {"question_id": f"Q{number}", "type": "single_choice", "wording": f"Prompt {number} / 问题"}
        for number in range(1, 2_001)
    ]
    codes = ("01", "1", "2", "3", "4", "5")
    options = [
        {"question_id": question["question_id"], "code": code, "label": f"选项 {code}"}
        for question in questions for code in codes
    ]
    old = folder / "large-before.json"
    new = folder / "large-after.json"
    before = {"schema_version": 1, "questions": questions, "options": options}
    old.write_text(json.dumps(before, ensure_ascii=False), encoding="utf-8")
    after = {**before, "options": [*options[:-1], {**options[-1], "label": "新含义"}]}
    new.write_text(json.dumps(after, ensure_ascii=False), encoding="utf-8")
    return {
        "name": "one unsafe change among 2,000 questions and 12,000 options",
        "old": str(old),
        "new": str(new),
        "exit": 2,
        "severity": "unsafe",
        "changes": [{
            "question_id": "Q2000", "kind": "code_label_changed", "severity": "unsafe",
            "code": "5", "before": "选项 5", "after": "新含义",
        }],
    }


class CLIGoldenTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory(prefix=".survey-delta-test-golden-", dir=ROOT)
        self.addCleanup(workspace.cleanup)
        self.folder = Path(workspace.name)

    def test_shared_golden_cases_through_public_compare_command(self):
        for index, case in enumerate(CASES):
            with self.subTest(case=case["name"]):
                verify_cli(self, case, self.folder / str(index))

    def test_large_schema_keeps_exact_codes_and_late_changes(self):
        report = verify_cli(self, large_case(self.folder), self.folder / "reports")
        self.assertEqual(len(report["code_table"]), 2_000)
        self.assertEqual(sum(len(row["after"]) for row in report["code_table"]), 12_000)
        self.assertEqual(report["code_table"][0]["after"][:2], [
            {"code": "01", "label": "选项 01"}, {"code": "1", "label": "选项 1"},
        ])


if __name__ == "__main__":
    unittest.main()
