# Contributing

Develop with synthetic survey definitions. Preserve the v0.1 XLSX fixtures and command-line exit codes. When a validation or classification rule changes, update both implementations and add a case to the shared golden manifest. Keep runtime files, browser assets and dependency notices available offline.

From the repository root in a Python virtual environment:

```sh
python -m pip install -r requirements/runtime.txt
python -m pip install --no-deps .
python -m unittest discover -s tests -v
node --test tests/browser-import.test.mjs tests/browser_report.test.cjs
```

Use Node.js 22.15+ for the JavaScript test runner. For end-to-end tests use Python 3.12 and the pinned browser test dependencies:

```sh
python -m pip install -r tests/browser_requirements.txt
python -m playwright install chromium
python tests/browser_e2e.py -v
```

On an Ubuntu image, install Chromium's system dependencies with `python -m playwright install --with-deps chromium`. To use an installed Microsoft Edge, set `SURVEY_DELTA_BROWSER_CHANNEL=msedge`. The tests launch an isolated offline browser context and check actual file selection, report contents, mapping and downloads.

Build and audit release artifacts using the [distribution instructions](docs/DISTRIBUTION.md). Include the versions, exact command, a small synthetic input, expected result and observed result when reporting an issue. Never attach answer exports.
