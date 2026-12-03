"""Run the offline double-click entry point in an actual Chromium browser."""

import base64
import csv
from importlib.metadata import version
import io
import json
import os
from pathlib import Path
import platform
import re
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile

from openpyxl import Workbook
from playwright.sync_api import expect, sync_playwright

from test_parity_v1 import (
    BEFORE, CASES, ROOT, canonical_report, large_case, project_path, verify_cli,
    verify_report,
)


ENTRY = (ROOT / "survey_delta" / "web" / "index.html").as_uri()
DEMO_CASE = next(case for case in CASES if case["new"] == "examples/v1/after.zip")
READ_AND_COMPARE = """
    async ({old, candidate}) => {
        async function read(input) {
            const bytes = Uint8Array.from(atob(input.base64), (char) => char.charCodeAt(0));
            return await SurveyDeltaImport.read(new File([bytes], input.name), input.mapping ?? undefined);
        }

        try {
            const before = await read(old);
            const after = await read(candidate);
            return {report: SurveyDeltaCompare.compare(before, after)};
        } catch (error) {
            return {error: error.message};
        }
    }
"""


def browser_input(case, side):
    path = project_path(case.get(side, BEFORE))
    mapping = case.get(side + "_map")
    return {
        "name": path.name,
        "base64": base64.b64encode(path.read_bytes()).decode("ascii"),
        "mapping": json.loads(project_path(mapping).read_text(encoding="utf-8")) if mapping else None,
    }


class BrowserAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory(prefix=".survey-delta-test-browser-", dir=ROOT)
        cls.addClassCleanup(directory.cleanup)
        cls.scratch = Path(directory.name)
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        channel = os.environ.get("SURVEY_DELTA_BROWSER_CHANNEL")
        cls.browser = playwright.chromium.launch(
            channel=channel, downloads_path=cls.scratch, headless=True,
        )
        cls.addClassCleanup(cls.browser.close)
        print(
            f"{platform.platform()} / Python {platform.python_version()} / "
            f"Playwright {version('playwright')} / {channel or 'Chromium'} {cls.browser.version}",
            flush=True,
        )

    def setUp(self):
        folder = self.scratch / self._testMethodName
        folder.mkdir()
        self.folder = folder
        context = self.browser.new_context(locale="en-US", offline=True, accept_downloads=True)
        self.addCleanup(context.close)
        self.page = context.new_page()
        self.page.set_default_timeout(12_000)
        external = []
        page_errors = []
        self.page.on(
            "request", lambda request: external.append(request.url)
            if request.url.startswith(("http://", "https://", "ws://", "wss://")) else None,
        )
        self.page.on("pageerror", lambda error: page_errors.append(str(error)))
        self.addCleanup(self.assertEqual, external, [], "Offline page attempted external requests")
        self.addCleanup(self.assertEqual, page_errors, [], "Uncaught page errors")
        self.page.goto(ENTRY)

    def browser_report(self, case):
        return self.page.evaluate(READ_AND_COMPARE, {
            "old": browser_input(case, "old"),
            "candidate": browser_input(case, "new"),
        })

    def verify_parity(self, case, index):
        cli_report = verify_cli(self, case, self.folder / str(index))
        browser_result = self.browser_report(case)
        if "location" in case:
            self.assertIn(Path(case["new"]).name, browser_result.get("error", ""))
            self.assertIn(case["location"], browser_result.get("error", ""))
            self.assertNotIn("report", browser_result)
            return
        self.assertNotIn("error", browser_result)
        report = browser_result["report"]
        verify_report(self, case, report)
        self.assertEqual(canonical_report(report), canonical_report(cli_report))

    def select_files(self, old, new):
        self.page.locator("#before-file").set_input_files(project_path(old))
        self.page.locator("#after-file").set_input_files(project_path(new))

    def compare(self):
        self.page.locator("#compare-button").click()

    def expect_status(self, severity):
        status = self.page.locator("#result-status")
        expect(status).to_be_visible()
        expect(status).to_have_attribute("data-status", severity)

    def download(self, extension):
        with self.page.expect_download() as event:
            self.page.locator(f"#download-{extension}").click()
        download = event.value
        self.assertEqual(download.suggested_filename, f"report.{extension}")
        path = self.folder / download.suggested_filename
        download.save_as(path)
        return path.read_bytes()

    def test_shared_golden_cases_match_public_cli_reports(self):
        for index, case in enumerate(CASES):
            with self.subTest(case=case["name"]):
                self.verify_parity(case, index)

    def test_utf16_worksheet_boms_match_cli_and_preserve_text_codes(self):
        before = self.folder / "旧版问卷.xlsx"
        workbook = Workbook()
        questions = workbook.active
        questions.title = "Questions"
        questions.append(["question_id", "type", "wording"])
        questions.append(["Q7", "single_choice", "你同意吗？"])
        options = workbook.create_sheet("Options")
        options.append(["question_id", "code", "label"])
        options.append(["Q7", "01", "未作答"])
        options.append(["Q7", "1", "不同意"])
        workbook.save(before)

        options["C3"] = "同意"
        changed = io.BytesIO()
        workbook.save(changed)
        workbook.close()

        cases = (
            ("utf-16-le", changed, "同意", "unsafe", 2),
            ("utf-16-be", before, "不同意", "compatible", 0),
        )
        xml_parts = {"xl/workbook.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"}
        for encoding, source, label, severity, exit_code in cases:
            with self.subTest(encoding=encoding):
                after = self.folder / f"新版问卷-{encoding}.xlsx"
                with ZipFile(source) as original, ZipFile(after, "w", ZIP_DEFLATED) as candidate:
                    for name in original.namelist():
                        data = original.read(name)
                        if name in xml_parts:
                            xml = ElementTree.tostring(ElementTree.fromstring(data), encoding="unicode")
                            data = ('\ufeff<?xml version="1.0" encoding="UTF-16"?>' + xml).encode(encoding)
                        candidate.writestr(name, data)

                case = {
                    "old": str(before), "new": str(after), "exit": exit_code,
                    "severity": severity, "changes": [],
                }
                if severity == "unsafe":
                    case["changes"] = [{
                        "question_id": "Q7", "kind": "code_label_changed", "severity": "unsafe",
                        "code": "1", "before": "不同意", "after": label,
                    }]
                cli_report = verify_cli(self, case, self.folder / encoding)
                self.select_files(before, after)
                self.compare()
                self.expect_status(severity)
                report = json.loads(self.download("json"))
                self.assertEqual(canonical_report(report), canonical_report(cli_report))
                self.assertEqual(report["code_table"][0]["after"], [
                    {"code": "01", "label": "未作答"}, {"code": "1", "label": label},
                ])

    def test_large_schema_matches_cli_including_last_affected_question(self):
        case = large_case(self.folder)
        cli = verify_cli(self, case, self.folder / "reports")
        self.select_files(case["old"], case["new"])
        self.compare()
        self.expect_status("unsafe")
        expect(self.page.locator("#changes")).to_contain_text("Q2000")
        report = json.loads(self.download("json"))
        verify_report(self, case, report)
        self.assertEqual(canonical_report(report), canonical_report(cli))

    def test_selecting_native_files_and_recovering_from_invalid_cell(self):
        expect(self.page.locator("#empty")).to_be_visible()
        expect(self.page.locator("#empty")).to_be_visible()
        expect(self.page.locator("#compare-button")).to_be_disabled()

        self.select_files(BEFORE, "tests/golden/duplicate-code.xlsx")
        self.compare()
        error = self.page.get_by_role("alert")
        expect(error).to_contain_text("duplicate-code.xlsx")
        expect(error).to_contain_text("Options!B5")
        expect(self.page.locator("#result-status")).to_be_hidden()

        self.page.locator("#after-file").set_input_files(project_path("tests/golden/q7-meaning.json"))
        self.compare()
        self.expect_status("unsafe")
        expect(error).to_be_hidden()
        expect(self.page.locator("#changes")).to_contain_text("Q7")
        expect(self.page.locator("#changes")).to_contain_text("不同意")

    def test_user_can_preview_and_map_bilingual_csv_headers(self):
        self.select_files(BEFORE, "tests/golden/non-native-bom.zip")
        self.page.locator("#after-mapping").click()
        panel = self.page.locator("#mapping-panel")
        expect(panel).to_be_visible()
        mapping = json.loads(project_path("tests/golden/csv-mapping.json").read_text(encoding="utf-8"))
        for table, fields in mapping.items():
            for field, source in fields.items():
                picker = panel.locator(f'select[name="{table}.{field}"]')
                picker.select_option(source)
        self.page.locator("#apply-mapping").click()
        self.compare()
        self.expect_status("compatible")
        expect(self.page.get_by_role("alert")).to_be_hidden()
        report = json.loads(self.download("json"))
        self.assertEqual(report["changes"], [])
        self.assertEqual([row["code"] for row in report["code_table"][0]["after"]], ["01", "1", "2"])

    def test_builtin_demo_filters_keyboard_jump_and_exports_match_cli(self):
        demo = self.page.get_by_role("button", name="Try the example", exact=True)
        demo.focus()
        demo.press("Enter")
        self.expect_status("unsafe")
        changes = self.page.locator("#changes")
        expect(changes).to_contain_text("Q7")
        expect(changes).to_contain_text("Q2")

        severity = self.page.locator("#severity-filter")
        severity.select_option("review")
        expect(changes).to_contain_text("Q2")
        expect(changes).not_to_contain_text("Q7")
        search = self.page.locator("#search-filter")
        search.fill("missing-question")
        expect(self.page.locator("#list-status")).to_contain_text("No changes match these filters.")
        expect(changes).not_to_contain_text("Q2")
        search.fill("")
        severity.select_option("all")

        self.page.locator("#jump-id").fill("Q7")
        self.page.locator("#jump-button").press("Enter")
        expect(changes.locator('[data-question-id="Q7"]:focus')).to_be_visible()

        cli = verify_cli(self, DEMO_CASE, self.folder / "cli")
        downloaded = json.loads(self.download("json"))
        self.assertEqual(canonical_report(downloaded), canonical_report(cli))

        rows = list(csv.DictReader(io.StringIO(self.download("csv").decode("utf-8-sig"))))
        with (self.folder / "cli" / "report.csv").open(encoding="utf-8-sig", newline="") as file:
            self.assertEqual(rows, list(csv.DictReader(file)))
        reversed_code = next(row for row in rows if row["kind"] == "code_label_changed")
        self.assertEqual(json.loads(reversed_code["question_id_json"]), "Q7")
        self.assertEqual(json.loads(reversed_code["code_json"]), "1")
        self.assertEqual(json.loads(reversed_code["before_json"]), "不同意")
        self.assertEqual(json.loads(reversed_code["after_json"]), "同意")
        html = self.download("html").decode("utf-8")
        self.assertIn("SurveyDelta", html)
        self.assertIn("不同意", html)
        self.assertNotRegex(html, re.compile(r'<(?:script|link)\b[^>]*https?://', re.IGNORECASE))

    def test_progress_can_be_cancelled_and_comparison_restarted(self):
        self.select_files(BEFORE, DEMO_CASE["new"])
        # Observe and cancel the real operation in one browser turn, before the
        # small fixture can finish importing on a fast runner.
        saw_progress = self.page.evaluate("""
            () => {
                document.querySelector("#compare-button").click();
                const visible = document.querySelector("#progress").getClientRects().length > 0;
                document.querySelector("#cancel-button").click();
                return visible;
            }
        """)
        self.assertTrue(saw_progress)
        expect(self.page.locator("#progress")).to_be_hidden()
        expect(self.page.locator("#status")).to_contain_text(re.compile("cancel", re.IGNORECASE))
        expect(self.page.locator("#result-status")).to_be_hidden()
        self.compare()
        self.expect_status("unsafe")

    def test_downloaded_reports_identify_the_compared_files(self):
        old = self.folder / "问卷 & 旧版.json"
        new = self.folder / "问卷 & 新版.json"
        for path, label in ((old, "不同意"), (new, "同意")):
            definition = {
                "schema_version": 1,
                "questions": [{"question_id": "Q7", "type": "single_choice", "wording": "你同意吗？"}],
                "options": [
                    {"question_id": "Q7", "code": "01", "label": "未作答"},
                    {"question_id": "Q7", "code": "1", "label": label},
                ],
            }
            path.write_text(json.dumps(definition, ensure_ascii=False), encoding="utf-8")

        self.select_files(old, new)
        self.compare()
        self.expect_status("unsafe")
        report = json.loads(self.download("json"))
        self.assertEqual(report["sources"], {"old": old.name, "new": new.name})
        cli = verify_cli(self, {
            "old": old, "new": new, "exit": 2, "severity": "unsafe",
            "changes": [{"question_id": "Q7", "kind": "code_label_changed", "code": "1"}],
        }, self.folder / "cli")
        self.assertEqual(report, cli)
        self.assertEqual([option["code"] for option in report["code_table"][0]["after"]], ["01", "1"])
        self.page.locator("#language-select").select_option("zh-CN")
        html = self.download("html").decode("utf-8")
        self.assertIn("问卷 &amp; 旧版.json", html)
        self.assertIn("问卷 &amp; 新版.json", html)

    def test_language_switch_updates_document_language(self):
        language = self.page.locator("#language-select")
        language.select_option("zh-CN")
        expect(self.page.locator("html")).to_have_attribute("lang", "zh-CN")
        language.select_option("en")
        expect(self.page.locator("html")).to_have_attribute("lang", "en")


if __name__ == "__main__":
    unittest.main()
