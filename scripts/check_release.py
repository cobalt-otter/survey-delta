"""Inspect the exact Git index or committed tree before publication."""

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile


ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = {
    ".gitattributes", ".gitignore", "CHANGELOG.md", "CONTRIBUTING.md",
    "DEVELOPMENT-V1.md", "LICENSE", "MANIFEST.in", "README.md",
    "THIRD_PARTY_NOTICES.md", "package-lock.json", "package.json",
    "playwright.config.mjs", "pyproject.toml", "schema-v1.json",
}
PROJECT_DIRS = {".github", "docs", "examples", "requirements", "scripts", "survey_delta", "tests"}
TEXT_SUFFIXES = {
    ".cjs", ".css", ".csv", ".gitignore", ".html", ".in", ".js", ".json", ".md", ".mjs",
    ".py", ".svg", ".toml", ".txt", ".yaml", ".yml",
}
MAX_BLOB_BYTES = 4 * 1024 * 1024
MAX_TREE_BYTES = 64 * 1024 * 1024
MAX_ARCHIVE_BYTES = 16 * 1024 * 1024
ARCHIVE_SUFFIXES = {".xlsx", ".zip"}
# Only this byte-for-byte regression fixture contains deliberate malformed UTF-8.
INVALID_UTF8_MEMBER = "tests/golden/invalid-utf8.zip!options.csv"
INVALID_UTF8_SHA256 = "b1d334fd400fd94e9fafa51b4c383a924503b2f1c670fd29f98b388c8fbf4d7c"
INDICATORS = {
    "private key": re.compile(rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "GitHub token": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b"),
    "AWS access key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "credential in URL": re.compile(rb"https?://[^/\s:@'\"]+:[^/\s@'\"]+@[^/\s]+"),
    "absolute home path": re.compile(
        rb"(?:/(?:Users|home)/[A-Za-z0-9_.-]+/|[A-Za-z]:[\\/]+Users[\\/]+[A-Za-z0-9_.-]+[\\/]+)",
        re.IGNORECASE,
    ),
    "credential assignment": re.compile(
        rb"(?im)^\s*(?:(?:export|set)\s+)?(?:[A-Z0-9_]*_)?"
        rb"(?:API_KEY|PASSWORD|ACCESS_TOKEN|SECRET_KEY)\s*=\s*['\"]?[A-Za-z0-9_./+-]{12,}"
    ),
}
PIN = re.compile(r"([a-zA-Z0-9_-]+)==([a-zA-Z0-9.]+) --hash=sha256:[a-f0-9]{64}")
OSV_QUERY = "https://api.osv.dev/v1/querybatch"


class ReleaseCheckError(Exception):
    """Display a failed check without printing file contents."""


def git(*args, input_bytes=None):
    result = subprocess.run(
        ["git", *args], cwd=ROOT, input=input_bytes, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, check=False, timeout=30,
    )
    if result.returncode:
        raise ReleaseCheckError(f"Git {args[0]} failed. Confirm the project checkout and requested tree.")
    return result.stdout


def manifest(tree=None):
    """Return (path, object ID) entries from a single Git snapshot."""
    if tree:
        object_id = git("rev-parse", "--verify", "--end-of-options", f"{tree}^{{tree}}").decode().strip()
        records = git("ls-tree", "-r", "--full-tree", "-z", object_id)
    else:
        records = git("ls-files", "--stage", "-z")

    entries = []
    seen = set()
    for record in records.split(b"\0"):
        if not record:
            continue
        header, raw_name = record.split(b"\t", 1)
        try:
            name = raw_name.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ReleaseCheckError("A tracked path is invalid UTF-8.") from exc
        mode, kind_or_id, id_or_stage = header.decode("ascii").split()
        if mode not in ("100644", "100755") or (not tree and id_or_stage != "0"):
            raise ReleaseCheckError(f"{name!r} is a symlink, submodule or unresolved index entry.")
        if name.casefold() in seen:
            raise ReleaseCheckError(f"{name!r} has a case-insensitive path collision.")
        seen.add(name.casefold())
        validate_path(name)
        entries.append((name, id_or_stage if tree else kind_or_id))
    if not entries:
        raise ReleaseCheckError("The requested Git snapshot has no files.")
    return sorted(entries)


def validate_path(name):
    path = PurePosixPath(name)
    pieces = name.split("/")
    if any(
        piece in ("", ".", "..")
        or piece.endswith((" ", "."))
        or re.search(r'[<>:"|?*\\\x00-\x1f]', piece)
        or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])", piece.split(".", 1)[0], re.I)
        for piece in pieces
    ):
        raise ReleaseCheckError(f"{name!r} is not a portable release path.")
    if any(
        piece.lower().startswith((".env", ".git-", "id_rsa", "id_ed25519"))
        or piece.lower() in {"node_modules", "__pycache__", "dist", "reports", "build"}
        for piece in pieces
    ):
        raise ReleaseCheckError(f"{name!r} looks like local configuration or generated output.")
    if len(pieces) == 1:
        allowed = name in ROOT_FILES
    else:
        parent = pieces[0]
        suffix = path.suffix.lower()
        allowed = parent in PROJECT_DIRS and (
            suffix in TEXT_SUFFIXES or parent in {"examples", "tests"} and suffix in ARCHIVE_SUFFIXES
        )
    if not allowed:
        raise ReleaseCheckError(f"{name!r} is outside the documented release manifest.")


def scan_text(path, payload):
    try:
        payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        if path != INVALID_UTF8_MEMBER or hashlib.sha256(payload).hexdigest() != INVALID_UTF8_SHA256:
            raise ReleaseCheckError(f"{path!r} contains data outside UTF-8 text.") from exc
    for label, indicator in INDICATORS.items():
        match = indicator.search(payload)
        if match:
            line = payload.count(b"\n", 0, match.start()) + 1
            raise ReleaseCheckError(f"{path!r}, line {line}: possible {label}.")


def scan_archive(path, payload):
    try:
        with ZipFile(BytesIO(payload)) as archive:
            members = archive.infolist()
            if len(members) > 500 or sum(part.file_size for part in members) > MAX_ARCHIVE_BYTES:
                raise ReleaseCheckError(f"{path!r} exceeds the release fixture archive limits.")
            for part in members:
                if part.is_dir():
                    continue
                name = PurePosixPath(part.filename)
                if name.is_absolute() or ".." in name.parts or "\\" in part.filename:
                    raise ReleaseCheckError(f"{path!r} contains an unsafe archive path.")
                if name.name != ".rels" and name.suffix.lower() not in {".csv", ".json", ".xml", ".rels"}:
                    raise ReleaseCheckError(f"{path!r} has an unexpected fixture archive member.")
                scan_text(f"{path}!{part.filename}", archive.read(part))
    except (BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise ReleaseCheckError(f"{path!r} is not a readable fixture archive.") from exc


def read_checked_sources(tree=None):
    entries = manifest(tree)
    requested = "".join(f"{oid}\n" for _, oid in entries).encode("ascii")
    sizes = git("cat-file", "--batch-check=%(objectname) %(objectsize)", input_bytes=requested)
    if len(sizes.splitlines()) != len(entries):
        raise ReleaseCheckError("Git object metadata is incomplete.")
    total = 0
    for (path, oid), line in zip(entries, sizes.splitlines()):
        parts = line.decode("ascii").split()
        if len(parts) != 2 or parts[0] != oid or not parts[1].isdigit():
            raise ReleaseCheckError(f"Git metadata could not be read for {path!r}.")
        size = int(parts[1])
        if size > MAX_BLOB_BYTES:
            raise ReleaseCheckError(f"{path!r} exceeds the 4 MiB release file limit.")
        total += size
    if total > MAX_TREE_BYTES:
        raise ReleaseCheckError("The requested tree exceeds the 64 MiB release source limit.")

    result = {}
    for path, oid in entries:
        blob = git("cat-file", "blob", oid)
        if PurePosixPath(path).suffix.lower() in ARCHIVE_SUFFIXES:
            scan_archive(path, blob)
        else:
            scan_text(path, blob)
        result[path] = blob
    return result


def audit_runtime(payload):
    pins = []
    for line in payload.decode("utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        entry = PIN.fullmatch(stripped)
        if not entry:
            raise ReleaseCheckError("Expected exact PyPI wheel pins with SHA-256 hashes in requirements/runtime.txt.")
        pins.append(entry.groups())
    if not pins:
        raise ReleaseCheckError("requirements/runtime.txt contains no pinned packages.")
    body = {
        "queries": [
            {"package": {"ecosystem": "PyPI", "name": name}, "version": version}
            for name, version in pins
        ]
    }
    request = Request(
        OSV_QUERY,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            results = json.loads(response.read(2 * 1024 * 1024 + 1))["results"]
        if not isinstance(results, list) or len(results) != len(pins):
            raise ValueError("result count does not match request")
        advisories = [sorted({item["id"] for item in row.get("vulns", [])}) for row in results]
        if any(re.fullmatch(r"[-A-Za-z0-9_.]+", item) is None for row in advisories for item in row):
            raise ValueError("unexpected advisory identifier")
    except (AttributeError, OSError, KeyError, TypeError, ValueError) as exc:
        raise ReleaseCheckError(f"OSV audit did not complete. {exc}") from exc

    for (name, version), hits in zip(pins, advisories):
        print(f"OSV: PyPI {name}=={version} - {len(hits)} advisories" + (f" ({', '.join(hits)})" if hits else ""))
    return any(advisories)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tree", metavar="REF", help="inspect a Git tree rather than the staged index")
    parser.add_argument("--audit", action="store_true", help="check pinned runtime wheels against the OSV API")
    args = parser.parse_args()
    try:
        sources = read_checked_sources(args.tree)
        print(f"Checked {len(sources)} Git paths for release scope and credential indicators.")
        if args.audit:
            lock = sources.get("requirements/runtime.txt")
            if lock is None:
                raise ReleaseCheckError("The selected Git snapshot does not contain requirements/runtime.txt.")
            if audit_runtime(lock):
                return 1
    except (OSError, subprocess.TimeoutExpired, ReleaseCheckError) as exc:
        print(f"Release check stopped. {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
