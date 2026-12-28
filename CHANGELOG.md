# Changelog

## v1.1.0

- Round 2: Added `survey-delta compare --no-code-table` to omit long `<details>` code tables from the HTML view while keeping full code tables in JSON/CSV and all change rows.

- Added `survey-delta compare --markdown NEW_FILE` to write an escaped bilingual Markdown change table alongside the three standard reports. The exit code and stdout summary remain those of `compare`; an existing Markdown file or symlink is never overwritten (preflighted before publishing standard reports).
- Made label-recoding and duplicate-label finding order deterministic (baseline label order first, then new-only labels), matching the browser's insertion-order comparison instead of varying with `PYTHONHASHSEED`. Change kinds, severities and JSON fields are unchanged.
- Fixed an upstream Windows failure where rejected comparisons could leave `.survey-delta.lock` beside input files: target/overwrite checks now run before taking the directory lock, and Markdown target preflight runs before publishing the standard reports.

## v1.0.0

- Added a bilingual offline browser interface for comparing two local schema files, reviewing candidate mappings, filtering changes and downloading reports.
- Added versioned JSON and typed UTF-8 CSV bundles, explicit CSV header preview and mapping, extended XLSX fields, validation and template generation.
- Added question moves, requiredness, defined scales, metadata and duplicate-label findings. Reports retain exact before/after choice codes and labels for human review.
- Added structured CSV alongside JSON and self-contained HTML. Kept the existing XLSX compare command and its exit codes. Existing duplicate labels can now produce a manual-review finding.
- Added real-browser parity tests, cross-platform CI, reproducible distribution tooling, dependency checks and measured benchmarks. See the README for limits and supported environments.

## v0.1.0

Initial Python CLI for comparing two XLSX definitions by explicit question ID and literal option code. Included synthetic Chinese/English fixtures, an empty template, and HTML and JSON reports.
