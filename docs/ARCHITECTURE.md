# Architecture

Two offline entry points implement the same definition and report contracts. The Python package is the installed command-line interface. The browser application consists of static assets that open directly from disk. It needs no service, account, analytics, CDN, or upload endpoint.

| Stage | Python | Browser |
| --- | --- | --- |
| Parse and validate | `definitions.py`, `formats.py` and `import_*.py` | `web/imports.js` |
| Match and classify | `comparison.py` | `web/comparison.js` |
| Present and export | `__main__.py`, `reports.py` | `web/index.html`, `app.js`, `report.js` |
| Shared behavior | `tests/golden/cases.json`, CLI acceptance fixtures | Same manifest in headless Chromium against the actual local page |

Importers accept only supported definition fields, preserve literal keys, enforce bounded sizes and provide an error location. Comparison uses dictionaries or maps indexed by IDs and codes. Relative-order comparison visits only shared IDs and codes. Grouping options by literal label exposes recodes and duplicate labels without matching by semantic similarity.

The report contains stable machine identifiers and an ordered before/after code table. Severity is the highest finding in the comparison. The CLI stages three report files in their destination directory before replacing previous views. A failed input validation leaves previous reports untouched.

See [format details](FORMATS.md), [measured performance](PERFORMANCE.md) and [distribution](DISTRIBUTION.md).
