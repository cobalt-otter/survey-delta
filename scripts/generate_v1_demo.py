"""Regenerate the synthetic v1 demo and shared golden input files."""

import csv
import io
import json
from datetime import datetime, timezone
from os import environ
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

# Keep the XLSX byte streams independent of whether optional lxml is installed.
environ["OPENPYXL_LXML"] = "False"
from openpyxl import Workbook


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "golden"
DEMO = ROOT / "examples" / "v1"
QUESTIONS = ("question_id", "type", "wording")
QUESTION_FIELDS = QUESTIONS + ("required", "scale", "metadata")
OPTIONS = ("question_id", "code", "label")
FIXED_TIME = datetime(2000, 1, 1, tzinfo=timezone.utc)
MAPPING = {
    "questions": {"question_id": "题号", "type": "Kind", "wording": "题目"},
    "options": {"question_id": "ID", "code": "值", "label": "Label"},
}


def question(id_, type_, wording, **fields):
    return dict(zip(QUESTIONS, (id_, type_, wording)), **fields)


def option(id_, code, label):
    return dict(zip(OPTIONS, (id_, code, label)))


def schema(questions, options=()):
    return {"schema_version": 1, "questions": list(questions), "options": list(options)}


def literal_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def write_json(path, value):
    path.write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def stable_archive(path, members):
    with ZipFile(path, "w") as archive:
        for name, data in members:
            entry = ZipInfo(name, FIXED_TIME.timetuple()[:6])
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)


def text_value(value):
    if isinstance(value, (dict, bool)):
        return literal_json(value)
    return value


def write_xlsx(path, definition, *, typed=False):
    workbook = Workbook()
    workbook.properties.creator = "SurveyDelta"
    workbook.properties.created = FIXED_TIME
    workbook.properties.modified = FIXED_TIME
    workbook.active.title = "Questions"
    workbook.create_sheet("Options")
    for sheet_name, fields in (("Questions", QUESTION_FIELDS if typed else QUESTIONS), ("Options", OPTIONS)):
        sheet = workbook[sheet_name]
        sheet.append(list(fields))
        for record in definition[sheet_name.lower()]:
            sheet.append([
                literal_json(record[field]) if isinstance(record.get(field), dict) else record.get(field)
                for field in fields
            ])
    with io.BytesIO() as payload:
        workbook.save(payload)
        workbook.close()
        with ZipFile(payload) as archive:
            members = []
            for name in archive.namelist():
                data = archive.read(name)
                if name == "docProps/core.xml":
                    # openpyxl replaces the modified time on save.
                    data = re.sub(
                        rb"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)",
                        rb"\g<1>2000-01-01T00:00:00Z\2",
                        data,
                    )
                members.append((name, data))
    stable_archive(path, members)


def csv_bytes(fields, records, aliases):
    with io.StringIO(newline="") as output:
        writer = csv.writer(output)
        writer.writerow(aliases.get(field, field) for field in fields)
        for record in records:
            writer.writerow(text_value(record.get(field)) for field in fields)
        return output.getvalue().encode("utf-8-sig")


def write_csv_bundle(path, definition, *, typed=False, mapping=None, corrupt_options=False):
    question_fields = QUESTION_FIELDS if typed else QUESTIONS
    mapping = mapping or {}
    questions = csv_bytes(question_fields, definition["questions"], mapping.get("questions", {}))
    options = csv_bytes(OPTIONS, definition["options"], mapping.get("options", {}))
    if corrupt_options:
        options += b"\xff"
    stable_archive(path, (("questions.csv", questions), ("options.csv", options)))


def main():
    GOLDEN.mkdir(parents=True, exist_ok=True)
    DEMO.mkdir(parents=True, exist_ok=True)
    q7 = question("Q7", "single_choice", "Do you agree?\n你同意吗？")
    q2 = question("Q2", "text", "Any comments?")
    skipped = option("Q7", "01", "未作答")
    disagree = option("Q7", "1", "不同意")
    agree = option("Q7", "1", "同意")
    neutral = option("Q7", "2", "Neither / 中立")
    before = schema([q7, q2], [skipped, disagree, neutral])
    after = schema(
        [q7, question("Q2", "text", "Any comments?!"), question("Q3", "text", "Anything else?")],
        [neutral, agree, skipped],
    )
    write_xlsx(DEMO / "before.xlsx", before)
    write_csv_bundle(DEMO / "after.zip", after)

    write_csv_bundle(GOLDEN / "equivalent-bom.zip", before)
    write_csv_bundle(GOLDEN / "non-native-bom.zip", before, mapping=MAPPING)
    write_json(GOLDEN / "csv-mapping.json", MAPPING)
    write_csv_bundle(GOLDEN / "invalid-utf8.zip", before, corrupt_options=True)
    write_json(GOLDEN / "reordered.json", schema([q7, q2], [neutral, disagree, skipped]))
    write_json(GOLDEN / "q7-meaning.json", schema([q7, q2], [skipped, agree, neutral]))
    write_json(GOLDEN / "wording.json", schema(
        [q7, question("Q2", "text", "Any comments?!")], before["options"],
    ))

    recoded = schema(
        [q7, q2],
        [
            option("Q7", "001", "未作答"), disagree, neutral,
            option("Q7", "3", "同意"), option("Q7", "4", "同意"),
        ],
    )
    write_json(GOLDEN / "recoded.json", recoded)

    q1 = question(
        "Q1", "scale", "Rate this / 评分", required=False,
        scale={"min": 0, "max": 5, "step": 1}, metadata={"topic": "回馈"},
    )
    q1_revised = {
        **q1, "required": True, "scale": {"min": 0, "max": 10, "step": 1},
        "metadata": {"topic": "Feedback/回馈"},
    }
    write_json(GOLDEN / "typed-before.json", schema([q1, q2]))
    write_csv_bundle(GOLDEN / "typed-bom.zip", schema([
        {**q1, "wording": "Rate this / 评分\r\n请打分"}, q2,
    ]), typed=True)
    write_xlsx(GOLDEN / "typed-after.xlsx", schema([q2, q1_revised]), typed=True)

    write_json(GOLDEN / "duplicate-id.json", schema([q7, q7], before["options"]))
    write_json(GOLDEN / "missing-id.json", schema([{"type": "text", "wording": "Missing ID"}]))
    write_json(GOLDEN / "schema-v0.json", {**before, "schema_version": 0})
    write_xlsx(GOLDEN / "numeric-id.xlsx", schema([{**q7, "question_id": 7}, q2], before["options"]))
    write_xlsx(GOLDEN / "formula.xlsx", schema([{**q7, "wording": "=1+1"}, q2], before["options"]))
    write_xlsx(GOLDEN / "duplicate-code.xlsx", schema([q7, q2], [*before["options"], disagree]))
    write_xlsx(GOLDEN / "empty-code.xlsx", schema([q7, q2], [
        {**skipped, "code": None}, disagree, neutral,
    ]))


if __name__ == "__main__":
    main()
