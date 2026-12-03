import unittest

from survey_delta.comparison import compare


def question(type_="choice", wording="One?", options=()):
    return {"type": type_, "wording": wording, "options": dict(options)}


class ComparisonTests(unittest.TestCase):
    def test_explicit_ids_align_reordered_questions_and_report_moves(self):
        one, two = question(), question(wording="Two?")
        report = compare({"Q1": one, "Q2": two}, {"Q2": two, "Q1": one})
        self.assertEqual(report["decision"], "direct_merge")
        self.assertEqual(
            [(change["question_id"], change["kind"], change["before"], change["after"])
             for change in report["changes"]],
            [("Q1", "question_moved", 1, 2), ("Q2", "question_moved", 2, 1)],
        )

    def test_no_matching_by_ordinal_or_wording(self):
        q = question()
        report = compare({"A": q}, {"B": q})
        self.assertEqual(report["decision"], "blocked")
        self.assertEqual([(c["question_id"], c["kind"]) for c in report["changes"]],
                         [("A", "question_removed"), ("B", "question_added")])

    def test_type_and_wording_both_reported_at_their_own_severity(self):
        changes = compare({"Q": question()}, {"Q": question("text", "Two?")})
        self.assertEqual({c["kind"]: c["decision"] for c in changes["changes"]},
                         {"type_changed": "blocked", "wording_changed": "manual_review"})
        self.assertEqual(changes["decision"], "blocked")

    def test_two_unchanged_labels_exchanging_codes(self):
        a = question(options=[("01", "N"), ("1", "Y")])
        b = question(options=[("01", "Y"), ("1", "N")])
        changes = compare({"Q": a}, {"Q": b})["changes"]
        self.assertEqual([c["kind"] for c in changes].count("code_label_changed"), 2)
        recodes = [(c["before"], c["after"]) for c in changes if c["kind"] == "label_recoded"]
        self.assertEqual(recodes, [("01", "1"), ("1", "01")])

    def test_duplicate_display_labels_do_not_imply_pairings(self):
        a = question(options=[("a", "Same"), ("b", "Same")])
        b = question(options=[("c", "Same"), ("d", "Same")])
        result = compare({"Q": a}, {"Q": b})
        self.assertEqual(result["decision"], "blocked")
        self.assertIn("label_recode_ambiguous", [c["kind"] for c in result["changes"]])
        self.assertNotIn("label_recoded", [c["kind"] for c in result["changes"]])

    def test_option_churn_does_not_hide_a_relative_reorder(self):
        a = question(options=[("a", "A"), ("b", "B"), ("c", "C")])
        b = question(options=[("c", "C"), ("a", "A"), ("d", "D")])
        result = compare({"Q": a}, {"Q": b})
        kinds = {c["kind"] for c in result["changes"]}
        self.assertEqual(kinds, {"option_added", "option_removed", "option_reordered"})
        self.assertEqual(result["decision"], "blocked")

    def test_option_addition_alone_is_direct(self):
        a = question(options=[("1", "Same")])
        b = question(options=[("1", "Same"), ("01", "Other")])
        result = compare({"Q": a}, {"Q": b})
        self.assertEqual(result["decision"], "direct_merge")
        self.assertEqual([item["kind"] for item in result["changes"]], ["option_added"])
