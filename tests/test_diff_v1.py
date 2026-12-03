"""Regression cases shared by the Python and browser comparison engines."""

import json
from pathlib import Path
import shutil
import subprocess
import unittest

from survey_delta.comparison import compare


ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


def question(options=(), wording="How was your visit? / 您这次体验如何？", **fields):
    return {"type": "choice", "wording": wording, "options": dict(options), **fields}


def canonical(definition):
    """Represent a definition using ordered question and option rows."""
    return {
        "schema_version": 1,
        "questions": [
            {
                "question_id": question_id,
                **{key: value for key, value in row.items() if key != "options"},
            }
            for question_id, row in definition.items()
        ],
        "options": [
            {"question_id": question_id, "code": code, "label": label}
            for question_id, row in definition.items()
            for code, label in row["options"].items()
        ],
    }


def compare_browser(pairs):
    script = """
        const fs = require("node:fs");
        require(process.argv[1]);
        const pairs = JSON.parse(fs.readFileSync(0, "utf8"));
        process.stdout.write(JSON.stringify(pairs.map(
            ([oldSchema, newSchema]) => SurveyDeltaCompare.compare(oldSchema, newSchema)
        )));
    """
    result = subprocess.run(
        [NODE, "-e", script, str(ROOT / "survey_delta" / "web" / "comparison.js")],
        input=json.dumps([(canonical(old), canonical(new)) for old, new in pairs]),
        capture_output=True,
        encoding="utf-8",
        timeout=20,
        check=True,
    )
    return json.loads(result.stdout)


class ComparisonV1Tests(unittest.TestCase):
    def test_pure_moves_use_shared_question_ranks(self):
        a, b, c, d = (question(wording=name) for name in "ABCD")
        original = {"01": a, "1": b, "removed": c}
        candidate = {"added": d, "1": b, "01": a}
        report = compare(original, candidate)
        moves = [change for change in report["changes"] if change["kind"] == "question_moved"]
        self.assertEqual(
            [(change["question_id"], change["before"], change["after"], change["severity"])
             for change in moves],
            [("01", 1, 2, "compatible"), ("1", 2, 1, "compatible")],
        )

        report = compare({"01": a, "1": b}, {"added": d, "01": a, "1": b})
        self.assertEqual(report["severity"], "compatible")
        self.assertEqual([change["kind"] for change in report["changes"]], ["question_added"])

    def test_q7_reinterpretation_and_literal_codes_in_lossless_table(self):
        before = {"Q7": question([("1", "不同意"), ("01", "未回答"), ("2", "Neutral")])}
        after = {"Q7": question([("01", "未回答"), ("2", "Neutral"), ("1", "同意")])}
        report = compare(before, after)
        self.assertEqual(report["severity"], "unsafe")
        self.assertEqual(report["decision"], "blocked")
        self.assertTrue(report["explanation"])
        reinterpretation, reorder = report["changes"]
        self.assertEqual(reinterpretation["kind"], "code_label_changed")
        self.assertEqual(reinterpretation["code"], "1")
        self.assertEqual(reinterpretation["before"], "不同意")
        self.assertEqual(reinterpretation["after"], "同意")
        self.assertEqual(reinterpretation["severity"], "unsafe")
        self.assertTrue(reinterpretation["explanation"])
        self.assertEqual(reorder["severity"], "compatible")
        self.assertEqual(report["code_table"], [{
            "question_id": "Q7",
            "before": [{"code": "1", "label": "不同意"}, {"code": "01", "label": "未回答"},
                       {"code": "2", "label": "Neutral"}],
            "after": [{"code": "01", "label": "未回答"}, {"code": "2", "label": "Neutral"},
                      {"code": "1", "label": "同意"}],
        }])

    def test_annotations_compare_by_value_and_make_separate_findings(self):
        before = {"Q": question(scale={"min": 0, "max": 10, "step": 1}, metadata={"unit": "分"})}
        after = {"Q": question(wording="How was your visit. / 您这次体验如何？",
                               required=True, scale={"min": 0, "max": 10, "step": 2},
                               metadata={"unit": "points"})}
        report = compare(before, after)
        self.assertEqual(
            {change["kind"]: change["severity"] for change in report["changes"]},
            {"wording_changed": "review", "required_changed": "unsafe",
             "scale_changed": "unsafe", "metadata_changed": "review"},
        )
        self.assertEqual(report["severity"], "unsafe")
        reverse_required = next(
            change for change in compare(after, before)["changes"] if change["kind"] == "required_changed"
        )
        self.assertEqual(reverse_required["severity"], "review")
        self.assertEqual(compare({}, {"Q": question(required=True)})["severity"], "unsafe")

        a = {"Q": question(metadata={"note": "a", "unit": "b"})}
        b = {"Q": question(metadata={"unit": "b", "note": "a"}, required=False)}
        self.assertEqual(compare(a, b)["changes"], [])

    def test_duplicate_labels_are_reported_even_when_unchanged(self):
        before = {"Q": question([("a", "Same"), ("b", "Same")])}
        report = compare(before, before)
        self.assertEqual(report["severity"], "review")
        self.assertEqual(len(report["changes"]), 1)
        duplicate = report["changes"][0]
        self.assertEqual(duplicate["kind"], "duplicate_label")
        self.assertEqual(duplicate["label"], "Same")
        self.assertEqual(duplicate["before"], ["a", "b"])
        self.assertEqual(duplicate["after"], ["a", "b"])

        after = {"Q": question([("a", "Same"), ("c", "Same")])}
        changes = compare(before, after)["changes"]
        by_kind = {change["kind"]: change for change in changes}
        self.assertEqual(by_kind["label_recode_ambiguous"]["before"], ["a", "b"])
        self.assertEqual(by_kind["label_recode_ambiguous"]["after"], ["a", "c"])
        self.assertNotIn("label_recoded", by_kind)

    @unittest.skipUnless(NODE, "Node is required to execute the browser comparison script")
    def test_shared_browser_parity(self):
        baseline = {
            "Q7": question([("1", "不同意"), ("01", "同意"), ("2", "Neutral")]),
            "02": question([("__proto__", "__proto__"), ("constructor", "Same"), ("3", "Same")],
                           metadata={"__proto__": "literal"}),
            "2": question(scale={"min": 0, "max": 10, "step": 2}, required=True),
        }
        changed = {
            "02": question([("constructor", "Same"), ("__proto__", "__proto__"), ("4", "Same")],
                           metadata={"constructor": "literal"}),
            "Q7": question([("2", "Neutral"), ("01", "不同意"), ("1", "同意")]),
            "constructor": question([("01", "First"), ("1", "Second")]),
            "__proto__": question([("toString", "literal")], required=True),
        }
        mixed_options = {"Q": question([("10", "Ten"), ("2", "Two"), ("01", "Zero one")])}
        pairs = [
            ({}, {}),
            (baseline, baseline),
            (baseline, changed),
            (changed, baseline),
            (mixed_options, {}),
            ({"scale": question(scale={"min": 0, "max": 6, "step": 1})},
             {"scale": question(scale={"max": 8, "step": 2, "min": 0})}),
        ]
        self.assertEqual(compare_browser(pairs), [compare(old, new) for old, new in pairs])

    @unittest.skipUnless(NODE, "Node is required to execute the browser comparison script")
    def test_large_duplicate_label_group_keeps_all_literal_codes(self):
        options = [(str(index), "重复") for index in range(12_000)]
        before = {"Q": question(options)}
        after = {"Q": question(reversed(options))}
        report = compare(before, after)
        self.assertEqual(report["severity"], "review")
        self.assertEqual([change["kind"] for change in report["changes"]],
                         ["duplicate_label", "option_reordered"])
        self.assertEqual(len(report["code_table"][0]["before"]), 12_000)
        self.assertEqual(compare_browser([(before, after)]), [report])


if __name__ == "__main__":
    unittest.main()
