"""Tests for the three v1 definition formats, using synthetic inputs only."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree.ElementTree import SubElement, fromstring, tostring
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook, load_workbook

from survey_delta.definitions import DefinitionError, load_definition


PROJECT = Path(__file__).resolve().parents[1]
QUESTIONS = "question_id,type,wording,required,scale,metadata"
OPTIONS = "question_id,code,label"


class DefinitionFormatTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix=".survey-delta-format-test-", dir=PROJECT)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write_json(self, questions=(), options=()):
        path = self.folder / "schema.json"
        path.write_text(
            json.dumps({"schema_version": 1, "questions": questions, "options": options}),
            encoding="utf-8",
        )
        return path

    def csv_zip(self, questions, options):
        path = self.folder / "schema.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr("questions.csv", questions)
            archive.writestr("options.csv", options)
        return path

    def assert_bad(self, path, location, reason, mapping=None):
        with self.assertRaises(DefinitionError) as caught:
            load_definition(path, mapping=mapping)
        message = str(caught.exception)
        self.assertIn(path.name, message)
        self.assertIn(location, message)
        self.assertIn(reason, message)
        self.assertNotIn(str(path.parent), message)

    def test_json_preserves_typed_fields_and_exact_codes(self):
        path = self.write_json(
            [
                {
                    "question_id": "01",
                    "type": "rating",
                    "wording": "  同意？\nDo you agree? ",
                    "required": True,
                    "scale": {"min": -1, "max": 3.0, "step": 1},
                    "metadata": {"group": "第 1 组"},
                },
                {"question_id": "1", "type": "text", "wording": "Other"},
            ],
            [
                {"question_id": "01", "code": "01", "label": "不同意"},
                {"question_id": "01", "code": "1", "label": "不同意"},
            ],
        )
        actual = load_definition(path)
        self.assertEqual(list(actual), ["01", "1"])
        self.assertEqual(
            actual["01"],
            {
                "type": "rating",
                "wording": "  同意？\nDo you agree? ",
                "required": True,
                "scale": {"min": -1, "max": 3, "step": 1},
                "metadata": {"group": "第 1 组"},
                "options": {"01": "不同意", "1": "不同意"},
            },
        )
        self.assertIs(type(actual["01"]["scale"]["max"]), int)
        self.assertEqual(actual["1"], {"type": "text", "wording": "Other", "options": {}})

    def test_json_rejects_incomplete_or_untyped_question_fields(self):
        base = {"question_id": "Q7", "type": "text", "wording": "Any comments?"}
        cases = [
            ({"question_id": 1}, "question_id", "nonempty text"),
            ({"wording": ""}, "wording", "nonempty text"),
            ({"required": "false"}, "required", "boolean"),
            ({"metadata": {"topic": 12}}, "metadata", "string"),
            ({"scale": {"min": 1, "max": 1, "step": 1}}, "scale", "min < max"),
            ({"scale": {"min": 1, "max": 3, "step": 0}}, "scale", "step"),
            ({"scale": {"min": 0, "max": 9007199254740992, "step": 1}}, "scale", "safe integer"),
            ({"scale": {"min": 0, "max": 5, "step": True}}, "scale", "safe integer"),
            ({"scale": {"min": 0, "max": 5, "step": 1.5}}, "scale", "safe integer"),
            ({"response": "private fake"}, "response", "unexpected field"),
            ({"wording": "x" * 4097}, "wording", "4096"),
        ]
        for edit, field, reason in cases:
            with self.subTest(field=field, reason=reason):
                path = self.write_json([{**base, **edit}])
                self.assert_bad(path, "questions[0]." + field, reason)

    def test_json_rejects_duplicate_and_missing_ids_and_codes_at_their_fields(self):
        question = {"question_id": "Q7", "type": "rating", "wording": "Agree?"}
        option = {"question_id": "Q7", "code": "01", "label": "不同意"}
        cases = [
            ([question, question], [], "questions[1].question_id", "duplicate question_id"),
            ([{"type": "text", "wording": "Detail?"}], [], "questions[0].question_id", "nonempty text"),
            ([question], [option, option], "options[1].code", "duplicate option code"),
            ([question], [{**option, "code": 1}], "options[0].code", "nonempty text"),
        ]
        for questions, options, location, reason in cases:
            with self.subTest(location=location, reason=reason):
                self.assert_bad(self.write_json(questions, options), location, reason)

    def test_json_rejects_extra_tables_and_unsupported_versions(self):
        path = self.write_json()
        path.write_text('{"schema_version":1,"questions":[],"options":[],"responses":[]}', encoding="utf-8")
        self.assert_bad(path, "responses", "unexpected field")
        path.write_text('{"schema_version":true,"questions":[],"options":[]}', encoding="utf-8")
        self.assert_bad(path, "schema_version", "version 1")

    def test_json_rejects_duplicate_object_properties(self):
        path = self.write_json()
        path.write_text('{"schema_version":1,"questions":[],"options":[],"options":[]}', encoding="utf-8")
        self.assert_bad(path, "options", "duplicate")

    def test_csv_bundle_handles_bom_and_quoted_multiline_text(self):
        path = self.csv_zip(
            f'\ufeff{QUESTIONS}\r\nQ7,scale,"Agree?\r\n同意吗？",false,"{{""min"":1,""max"":5,""step"":1}}",'
            '"{""topic"":""评价""}"\r\n',
            f"\ufeff{OPTIONS}\r\nQ7,01,不同意\r\nQ7,1,同意\r\n",
        )
        self.assertEqual(
            load_definition(path)["Q7"],
            {
                "type": "scale",
                "wording": "Agree?\r\n同意吗？",
                "required": False,
                "scale": {"min": 1, "max": 5, "step": 1},
                "metadata": {"topic": "评价"},
                "options": {"01": "不同意", "1": "同意"},
            },
        )

    def test_csv_directory_preview_requires_explicit_header_mapping(self):
        from survey_delta.formats import preview_headers
        questions = self.folder / "questions.csv"
        questions.write_text("措辞,编号,类别,必答\n选择一个,Q7,rating,true\n", encoding="utf-8")
        options = self.folder / "options.csv"
        options.write_text("编号,值,标签\nQ7,01,不同意\n", encoding="utf-8")

        self.assertEqual(preview_headers(self.folder), {
            "questions": ["措辞", "编号", "类别", "必答"],
            "options": ["编号", "值", "标签"],
        })
        self.assert_bad(self.folder, "questions.csv!A1", "expected header")
        mapping = {
            "questions": {"question_id": "编号", "type": "类别", "wording": "措辞", "required": "必答"},
            "options": {"question_id": "编号", "code": "值", "label": "标签"},
        }
        self.assertEqual(
            load_definition(self.folder, mapping)["Q7"],
            {"type": "rating", "wording": "选择一个", "required": True, "options": {"01": "不同意"}},
        )
        mapping["questions"]["wording"] = "未列出的字段"
        self.assert_bad(self.folder, "questions.csv", "unknown source header", mapping)

    def test_csv_mapping_cannot_discard_a_response_column(self):
        path = self.csv_zip("id,kind,words,answer\nQ7,text,Question?,Yes\n", OPTIONS)
        mapping = {
            "questions": {"question_id": "id", "type": "kind", "wording": "words"},
            "options": {"question_id": "question_id", "code": "code", "label": "label"},
        }
        self.assert_bad(path, "questions.csv!D1", "unmapped column", mapping)

    def test_csv_errors_locate_duplicate_formula_ragged_and_unknown_reference(self):
        questions = f"{QUESTIONS}\r\nQ7,choice,请选择,true,,\r\n"
        cases = [
            ("Q7,01,No\nQ7,01,Yes", "options.csv!B3", "duplicate option code"),
            ("Q7,=1,Yes", "options.csv!B2", "formula"),
            ('Q7,01,"a\nb"\nQ7,02', "options.csv!C4", "missing column"),
            ("Q404,01,No", "options.csv!A2", "unknown question_id"),
            ("Q7,01,No,response", "options.csv!D2", "unexpected column"),
        ]
        for body, location, reason in cases:
            with self.subTest(location=location, reason=reason):
                self.assert_bad(self.csv_zip(questions, OPTIONS + "\n" + body), location, reason)

    def test_csv_rejects_invalid_utf8(self):
        path = self.csv_zip(f"{QUESTIONS}\nQ7,text,Ask,false,,\n", b"question_id,code,label\nQ7,1,\xff\n")
        self.assert_bad(path, "options.csv", "UTF-8")

    def test_csv_rejects_files_outside_the_exact_bundle(self):
        path = self.csv_zip(QUESTIONS, OPTIONS)
        with ZipFile(path, "a") as archive:
            archive.writestr("responses.csv", "sample\n")
        self.assert_bad(path, "responses.csv", "unexpected file")

    def test_spreadsheet_preserves_native_types_and_sparse_row_locations(self):
        workbook = Workbook()
        questions = workbook.active
        questions.title = "Questions"
        questions.append(QUESTIONS.split(","))
        questions.append(("Q7", "rating", "满意吗？", True, '{"min":1,"max":5,"step":1}', '{"suite":"demo"}'))
        for coordinate, value in (("A1000000", "Q8"), ("B1000000", "text"), ("C1000000", "Other?")):
            questions[coordinate] = value
        questions["XFD500000"].number_format = "@"
        options = workbook.create_sheet("Options")
        options.append(OPTIONS.split(","))
        options.append(("Q7", "01", "不同意"))
        options.append(("Q7", "1", "同意"))
        path = self.folder / "schema.xlsx"
        workbook.save(path)
        content = load_definition(path)
        self.assertEqual(list(content), ["Q7", "Q8"])
        self.assertIs(content["Q7"]["required"], True)
        self.assertEqual(content["Q7"]["scale"], {"min": 1, "max": 5, "step": 1})
        self.assertEqual(content["Q7"]["metadata"], {"suite": "demo"})
        self.assertEqual(list(content["Q7"]["options"]), ["01", "1"])
        questions["F1000000"] = "=1"
        workbook.save(path)
        self.assert_bad(path, "Questions!F1000000", "formula")

    def test_input_and_expansion_budgets_stop_large_inputs(self):
        path = self.folder / "large.json"
        with path.open("wb") as stream:
            stream.truncate(8 * 1024 * 1024 + 1)
        self.assert_bad(path, "", "8 MiB")
        path = self.folder / "expanded.zip"
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("questions.csv", QUESTIONS)
            with archive.open("options.csv", "w") as member:
                megabyte = b"\n" * (1024 * 1024)
                for _ in range(32):
                    member.write(megabyte)
        self.assert_bad(path, "", "32 MiB")

    def test_json_limits_question_count(self):
        questions = [
            {"question_id": str(index), "type": "text", "wording": "Synthetic prompt"}
            for index in range(10001)
        ]
        self.assert_bad(self.write_json(questions), "questions[10000]", "10000")

    def test_templates_round_trip_and_xlsx_configures_text_columns(self):
        from survey_delta.formats import template
        for format_, suffix in (("json", "json"), ("xlsx", "xlsx"), ("csv", "zip")):
            with self.subTest(format=format_):
                path = self.folder / f"template.{suffix}"
                template(path, format_)
                self.assertEqual(load_definition(path), {})
                if format_ == "xlsx":
                    workbook = load_workbook(path)
                    self.assertEqual(workbook["Options"].column_dimensions["B"].number_format, "@")
                    workbook.close()


    def test_xlsx_rejects_declarations_before_parsing_the_manifest_or_catalog(self):
        path = self.make_minimal_xlsx()
        for name, root in (("[Content_Types].xml", "Types"), ("xl/workbook.xml", "workbook")):
            with self.subTest(part=name):
                malformed = self.rewrite_xlsx(
                    path, {name: lambda data: f"<!DOCTYPE {root} [ invalid ]>".encode() + data}
                )
                self.assert_bad(malformed, "", "document type declarations")

    def test_xlsx_requires_a_macro_free_workbook_part(self):
        path = self.make_minimal_xlsx()
        masked = self.rewrite_xlsx(path, {
            "[Content_Types].xml": lambda data: data.replace(
                b"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
                b"application/vnd.ms-excel.sheet.macroEnabled.main+xml",
            )
        })
        self.assert_bad(masked, "", "macro")

    def test_preserves_literal_escape_like_shared_strings(self):
        path = self.make_minimal_xlsx()
        namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        shared_path = "xl/sharedStrings.xml"

        def add_shared_manifest(data):
            manifest = fromstring(data)
            prefix = manifest.tag.split("}", 1)[0] + "}"
            SubElement(manifest, prefix + "Override", {
                "PartName": "/" + shared_path,
                "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml",
            })
            return tostring(manifest)

        def write_shared_references(data):
            sheet = fromstring(data)
            for index, coordinate in enumerate(("A2", "C2")):
                cell = sheet.find(f".//{{*}}c[@r='{coordinate}']")
                cell.set("t", "s")
                cell.remove(cell[0])
                SubElement(cell, "{" + namespace + "}v").text = str(index)
            return tostring(sheet)

        shared = (
            f'<sst xmlns="{namespace}"><si><t>a-x005F_-b</t></si>'
            '<si><r><t xml:space="preserve">literal </t></r>'
            '<r><t>_x005F_x0041_ _xD83D__xDE00_</t></r></si></sst>'
        ).encode("utf-8")
        workbook = self.rewrite_xlsx(path, {
            "[Content_Types].xml": add_shared_manifest,
            "xl/worksheets/sheet1.xml": write_shared_references,
        }, extra={shared_path: shared})
        result = load_definition(workbook)
        self.assertEqual(list(result), ["a-x005F_-b"])
        self.assertEqual(result["a-x005F_-b"]["wording"], "literal _x0041_ 😀")

    def test_xlsx_counts_expanded_shared_text_and_metadata(self):
        workbook = Workbook()
        questions = workbook.active
        questions.title = "Questions"
        questions.append(QUESTIONS.split(","))
        repeated = "界" * 4096
        metadata = json.dumps({"topic": repeated}, ensure_ascii=False)
        questions.append(("Q7", "choice", "?", None, None, metadata))
        options = workbook.create_sheet("Options")
        options.append(OPTIONS.split(","))
        for number in range(1364):
            options.append(("Q7", f"{number:05d}", "Shared label"))
        path = self.folder / "shared-original.xlsx"
        workbook.save(path)

        namespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        manifest_namespace = "http://schemas.openxmlformats.org/package/2006/content-types"
        shared_name = "xl/sharedStrings.xml"

        def add_shared_part(data):
            manifest = fromstring(data)
            SubElement(manifest, "{" + manifest_namespace + "}Override", {
                "PartName": "/" + shared_name,
                "ContentType": "application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml",
            })
            return tostring(manifest)

        def replace_labels(data):
            sheet = fromstring(data)
            for cell in sheet.iterfind(".//{*}c"):
                coordinate = cell.attrib["r"]
                if coordinate.startswith("C") and coordinate != "C1":
                    cell.set("t", "s")
                    cell.remove(cell[0])
                    SubElement(cell, "{" + namespace + "}v").text = "0"
            return tostring(sheet)

        shared_xml = f'<sst xmlns="{namespace}"><si><t>{repeated}</t></si></sst>'
        expanded = self.rewrite_xlsx(path, {
            "[Content_Types].xml": add_shared_part,
            "xl/worksheets/sheet2.xml": replace_labels,
        }, extra={shared_name: shared_xml.encode("utf-8")})
        # Each repeated label is 12,288 UTF-8 bytes. The last option would
        # fit within 16 MiB if the question's metadata were omitted.
        self.assert_bad(expanded, "Options!C1365", "definition text exceeds 16 MiB")

    def test_rejects_zip64_and_archives_with_excessive_members(self):
        path = self.folder / "too-many.zip"
        with ZipFile(path, "w") as archive:
            for index in range(257):
                archive.writestr(f"entry{index}", "")
        self.assert_bad(path, "", "256")

        path = self.folder / "zip64.zip"
        with ZipFile(path, "w") as archive:
            with archive.open("questions.csv", "w", force_zip64=True) as member:
                member.write(QUESTIONS.encode())
            archive.writestr("options.csv", OPTIONS)
        self.assert_bad(path, "questions.csv", "ZIP64")

    def test_template_preserves_existing_destination(self):
        from survey_delta.formats import template
        path = self.folder / "existing.json"
        path.write_text("important", encoding="utf-8")
        with self.assertRaisesRegex(DefinitionError, "already exists"):
            template(path, "json")
        self.assertEqual(path.read_text(encoding="utf-8"), "important")

    def make_minimal_xlsx(self):
        workbook = Workbook()
        questions = workbook.active
        questions.title = "Questions"
        questions.append(("question_id", "type", "wording"))
        questions.append(("Q7", "text", "Example?"))
        workbook.create_sheet("Options").append(OPTIONS.split(","))
        path = self.folder / "original.xlsx"
        workbook.save(path)
        return path

    def rewrite_xlsx(self, path, transforms, extra=None):
        target = self.folder / "modified.xlsx"
        with ZipFile(path) as old, ZipFile(target, "w") as new:
            for name in old.namelist():
                data = old.read(name)
                if name in transforms:
                    data = transforms[name](data)
                new.writestr(name, data)
            for name, data in (extra or {}).items():
                new.writestr(name, data)
        return target


if __name__ == "__main__":
    unittest.main()
