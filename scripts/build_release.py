"""Build SurveyDelta release archives from a single checked Git snapshot."""

import argparse
import gzip
import hashlib
from importlib.metadata import PackageNotFoundError, version as installed_version
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from check_release import ROOT, ReleaseCheckError, read_checked_sources


WEB_DIR = "survey_delta/web/"
ZIP_DATE = (1980, 1, 1, 0, 0, 0)
TAR_TIME = 315532800
BROWSER_GUIDE = """# SurveyDelta offline browser app

Keep the extracted files together and double-click index.html. Choose the
synthetic demo or select two survey definition files. The browser processes
both files on your device.

保持解压后的文件在同一目录，双击 index.html。选择合成演示或两版问卷定义文件。
比较在本机浏览器内进行。
"""


def stable_zip(path, members):
    def sort_key(name):
        return (name.split("/", 1)[0].endswith(".dist-info"), name)

    with ZipFile(path, "w", compression=ZIP_STORED) as archive:
        for name in sorted(members, key=sort_key):
            info = ZipInfo(name, ZIP_DATE)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, members[name])


def browser_zip(path, sources, dist_version):
    prefix = f"survey-delta-web-{dist_version}/"
    members = {
        prefix + name[len(WEB_DIR):]: data
        for name, data in sources.items()
        if name.startswith(WEB_DIR)
    }
    if prefix + "index.html" not in members:
        raise ReleaseCheckError("The checked tree is missing the browser entry point.")
    for filename in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        members[prefix + filename] = sources[filename]
    members[prefix + "QUICKSTART.md"] = BROWSER_GUIDE.encode("utf-8")
    stable_zip(path, members)


def stable_sdist(source, destination):
    with tarfile.open(source, "r:gz") as original, destination.open("wb") as output:
        with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT) as archive:
                for part in sorted(original.getmembers(), key=lambda item: item.name):
                    item = tarfile.TarInfo(part.name)
                    item.mtime = TAR_TIME
                    if part.isdir():
                        item.type = tarfile.DIRTYPE
                        item.mode = 0o755
                        archive.addfile(item)
                    elif part.isfile():
                        item.mode = 0o644
                        item.size = part.size
                        with original.extractfile(part) as data:
                            archive.addfile(item, data)
                    else:
                        raise ReleaseCheckError("The source build produced a nonregular archive member.")


def check_build_environment(lock):
    if sys.version_info < (3, 11):
        raise ReleaseCheckError("Python 3.11 or later is required to build the wheel and source archive.")
    try:
        from packaging.requirements import Requirement

        for line in lock.decode("utf-8").splitlines():
            pin = line.partition(" --hash=")[0].strip()
            if not pin or pin.startswith("#"):
                continue
            requirement = Requirement(pin)
            if requirement.marker and not requirement.marker.evaluate():
                continue
            if not requirement.specifier.contains(installed_version(requirement.name)):
                raise ReleaseCheckError(f"Installed build dependency does not match {pin}.")
    except (ImportError, PackageNotFoundError) as exc:
        raise ReleaseCheckError(
            "Install the release tools using pip install --require-hashes -r requirements/build.txt."
        ) from exc


def build_python_archives(destination, sources, dist_version, scratch):
    check_build_environment(sources["requirements/build.txt"])
    source_dir = scratch / "source"
    raw = scratch / "raw"
    for name, content in sources.items():
        path = source_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.update(
        SOURCE_DATE_EPOCH=str(TAR_TIME),
        PYTHONHASHSEED="0",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        TMPDIR=str(scratch),
        TEMP=str(scratch),
        TMP=str(scratch),
    )
    subprocess.run(
        [sys.executable, "-m", "build", "--no-isolation", "--outdir", str(raw), str(source_dir)],
        cwd=source_dir, env=env, check=True, timeout=120,
    )

    stem = f"survey_delta-{dist_version}"
    sdist = raw / f"{stem}.tar.gz"
    wheel = raw / f"{stem}-py3-none-any.whl"
    if not sdist.is_file() or not wheel.is_file():
        raise ReleaseCheckError("The Python build output does not match the checked project version.")
    with ZipFile(wheel) as archive:
        members = {entry.filename: archive.read(entry) for entry in archive.infolist() if not entry.is_dir()}
    for name, data in sources.items():
        if (name.startswith(WEB_DIR) or name == "survey_delta/schema-v1.json") and members.get(name) != data:
            raise ReleaseCheckError(f"Built wheel is missing or changed bundled file {name!r}.")
    stable_zip(destination / wheel.name, members)
    stable_sdist(sdist, destination / sdist.name)


def project_version(sources):
    match = re.search(
        rb"""(?m)^__version__\s*=\s*["']([0-9]+\.[0-9]+\.[0-9]+)["']\s*$""",
        sources["survey_delta/__init__.py"],
    )
    if match is None:
        raise ReleaseCheckError("Expected a numeric release version in survey_delta/__init__.py.")
    return match.group(1).decode("ascii")


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(128 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_assets(sources, output, browser_only):
    version = project_version(sources)
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".survey-delta-release-", dir=output) as temporary:
        scratch = Path(temporary)
        artifacts = scratch / "artifacts"
        artifacts.mkdir()
        browser_zip(artifacts / f"survey-delta-web-{version}.zip", sources, version)
        if not browser_only:
            build_python_archives(artifacts, sources, version, scratch)

        paths = sorted(artifacts.iterdir())
        checksum = artifacts / "SHA256SUMS"
        checksum.write_bytes("".join(f"{file_sha256(path)}  {path.name}\n" for path in paths).encode("ascii"))
        for path in [*paths, checksum]:
            path.replace(output / path.name)
            print(path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--tree", default="HEAD", metavar="REF", help="use a committed tree (default HEAD)")
    source.add_argument("--index", action="store_true", help="use the staged index")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--browser-only", action="store_true", help="build the offline browser ZIP without Python build tools")
    args = parser.parse_args()
    try:
        sources = read_checked_sources(None if args.index else args.tree)
        build_assets(sources, args.out.resolve(), args.browser_only)
    except (KeyError, OSError, ReleaseCheckError, subprocess.SubprocessError) as exc:
        print(f"Release build stopped. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
