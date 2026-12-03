"""Public format dispatch, safe CSV header preview, and blank templates."""

from __future__ import annotations

from io import BytesIO
import json
from os import PathLike
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from openpyxl import Workbook
from openpyxl.utils.cell import get_column_letter

from .definitions import (
    OPTION_FIELDS,
    OPTIONAL_FIELDS,
    QUESTION_FIELDS,
    DefinitionError,
    DefinitionRow,
    HeaderMapping,
    QuestionDefinition,
    build_definition,
    parse_json,
)
from .import_archive import decode_utf8, read_bytes
from .import_csv import csv_headers, read_csv, validate_mapping
from .import_xlsx import read_xlsx


_FORMAT_SUFFIXES = {"json": ".json", "xlsx": ".xlsx", "csv": ".zip"}


def load_definition(
    path: str | PathLike[str], mapping: HeaderMapping | None = None
) -> dict[str, QuestionDefinition]:
    """Return a validated definition from native XLSX, JSON, or a CSV bundle."""
    source = Path(path)
    suffix = source.suffix.lower()
    if suffix == ".zip" or source.is_dir():
        return read_csv(source, mapping)
    if mapping is not None:
        raise DefinitionError(f"{source.name}: header mapping works with CSV bundles")
    if suffix == ".xlsx":
        return read_xlsx(read_bytes(source), source.name)
    if suffix == ".json":
        return _read_json(read_bytes(source), source.name)
    raise DefinitionError(f"{source.name}: expected XLSX, JSON, or a CSV bundle directory or ZIP")


def preview_headers(path: str | PathLike[str]) -> dict[str, list[str]]:
    """Return each CSV table's original header without returning definition records."""
    source = Path(path)
    if source.suffix.lower() != ".zip" and not source.is_dir():
        raise DefinitionError(f"{source.name}: header preview works with CSV bundles")
    return csv_headers(source)


def load_mapping(path: str | PathLike[str]) -> HeaderMapping:
    """Load a JSON map from canonical fields to exact CSV column names."""
    source = Path(path)
    value = parse_json(decode_utf8(read_bytes(source), source.name), source.name)
    return validate_mapping(value, f"{source.name}: mapping")


def _read_json(data, filename):
    value = parse_json(decode_utf8(data, filename), filename)
    if not isinstance(value, dict):
        raise DefinitionError(f"{filename}: expected a JSON object")
    for name in value:
        if name not in ("schema_version", "questions", "options"):
            raise DefinitionError(f"{filename}: unexpected field {name!r}")

    version = value.get("schema_version")
    if type(version) not in (int, float) or version != 1:
        raise DefinitionError(f"{filename}: schema_version must be version 1")
    return build_definition(
        _json_rows(value.get("questions"), filename, "questions", QUESTION_FIELDS + OPTIONAL_FIELDS),
        _json_rows(value.get("options"), filename, "options", OPTION_FIELDS),
    )


def _json_rows(values, filename, table, fields):
    if not isinstance(values, list):
        raise DefinitionError(f"{filename}: {table} must be a JSON array")
    for index, value in enumerate(values):
        if not isinstance(value, dict):
            raise DefinitionError(f"{filename}: {table}[{index}] must be a JSON object")
        row = DefinitionRow(filename, table, index, value)
        for name in value:
            if name not in fields:
                raise row.error(name, "unexpected field")
        yield row


def template(path: str | PathLike[str], format: str) -> None:
    """Write a new blank definition file with headers and text columns."""
    target = Path(path)
    suffix = _FORMAT_SUFFIXES.get(format)
    if suffix is None:
        raise DefinitionError(f"{target.name}: template format must be json, xlsx, or csv")
    if target.suffix.lower() != suffix:
        raise DefinitionError(f"{target.name}: template needs a {suffix} filename")

    data = _template_data(format)
    try:
        with target.open("xb") as stream:
            stream.write(data)
    except FileExistsError as exc:
        raise DefinitionError(f"{target.name}: template destination already exists") from exc
    except OSError as exc:
        raise DefinitionError(f"{target.name}: cannot write template") from exc


def _template_data(format):
    if format == "json":
        schema = {"schema_version": 1, "questions": [], "options": []}
        return (json.dumps(schema, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    question_headers = QUESTION_FIELDS + OPTIONAL_FIELDS
    with BytesIO() as stream:
        if format == "csv":
            with ZipFile(stream, "w") as archive:
                for name, fields in (("questions.csv", question_headers), ("options.csv", OPTION_FIELDS)):
                    archive.writestr(ZipInfo(name), ",".join(fields) + "\n")
        else:
            workbook = Workbook()
            questions = workbook.active
            questions.title = "Questions"
            options = workbook.create_sheet("Options")
            for sheet, fields in ((questions, question_headers), (options, OPTION_FIELDS)):
                sheet.append(fields)
                sheet.freeze_panes = "A2"
                for column, field in enumerate(fields, 1):
                    dimension = sheet.column_dimensions[get_column_letter(column)]
                    dimension.width = 34 if field in ("wording", "label", "scale", "metadata") else 16
                    if field != "required":
                        dimension.number_format = "@"
            workbook.save(stream)
        return stream.getvalue()
