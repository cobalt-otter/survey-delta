"""Read and validate SurveyDelta XLSX definitions."""

from __future__ import annotations

from contextlib import closing
from os import PathLike
from pathlib import Path
from typing import BinaryIO, TypedDict
from xml.etree.ElementTree import fromstring
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.utils.cell import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException


_HEADERS = {
    "Questions": ("question_id", "type", "wording"),
    "Options": ("question_id", "code", "label"),
}
_XLSX_MAIN_PART = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"


class DefinitionError(ValueError):
    """An unreadable workbook or invalid question or option definition."""


class QuestionDefinition(TypedDict):
    type: str
    wording: str
    options: dict[str, str]


def load_definition(path: str | PathLike[str]) -> dict[str, QuestionDefinition]:
    """Return questions and their options in the order recorded in the workbook."""
    source = Path(path)
    if source.suffix.lower() != ".xlsx":
        raise DefinitionError(f"{source.name}: expected an .xlsx workbook")

    try:
        with source.open("rb") as stream:
            _check_sheet_catalog(stream, source.name)
            stream.seek(0)
            with closing(
                load_workbook(stream, read_only=True, data_only=False, keep_links=False)
            ) as workbook:
                return _read_definition(workbook, source.name)
    except DefinitionError:
        raise
    except (
        BadZipFile, IndexError, InvalidFileException, KeyError,
        OSError, SyntaxError, TypeError, ValueError,
    ) as exc:
        raise DefinitionError(f"{source.name}: cannot read XLSX workbook") from exc


def _check_sheet_catalog(stream: BinaryIO, filename: str) -> None:
    # openpyxl reads shared strings and worksheet dimensions when opening a file.
    # Check the workbook's sheet catalog first, without opening any worksheet.
    with ZipFile(stream) as archive:
        manifest = fromstring(archive.read("[Content_Types].xml"))
        workbook_part = next(
            (
                part.attrib["PartName"].lstrip("/")
                for part in manifest.findall("{*}Override")
                if part.get("ContentType") == _XLSX_MAIN_PART
            ),
            "xl/workbook.xml",
        )
        catalog = fromstring(archive.read(workbook_part))

    names = set()
    for item in catalog.findall("{*}sheets/{*}sheet"):
        sheet = item.attrib["name"]
        if sheet not in _HEADERS:
            raise _cell_error(filename, sheet, 1, 1, "unexpected worksheet")
        if sheet in names:
            raise _cell_error(filename, sheet, 1, 1, "duplicate worksheet")
        names.add(sheet)

    for sheet in _HEADERS:
        if sheet not in names:
            raise _cell_error(filename, sheet, 1, 1, "missing required worksheet")


def _read_definition(workbook, filename: str) -> dict[str, QuestionDefinition]:
    worksheets = {worksheet.title: worksheet for worksheet in workbook.worksheets}
    for sheet in _HEADERS:
        if sheet not in worksheets:
            raise _cell_error(filename, sheet, 1, 1, "missing required worksheet")

    questions: dict[str, QuestionDefinition] = {}
    for row_number, (question_id, question_type, wording) in _definition_rows(
        worksheets["Questions"], filename
    ):
        if question_id in questions:
            raise _cell_error(
                filename, "Questions", row_number, 1, f"duplicate question_id {question_id!r}"
            )
        questions[question_id] = {"type": question_type, "wording": wording, "options": {}}

    for row_number, (question_id, code, label) in _definition_rows(
        worksheets["Options"], filename
    ):
        if question_id not in questions:
            raise _cell_error(
                filename, "Options", row_number, 1, f"unknown question_id {question_id!r}"
            )
        options = questions[question_id]["options"]
        if code in options:
            raise _cell_error(
                filename, "Options", row_number, 2,
                f"duplicate option code {code!r} for question_id {question_id!r}",
            )
        options[code] = label

    return questions


def _definition_rows(worksheet, filename: str):
    sheet = worksheet.title
    headers = _HEADERS[sheet]
    # Some Excel exporters write incomplete dimension metadata.
    worksheet.reset_dimensions()
    rows = worksheet.iter_rows()
    header_row = next(rows, ())
    for column, expected in enumerate(headers, 1):
        cell = header_row[column - 1] if column <= len(header_row) else None
        if cell is None or cell.data_type != "s" or cell.value != expected:
            raise _cell_error(filename, sheet, 1, column, f"expected header {expected!r}")
    _check_extra_columns(filename, sheet, 1, header_row, len(headers))

    for row_number, row in enumerate(rows, 2):
        _check_extra_columns(filename, sheet, row_number, row, len(headers))
        if not any(cell.value is not None for cell in row):
            continue
        values = []
        for column, field in enumerate(headers, 1):
            cell = row[column - 1] if column <= len(row) else None
            value = cell.value if cell is not None else None
            if cell is not None and cell.data_type == "f":
                raise _cell_error(filename, sheet, row_number, column, f"{field} contains a formula")
            if not isinstance(value, str) or cell.data_type != "s" or not value.strip():
                raise _cell_error(
                    filename, sheet, row_number, column, f"{field} must be nonempty text"
                )
            values.append(value)
        yield row_number, values


def _check_extra_columns(filename, sheet, row_number, row, width):
    for column, cell in enumerate(row[width:], width + 1):
        if cell.value is not None:
            raise _cell_error(filename, sheet, row_number, column, "unexpected column")


def _cell_error(filename: str, sheet: str, row: int, column: int, message: str) -> DefinitionError:
    coordinate = f"{get_column_letter(column)}{row}"
    return DefinitionError(f"{filename}: {sheet}!{coordinate}: {message}")
