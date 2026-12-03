"""Read typed CSV tables and explicitly map non-native headers."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import contextmanager
import csv
from io import BytesIO, TextIOWrapper
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

from .definitions import (
    OPTION_FIELDS,
    OPTIONAL_FIELDS,
    QUESTION_FIELDS,
    DefinitionError,
    DefinitionRow,
    HeaderMapping,
    build_definition,
    cell_error,
    json_field,
    native_columns,
    text_problem,
)
from .import_archive import MAX_INPUT_BYTES, checked_members, read_bytes


_TABLES = ("questions", "options")
_CSV_FILES = {table: f"{table}.csv" for table in _TABLES}


def validate_mapping(mapping, location: str) -> HeaderMapping:
    if not isinstance(mapping, Mapping) or mapping.keys() != set(_TABLES):
        raise DefinitionError(f"{location}: expected an object containing questions and options")
    for table, required in (("questions", QUESTION_FIELDS), ("options", OPTION_FIELDS)):
        column_map = mapping[table]
        table_location = f"{location}.{table}"
        if not isinstance(column_map, Mapping):
            raise DefinitionError(f"{table_location}: expected an object of field-to-header mappings")
        known_fields = required + OPTIONAL_FIELDS if table == "questions" else required
        for field in column_map:
            if field not in known_fields:
                raise DefinitionError(f"{table_location}: unexpected field {field!r}")
        for field in required:
            if field not in column_map:
                raise DefinitionError(f"{table_location}.{field}: missing mapping")
        headers = set()
        for field, header in column_map.items():
            problem = text_problem(header, nonempty=True)
            field_location = json_field(table_location, field)
            if problem:
                raise DefinitionError(f"{field_location}: source header {problem}")
            if header in headers:
                raise DefinitionError(f"{field_location}: duplicate source header {header!r}")
            headers.add(header)
    return mapping


def read_csv(source: Path, mapping: HeaderMapping | None):
    filename = source.name
    if mapping is not None:
        mapping = validate_mapping(mapping, f"{filename}: mapping")
    bundle = _read_bundle(source)
    with (
        _csv_table(bundle, filename, "questions") as (question_header, question_reader),
        _csv_table(bundle, filename, "options") as (option_header, option_reader),
    ):
        questions = _csv_rows(
            question_reader, filename, "questions",
            _csv_columns(filename, "questions", question_header, mapping),
        )
        options = _csv_rows(
            option_reader, filename, "options",
            _csv_columns(filename, "options", option_header, mapping),
        )
        return build_definition(questions, options)


def csv_headers(source: Path) -> dict[str, list[str]]:
    bundle = _read_bundle(source)
    result = {}
    for table in _TABLES:
        with _csv_table(bundle, source.name, table) as (headers, _):
            result[table] = headers
    return result


def _check_bundle_names(names, filename):
    expected = set(_CSV_FILES.values())
    seen = set()
    for name in names:
        if name not in expected:
            raise DefinitionError(f"{filename}: unexpected file {name!r}; use questions.csv and options.csv")
        seen.add(name)
    for name in _CSV_FILES.values():
        if name not in seen:
            raise DefinitionError(f"{filename}: missing required file {name!r}")


def _read_bundle(source: Path) -> dict[str, bytes]:
    try:
        if source.is_dir():
            _check_bundle_names((item.name for item in source.iterdir()), source.name)
            remaining = MAX_INPUT_BYTES
            result = {}
            for name in _CSV_FILES.values():
                member = source / name
                if member.is_symlink() or not member.is_file():
                    raise DefinitionError(f"{source.name}: {name} must be a regular file")
                data = read_bytes(member, remaining, bundle=source.name)
                remaining -= len(data)
                result[name] = data
            return result

        data = read_bytes(source)
        with ZipFile(BytesIO(data)) as archive:
            members = checked_members(archive, data, source.name)
            _check_bundle_names(members, source.name)
            return {name: archive.read(members[name]) for name in _CSV_FILES.values()}
    except DefinitionError:
        raise
    except (BadZipFile, CompressionError, OSError, RuntimeError, ValueError) as exc:
        raise DefinitionError(f"{source.name}: cannot read CSV bundle") from exc


@contextmanager
def _csv_table(bundle, filename, table):
    name = _CSV_FILES[table]
    with TextIOWrapper(BytesIO(bundle[name]), encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = _next_record(reader, filename, name, 1)
        if not header:
            raise cell_error(filename, name, 1, 1, "missing header")
        seen = set()
        for column, value in enumerate(header, 1):
            problem = text_problem(value, nonempty=True)
            if problem:
                raise cell_error(filename, name, 1, column, f"header {problem}")
            if value.startswith("="):
                raise cell_error(filename, name, 1, column, "header cannot start with a formula")
            if value in seen:
                raise cell_error(filename, name, 1, column, f"duplicate header {value!r}")
            seen.add(value)
        yield header, reader


def _next_record(reader, filename, name, row):
    try:
        return next(reader, None)
    except UnicodeDecodeError as exc:
        raise cell_error(filename, name, row, 1, "expected UTF-8 text") from exc
    except csv.Error as exc:
        raise cell_error(filename, name, row, 1, f"invalid CSV record ({exc})") from exc


def _csv_columns(filename, table, headers, mapping):
    name = _CSV_FILES[table]
    if mapping is None:
        return native_columns(
            filename, name, dict(enumerate(headers, 1)), questions=table == "questions"
        )

    source_columns = {value: column for column, value in enumerate(headers, 1)}
    result = {}
    for field, source in mapping[table].items():
        if source not in source_columns:
            raise DefinitionError(f"{filename}: {name}: unknown source header {source!r}")
        result[field] = source_columns[source]
    assigned = set(result.values())
    for column in source_columns.values():
        if column not in assigned:
            raise cell_error(filename, name, 1, column, "unmapped column; map every source column")
    return result


def _csv_rows(reader, filename, table, columns):
    name = _CSV_FILES[table]
    width = len(columns)
    while True:
        number = reader.line_num + 1
        values = _next_record(reader, filename, name, number)
        if values is None:
            break
        if not values:
            continue
        if len(values) < width:
            raise cell_error(filename, name, number, len(values) + 1, "missing column")
        if len(values) > width:
            raise cell_error(filename, name, number, width + 1, "unexpected column")
        if not any(values):
            continue
        row = DefinitionRow(filename, name, number, {}, columns)
        for field, column in columns.items():
            value = values[column - 1]
            if value.startswith("="):
                raise row.error(field, f"{field} cannot start with a formula")
            if value or field not in OPTIONAL_FIELDS:
                row.values[field] = value
        yield row
