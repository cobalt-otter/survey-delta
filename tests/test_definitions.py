from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree.ElementTree import SubElement, fromstring, tostring
from zipfile import ZipFile

from openpyxl import Workbook

from survey_delta.definitions import DefinitionError, load_definition


PROJECT = Path(__file__).resolve().parents[1]


class LoadDefinitionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix=".survey-delta-test-", dir=PROJECT)
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "survey.xlsx"

    def create_definition(self):
        workbook = Workbook()
        questions = workbook.active
        questions.title = "Questions"
        questions.append(("question_id", "type", "wording"))
        questions.append(("Q7", "single_choice", "  Select an answer.  "))
        questions.append(("Q2", "text", "Comments?"))
        options = workbook.create_sheet("Options")
        options.append(("question_id", "code", "label"))
        options.append(("Q7", "01", "不同意"))
        options.append(("Q7", "1", "同意"))
        return workbook

    def write_modified_workbook(self, part, transform):
        path = self.path.with_name("damaged.xlsx")
        with ZipFile(self.path) as original, ZipFile(path, "w") as modified:
            self.assertIn(part, original.namelist())
            for name in original.namelist():
                data = original.read(name)
                if name == part:
                    changed = transform(data)
                    self.assertNotEqual(data, changed)
                    data = changed
                modified.writestr(name, data)
        return path

    def assert_invalid(self, workbook, location, reason):
        workbook.save(self.path)
        self.assert_invalid_file(self.path, location, reason)

    def assert_invalid_file(self, path, location, reason):
        with self.assertRaises(DefinitionError) as result:
            load_definition(path)
        message = str(result.exception)
        self.assertIn(path.name, message)
        self.assertIn(location, message)
        self.assertIn(reason, message)
        self.assertNotIn(str(path.parent), message)

    def test_preserves_ids_wording_and_option_order(self):
        self.create_definition().save(self.path)
        result = load_definition(self.path)
        self.assertEqual(list(result), ["Q7", "Q2"])
        self.assertEqual(
            result["Q7"],
            {
                "type": "single_choice",
                "wording": "  Select an answer.  ",
                "options": {"01": "不同意", "1": "同意"},
            },
        )
        self.assertEqual(list(result["Q7"]["options"]), ["01", "1"])
        self.assertEqual(result["Q2"]["options"], {})

    def test_blank_template_is_a_valid_empty_definition(self):
        workbook = self.create_definition()
        workbook["Questions"].delete_rows(2, 2)
        workbook["Options"].delete_rows(2, 2)
        workbook.save(self.path)
        self.assertEqual(load_definition(self.path), {})

    def test_allows_same_code_for_different_questions_and_sparse_rows(self):
        workbook = self.create_definition()
        workbook["Questions"]["B5"].number_format = "@"
        workbook["Questions"].append(("Q8", "single_choice", "另一个问题"))
        workbook["Options"].append(("Q8", "01", "Option A"))
        workbook.save(self.path)
        result = load_definition(self.path)
        self.assertEqual(result["Q8"]["options"], {"01": "Option A"})
        self.assertEqual(result["Q7"]["options"]["01"], "不同意")

    def test_reports_duplicate_question_id_at_second_occurrence(self):
        workbook = self.create_definition()
        workbook["Questions"].append(("Q7", "text", "Duplicate"))
        self.assert_invalid(workbook, "Questions!A4", "duplicate question_id")

    def test_reports_duplicate_option_code_at_second_occurrence(self):
        workbook = self.create_definition()
        workbook["Options"].append(("Q7", "01", "Duplicate"))
        self.assert_invalid(workbook, "Options!B4", "duplicate option code")

    def test_reports_orphan_option_at_question_reference(self):
        workbook = self.create_definition()
        workbook["Options"]["A3"] = "Q404"
        self.assert_invalid(workbook, "Options!A3", "unknown question_id")

    def test_reports_invalid_headers_at_first_affected_cell(self):
        cases = [
            ("Questions", "B1", "Type", "expected header"),
            ("Options", "B1", None, "expected header"),
            ("Options", "D1", "extra", "unexpected column"),
        ]
        for sheet, coordinate, value, reason in cases:
            with self.subTest(sheet=sheet, coordinate=coordinate):
                workbook = self.create_definition()
                workbook[sheet][coordinate] = value
                self.assert_invalid(workbook, f"{sheet}!{coordinate}", reason)

    def test_reports_data_in_extra_column_without_a_header(self):
        workbook = self.create_definition()
        workbook["Options"]["D3"] = "extra"
        self.assert_invalid(workbook, "Options!D3", "unexpected column")

    def test_reports_missing_required_sheet(self):
        workbook = self.create_definition()
        del workbook["Options"]
        self.assert_invalid(workbook, "Options!A1", "missing required worksheet")

    def test_rejects_extra_sheet_before_loading_its_content(self):
        workbook = self.create_definition()
        workbook.create_sheet("Responses")
        workbook.save(self.path)
        invalid_path = self.write_modified_workbook(
            "xl/worksheets/sheet3.xml", lambda data: b"invalid worksheet XML"
        )
        self.assert_invalid_file(invalid_path, "Responses!A1", "unexpected worksheet")

    def test_reports_blank_option_codes(self):
        for value in (None, "", " \t"):
            with self.subTest(value=value):
                workbook = self.create_definition()
                workbook["Options"]["B2"] = value
                self.assert_invalid(workbook, "Options!B2", "code must be nonempty text")

    def test_rejects_nontext_codes_even_with_text_number_format(self):
        for value in (1, 1.5, True, "#N/A"):
            with self.subTest(value=value):
                workbook = self.create_definition()
                cell = workbook["Options"]["B2"]
                cell.value = value
                cell.number_format = "@"
                self.assert_invalid(workbook, "Options!B2", "code must be nonempty text")

    def test_reports_formula_cells_as_nonliteral(self):
        for sheet, coordinate in (("Questions", "C2"), ("Options", "B2")):
            with self.subTest(sheet=sheet, coordinate=coordinate):
                workbook = self.create_definition()
                workbook[sheet][coordinate] = '="01"'
                self.assert_invalid(workbook, f"{sheet}!{coordinate}", "formula")

    def test_reports_missing_cells_in_nonempty_rows(self):
        cases = [
            ("Questions", "A2", "question_id"),
            ("Questions", "B2", "type"),
            ("Questions", "C2", "wording"),
            ("Options", "A2", "question_id"),
            ("Options", "C2", "label"),
        ]
        for sheet, coordinate, field in cases:
            with self.subTest(sheet=sheet, coordinate=coordinate):
                workbook = self.create_definition()
                workbook[sheet][coordinate] = None
                self.assert_invalid(
                    workbook, f"{sheet}!{coordinate}", f"{field} must be nonempty text"
                )

    def test_reports_malformed_shared_string_reference(self):
        self.create_definition().save(self.path)

        def write_dangling_reference(data):
            sheet = fromstring(data)
            code = sheet.find(".//{*}c[@r='B2']")
            code.set("t", "s")
            code.remove(code[0])
            namespace = sheet.tag.split("}", 1)[0] + "}"
            SubElement(code, namespace + "v").text = "9999"
            return tostring(sheet)

        path = self.write_modified_workbook("xl/worksheets/sheet2.xml", write_dangling_reference)
        self.assert_invalid_file(path, "", "cannot read XLSX workbook")

    def test_reports_malformed_worksheet_dimension(self):
        self.create_definition().save(self.path)

        def clear_dimension(data):
            sheet = fromstring(data)
            sheet.find("{*}dimension").attrib.clear()
            return tostring(sheet)

        path = self.write_modified_workbook("xl/worksheets/sheet2.xml", clear_dimension)
        self.assert_invalid_file(path, "", "cannot read XLSX workbook")

    def test_reports_truncated_worksheet(self):
        self.create_definition().save(self.path)
        path = self.write_modified_workbook(
            "xl/worksheets/sheet2.xml", lambda data: data[: data.index(b"</sheetData>")]
        )
        self.assert_invalid_file(path, "", "cannot read XLSX workbook")

    def test_invalid_xlsx_reports_filename_without_absolute_path(self):
        self.path.write_bytes(b"not an Excel file")
        self.assert_invalid_file(self.path, "", "cannot read XLSX workbook")
