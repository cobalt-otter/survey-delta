# Distribute SurveyDelta

## Release assets

| Asset | Purpose |
| --- | --- |
| `survey-delta-web-1.0.0.zip` | Offline browser app with the synthetic demo |
| `survey_delta-1.0.0-py3-none-any.whl` | Python CLI with the same web assets |
| `survey_delta-1.0.0.tar.gz` | Python source distribution |
| `SHA256SUMS` | SHA-256 checksums for those three archives |

### Browser

Extract the entire ZIP into a folder and double-click `index.html`. Keep the extracted files together. Choose the synthetic demo or select your two schema-definition files in the app. The browser reads both files on your device. The ZIP runs directly in the browser without Python or a server.

完整解压浏览器压缩包，保持文件在同一目录，双击 `index.html`。选择合成演示或两版问卷定义。应用在本机浏览器运行，无需 Python 或服务器。

### CLI

Activate a clean virtual environment with Python 3.9 or later. With the release wheel in `dist/` and the repository checked out at the same version, run:

```console
python -m pip install --require-hashes --only-binary=:all: -r requirements/runtime.txt
python -m pip install --no-deps dist/survey_delta-1.0.0-py3-none-any.whl
survey-delta --version
```

The standard `python -m pip install dist/survey_delta-1.0.0-py3-none-any.whl` command resolves the dependencies recorded in the wheel metadata. The hash-locked install also pins the transitive dependency.

To prepare an offline install, download the runtime wheels while online and copy the wheelhouse, release wheel, and lock to the offline machine.

```console
python -m pip download --require-hashes --only-binary=:all: -r requirements/runtime.txt -d wheelhouse
python -m pip install --no-index --find-links wheelhouse --require-hashes -r requirements/runtime.txt
python -m pip install --no-index --no-deps dist/survey_delta-1.0.0-py3-none-any.whl
```

## Build from Git

Use Git and CPython 3.11 or later for all distributions. The release build uses CPython 3.12. Check out the release commit or tag and activate a fresh virtual environment. Install the wheel-only build lock once, then build from the checked Git tree.

```console
python -m pip install --require-hashes --only-binary=:all: -r requirements/build.txt
python scripts/check_release.py --tree HEAD --audit
python scripts/build_release.py --out dist
```

The check reads Git blobs for the selected tree, inspects the release paths and fixture archives, and looks for common credential patterns and absolute home paths. Review the staged file list and fixture provenance before publishing. The check scans patterns and cannot determine whether a plausible definition or label came from a customer. The optional OSV check sends only the pinned package names and versions to the public advisory database. It fails if the query fails or an advisory matches a pin.

The build copies the exact checked Git blobs and verifies that the wheel contains the same browser assets. It fixes archive timestamps, file modes, and entry order before calculating checksums. Use `--tree v1.0.0` for a specified release tag or `--index` to build the checked staged snapshot. Verify outputs in an empty destination directory. For the browser ZIP alone, `python scripts/build_release.py --browser-only --out dist` uses Python 3.9 or later and the standard library.

To compare two builds on the same platform and toolchain, build into separate empty directories and compare their `SHA256SUMS`. Fixed archive metadata and Git blob inputs eliminate checkout line-ending differences and local filesystem timestamps. Compare the three checksums across the platforms being released when verifying byte-for-byte reproduction.

From the archive directory, verify downloaded checksums with `sha256sum -c SHA256SUMS` on Linux or `shasum -a 256 -c SHA256SUMS` on macOS. On Windows PowerShell:

```powershell
Get-Content .\SHA256SUMS | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -Algorithm SHA256 $file).Hash -ne $expected) {
        throw "Checksum mismatch for $file"
    }
}
```

See the repository's third-party notices for dependency license details.
