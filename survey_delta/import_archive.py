"""I/O limits for survey definitions and their ZIP containers."""

from __future__ import annotations

from pathlib import Path
from struct import unpack_from
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from .definitions import DefinitionError


MAX_INPUT_BYTES = 8 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 32 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 256


def read_bytes(path: Path, remaining: int = MAX_INPUT_BYTES, *, bundle: str | None = None) -> bytes:
    try:
        with path.open("rb") as stream:
            data = stream.read(remaining + 1)
    except OSError as exc:
        raise DefinitionError(f"{path.name}: cannot read file") from exc
    if len(data) > remaining:
        raise DefinitionError(f"{bundle or path.name}: input exceeds 8 MiB")
    return data


def checked_members(archive: ZipFile, data: bytes, filename: str) -> dict[str, ZipInfo]:
    # A ZIP64 end record can coexist with ordinary central directory entries.
    end_record = data.rfind(b"PK\x05\x06", max(0, len(data) - 65_557))
    if end_record >= 20 and data[end_record - 20:end_record - 16] == b"PK\x06\x07":
        raise DefinitionError(f"{filename}: ZIP64 archives are unsupported")
    entries = archive.infolist()
    if len(entries) > MAX_ARCHIVE_MEMBERS:
        raise DefinitionError(f"{filename}: ZIP must contain at most {MAX_ARCHIVE_MEMBERS} members")
    result = {}
    uncompressed = 0
    for member in entries:
        if member.flag_bits & 1 or member.volume:
            raise DefinitionError(f"{filename}: {member.filename}: encrypted or multi-volume ZIP is unsupported")
        if member.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
            raise DefinitionError(f"{filename}: {member.filename}: only stored or deflated ZIP entries are supported")
        offset = member.header_offset
        if offset < 0 or offset + 30 > len(data) or data[offset:offset + 4] != b"PK\x03\x04":
            raise BadZipFile("Invalid local ZIP header")
        # Forced ZIP64 entries can set the local extra field alone on Python 3.9.
        name_size, extra_size = unpack_from("<HH", data, offset + 26)
        extra_start = offset + 30 + name_size
        extra_end = extra_start + extra_size
        if extra_end > len(data):
            raise BadZipFile("Invalid local ZIP extra field")
        local_version = int.from_bytes(data[offset + 4:offset + 6], "little")
        if (
            max(member.extract_version, local_version) >= 45
            or _has_zip64_extra(member.extra)
            or _has_zip64_extra(data[extra_start:extra_end])
        ):
            raise DefinitionError(f"{filename}: {member.filename}: ZIP64 entries are unsupported")
        if member.filename in result:
            raise DefinitionError(f"{filename}: duplicate archive member {member.filename!r}")
        uncompressed += member.file_size
        if uncompressed > MAX_UNCOMPRESSED_BYTES:
            raise DefinitionError(f"{filename}: archive expands beyond 32 MiB")
        result[member.filename] = member
    return result


def _has_zip64_extra(extra: bytes) -> bool:
    offset = 0
    while offset + 4 <= len(extra):
        kind, size = unpack_from("<HH", extra, offset)
        if kind == 1:
            return True
        offset += 4 + size
    return False


def decode_utf8(data: bytes, location: str) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DefinitionError(f"{location}: expected UTF-8 text (byte {exc.start + 1})") from exc
