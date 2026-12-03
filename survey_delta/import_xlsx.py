"""Read native XLSX definitions through openpyxl without expanding sparse cells."""

from contextlib import closing
from io import BytesIO
import re
from xml.etree.ElementTree import fromstring
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

from openpyxl.cell.text import Text
from openpyxl.reader.excel import ExcelReader
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet._reader import WorkSheetParser
from openpyxl.xml.constants import SHARED_STRINGS, SHEET_MAIN_NS
from openpyxl.xml.functions import iterparse

from .definitions import DefinitionError, DefinitionRow, build_definition, cell_error, native_columns
from .import_archive import checked_members


_WORKBOOK_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
_SHEETS = ("Questions", "Options")
_MAX_EXCEL_ROW = 1_048_576
_MAX_EXCEL_COLUMN = 16_384
_SHARED_ITEM = "{" + SHEET_MAIN_NS + "}si"
_ESCAPED_CHARACTER = re.compile(r"_x([0-9a-fA-F]{4})_")


class _DefinitionWorkbookReader(ExcelReader):
    def read_strings(self):
        # openpyxl's default reader deletes even literal occurrences of x005F_.
        part = self.package.find(SHARED_STRINGS)
        if part is not None:
            with self.archive.open(part.PartName.lstrip("/")) as source:
                for _, item in iterparse(source):
                    if item.tag == _SHARED_ITEM:
                        text = Text.from_tree(item).content
                        self.shared_strings.append(_decode_shared_text(text))
                        item.clear()


def _decode_shared_text(text):
    decoded = _ESCAPED_CHARACTER.sub(lambda match: chr(int(match[1], 16)), text)
    if decoded == text:
        return text
    # XLSX escape sequences represent UTF-16 code units and can form pairs.
    return decoded.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "surrogatepass")


def read_xlsx(data: bytes, filename: str):
    try:
        with BytesIO(data) as stream:
            with ZipFile(stream) as archive:
                members = checked_members(archive, data, filename)
                if any(name.rsplit("/", 1)[-1].casefold() == "vbaproject.bin" for name in members):
                    raise DefinitionError(f"{filename}: macro-enabled workbooks are unsupported")
                catalog_parts = _check_sheet_catalog(archive, filename)
                _check_xml_declarations(archive, members, filename, catalog_parts)
            stream.seek(0)
            reader = _DefinitionWorkbookReader(stream, read_only=True, data_only=False, keep_links=False)
            with closing(reader.archive):
                reader.read()
                worksheets = {ws.title: ws for ws in reader.wb.worksheets}
                for name in _SHEETS:
                    if name not in worksheets:
                        raise cell_error(filename, name, 1, 1, "missing required worksheet")
                with (
                    closing(_definition_rows(worksheets["Questions"], filename)) as questions,
                    closing(_definition_rows(worksheets["Options"], filename)) as options,
                ):
                    return build_definition(questions, options)
    except DefinitionError:
        raise
    except (
        BadZipFile, CompressionError, IndexError, InvalidFileException, KeyError, OSError,
        OverflowError, RuntimeError, SyntaxError, TypeError, ValueError,
    ) as exc:
        raise DefinitionError(f"{filename}: cannot read XLSX workbook") from exc


def _check_sheet_catalog(archive, filename):
    # Check sheet names without loading worksheet cells or shared text.
    manifest_part = "[Content_Types].xml"
    manifest = _parse_part(archive, manifest_part, filename)
    parts = []
    for part in manifest:
        content_type = part.get("ContentType", "")
        if "macroenabled" in content_type.lower() or "vbaproject" in content_type.lower():
            raise DefinitionError(f"{filename}: macro-enabled workbooks are unsupported")
        if part.tag.rsplit("}", 1)[-1] == "Override" and content_type == _WORKBOOK_TYPE:
            parts.append(part.attrib["PartName"].lstrip("/"))
    if len(parts) != 1:
        raise DefinitionError(f"{filename}: expected one standard XLSX workbook part")
    workbook_part = parts[0]
    catalog = _parse_part(archive, workbook_part, filename)
    names = set()
    for item in catalog.findall("{*}sheets/{*}sheet"):
        sheet = item.attrib["name"]
        if sheet not in _SHEETS:
            raise cell_error(filename, sheet, 1, 1, "unexpected worksheet")
        if sheet in names:
            raise cell_error(filename, sheet, 1, 1, "duplicate worksheet")
        names.add(sheet)
    for sheet in _SHEETS:
        if sheet not in names:
            raise cell_error(filename, sheet, 1, 1, "missing required worksheet")
    return {manifest_part, workbook_part}


def _parse_part(archive, name, filename):
    data = archive.read(name)
    with BytesIO(data) as stream:
        _reject_doctype(stream, filename)
    return fromstring(data)


def _check_xml_declarations(archive, members, filename, already_checked):
    # OOXML parts do not use document type declarations or their entities.
    for name, member in members.items():
        if name in already_checked or not name.lower().endswith((".xml", ".rels")):
            continue
        with archive.open(member) as stream:
            _reject_doctype(stream, filename)


def _reject_doctype(stream, filename):
    tail = b""
    while chunk := stream.read(65_536):
        # Account for UTF-16 XML without buffering the member.
        window = tail + chunk.replace(b"\x00", b"")
        if b"<!DOCTYPE" in window:
            raise DefinitionError(f"{filename}: XML document type declarations are unsupported")
        tail = window[-8:]


def _definition_rows(worksheet, filename):
    sheet = worksheet.title
    with closing(_sparse_rows(worksheet, filename)) as rows:
        row_number, header_row = next(rows, (1, {}))
        if row_number != 1:
            raise cell_error(filename, sheet, 1, 1, "expected header 'question_id'")
        # A formula or numeric cell is never a literal header, even if it displays text.
        headers = {
            column: cell["value"] if cell["data_type"] == "s" else None
            for column, cell in header_row.items()
        }
        columns = native_columns(filename, sheet, headers, questions=sheet == "Questions")

        for row_number, cells in rows:
            if not cells:
                continue
            extra = min((column for column in cells if column > len(columns)), default=None)
            if extra is not None:
                raise cell_error(filename, sheet, row_number, extra, "unexpected column")
            row = DefinitionRow(filename, sheet, row_number, {}, columns)
            for field, column in columns.items():
                if column in cells:
                    _read_cell(row, field, cells[column])
            yield row


def _read_cell(row, field, cell):
    kind = cell["data_type"]
    value = cell["value"]
    if kind == "f":
        raise row.error(field, f"{field} contains a formula")
    if kind == "s" or (kind == "b" and field == "required"):
        if value != "" or field not in ("required", "scale", "metadata"):
            row.values[field] = value
        return
    message = "must be a boolean (true or false)" if field == "required" else "must be nonempty text"
    raise row.error(field, f"{field} {message}")


def _sparse_rows(worksheet, filename):
    # iter_rows expands every gap and every cell up to the furthest column.
    # openpyxl 3.1's sparse parser yields only the cells present in the XML.
    workbook = worksheet.parent
    previous = 0
    with worksheet._get_source() as source:
        parser = WorkSheetParser(
            source,
            worksheet._shared_strings,
            data_only=False,
            epoch=workbook.epoch,
            date_formats=workbook._date_formats,
            timedelta_formats=workbook._timedelta_formats,
        )
        for row_number, cells in parser.parse():
            sheet = worksheet.title
            if not previous < row_number <= _MAX_EXCEL_ROW:
                raise DefinitionError(f"{filename}: {sheet}: invalid or repeated row {row_number}")
            previous = row_number
            populated = {}
            seen = set()
            for cell in cells:
                column = cell["column"]
                if cell["row"] != row_number or not 1 <= column <= _MAX_EXCEL_COLUMN:
                    raise DefinitionError(f"{filename}: {sheet}: invalid cell reference in row {row_number}")
                if column in seen:
                    raise cell_error(filename, sheet, row_number, column, "duplicate cell reference")
                seen.add(column)
                if cell["value"] is not None:
                    populated[column] = cell
            yield row_number, populated
