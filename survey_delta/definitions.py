"""Validation shared by native XLSX, typed CSV, and JSON definitions."""

from __future__ import annotations

from dataclasses import dataclass
import json
from os import PathLike
from typing import Iterable, Mapping, TypedDict

from openpyxl.utils.cell import get_column_letter


QUESTION_FIELDS = ("question_id", "type", "wording")
OPTIONAL_FIELDS = ("required", "scale", "metadata")
OPTION_FIELDS = ("question_id", "code", "label")
MAX_QUESTIONS = 10_000
MAX_OPTIONS = 50_000
MAX_TEXT_LENGTH = 4_096
MAX_DEFINITION_TEXT_BYTES = 16 * 1024 * 1024
MAX_SAFE_INTEGER = 2**53 - 1
_SCALE_FIELDS = ("min", "max", "step")


class DefinitionError(ValueError):
    """An unreadable source or an invalid schema record."""


class _QuestionFields(TypedDict):
    type: str
    wording: str
    options: dict[str, str]


class QuestionDefinition(_QuestionFields, total=False):
    required: bool
    scale: dict[str, int]
    metadata: dict[str, str]


HeaderMapping = Mapping[str, Mapping[str, str]]


def load_definition(
    path: str | PathLike[str], mapping: HeaderMapping | None = None
) -> dict[str, QuestionDefinition]:
    """Return questions and choices in file order with exact, text-only IDs."""
    from .formats import load_definition as read_definition

    return read_definition(path, mapping)


def cell_error(filename: str, table: str, row: int, column: int, message: str) -> DefinitionError:
    return DefinitionError(f"{filename}: {table}!{get_column_letter(column)}{row}: {message}")


def json_field(path: str, field: str) -> str:
    return f"{path}.{field}" if field.isidentifier() else f"{path}[{field!r}]"


@dataclass
class DefinitionRow:
    filename: str
    table: str
    number: int
    values: dict[str, object]
    columns: Mapping[str, int] | None = None

    def location(self, field: str) -> str:
        if self.columns is None:
            return f"{self.filename}: {json_field(f'{self.table}[{self.number}]', field)}"
        coordinate = f"{get_column_letter(self.columns[field])}{self.number}"
        return f"{self.filename}: {self.table}!{coordinate}"

    def error(self, field: str, message: str) -> DefinitionError:
        return DefinitionError(f"{self.location(field)}: {message}")


def native_columns(
    filename: str, table: str, headers: Mapping[int, object], *, questions: bool
) -> dict[str, int]:
    """Check exact ordered headers and return the position of each field."""
    fields = QUESTION_FIELDS if questions else OPTION_FIELDS
    if questions and any(headers.get(i) == name for i, name in enumerate(OPTIONAL_FIELDS, 4)):
        fields += OPTIONAL_FIELDS
    for position, field in enumerate(fields, 1):
        if headers.get(position) != field:
            raise cell_error(filename, table, 1, position, f"expected header {field!r}")
    extra = min((position for position in headers if position > len(fields)), default=None)
    if extra is not None:
        raise cell_error(filename, table, 1, extra, "unexpected column")
    return {field: position for position, field in enumerate(fields, 1)}


def parse_json(text: str, location: str):
    """Reject duplicate keys and nonstandard numeric constants."""
    def read_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise DefinitionError(f"{location}: duplicate JSON property {key!r}")
            result[key] = value
        return result

    def bad_constant(value):
        raise DefinitionError(f"{location}: invalid JSON number {value}")

    try:
        return json.loads(text, object_pairs_hook=read_object, parse_constant=bad_constant)
    except DefinitionError:
        raise
    except json.JSONDecodeError as exc:
        raise DefinitionError(
            f"{location}: invalid JSON (line {exc.lineno}, column {exc.colno})"
        ) from exc
    except (RecursionError, ValueError) as exc:
        raise DefinitionError(f"{location}: JSON value is too large or deeply nested") from exc


def text_problem(value, *, nonempty: bool) -> str | None:
    if not isinstance(value, str) or (nonempty and not value.strip()):
        return "must be nonempty text" if nonempty else "must be a string"
    if len(value) > MAX_TEXT_LENGTH:
        return f"must contain at most {MAX_TEXT_LENGTH} characters"
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return "must contain valid Unicode text"
    return None


@dataclass
class _TextBudget:
    remaining: int = MAX_DEFINITION_TEXT_BYTES

    def consume(self, row: DefinitionRow, field: str, value: str) -> None:
        self.remaining -= len(value.encode("utf-8"))
        if self.remaining < 0:
            raise row.error(field, "definition text exceeds 16 MiB")


def _read_text(row: DefinitionRow, field: str, budget: _TextBudget) -> str:
    value = row.values.get(field)
    problem = text_problem(value, nonempty=True)
    if problem:
        raise row.error(field, f"{field} {problem}")
    budget.consume(row, field, value)
    return value


def _is_safe_integer(value) -> bool:
    if type(value) is int:
        return abs(value) <= MAX_SAFE_INTEGER
    return type(value) is float and value.is_integer() and abs(value) <= MAX_SAFE_INTEGER


def _optional_definition_fields(
    row: DefinitionRow, question: QuestionDefinition, budget: _TextBudget
) -> None:
    if "required" in row.values:
        value = row.values["required"]
        if row.columns is not None and value in ("true", "false"):
            value = value == "true"
        if not isinstance(value, bool):
            raise row.error("required", "required must be a boolean (true or false)")
        question["required"] = value

    for field in ("scale", "metadata"):
        if field not in row.values:
            continue
        value = row.values[field]
        if row.columns is not None and isinstance(value, str):
            value = parse_json(value, row.location(field))
        if field == "scale":
            question["scale"] = _read_scale(row, value)
        else:
            question["metadata"] = _read_metadata(row, value, budget)


def _read_scale(row: DefinitionRow, value) -> dict[str, int]:
    if not isinstance(value, dict) or value.keys() != set(_SCALE_FIELDS):
        raise row.error("scale", "scale must be an object containing min, max, and step")
    if not all(_is_safe_integer(value[name]) for name in _SCALE_FIELDS):
        raise row.error("scale", "scale min, max, and step must each be a safe integer")
    if value["min"] >= value["max"]:
        raise row.error("scale", "scale requires min < max")
    if value["step"] <= 0:
        raise row.error("scale", "scale step must be positive")
    return {name: int(value[name]) for name in _SCALE_FIELDS}


def _read_metadata(row: DefinitionRow, value, budget: _TextBudget) -> dict[str, str]:
    if not isinstance(value, dict):
        raise row.error("metadata", "metadata must be an object of string keys and values")
    for name, attribute in value.items():
        for part in (name, attribute):
            problem = text_problem(part, nonempty=False)
            if problem:
                raise row.error("metadata", f"each metadata key and value {problem}")
            budget.consume(row, "metadata", part)
    return value


def build_definition(
    questions: Iterable[DefinitionRow], options: Iterable[DefinitionRow]
) -> dict[str, QuestionDefinition]:
    result: dict[str, QuestionDefinition] = {}
    budget = _TextBudget()
    for row in questions:
        question_id = _read_text(row, "question_id", budget)
        if question_id in result:
            raise row.error("question_id", f"duplicate question_id {question_id!r}")
        if len(result) >= MAX_QUESTIONS:
            raise row.error("question_id", f"at most {MAX_QUESTIONS} questions are supported")
        question: QuestionDefinition = {
            "type": _read_text(row, "type", budget),
            "wording": _read_text(row, "wording", budget),
            "options": {},
        }
        _optional_definition_fields(row, question, budget)
        result[question_id] = question

    for count, row in enumerate(options, 1):
        if count > MAX_OPTIONS:
            raise row.error("question_id", f"at most {MAX_OPTIONS} options are supported")
        question_id = _read_text(row, "question_id", budget)
        if question_id not in result:
            raise row.error("question_id", f"unknown question_id {question_id!r}")
        code = _read_text(row, "code", budget)
        choices = result[question_id]["options"]
        if code in choices:
            raise row.error("code", f"duplicate option code {code!r} for question_id {question_id!r}")
        choices[code] = _read_text(row, "label", budget)
    return result
