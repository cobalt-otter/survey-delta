# Changelog

## v1.0.0

- Added a bilingual offline browser interface for comparing two local schema files, reviewing candidate mappings, filtering changes and downloading reports.
- Added versioned JSON and typed UTF-8 CSV bundles, explicit CSV header preview and mapping, extended XLSX fields, validation and template generation.
- Added question moves, requiredness, defined scales, metadata and duplicate-label findings. Reports retain exact before/after choice codes and labels for human review.
- Added structured CSV alongside JSON and self-contained HTML. Kept the existing XLSX compare command and its exit codes. Existing duplicate labels can now produce a manual-review finding.
- Added real-browser parity tests, cross-platform CI, reproducible distribution tooling, dependency checks and measured benchmarks. See the README for limits and supported environments.

## v0.1.0

Initial Python CLI for comparing two XLSX definitions by explicit question ID and literal option code. Included synthetic Chinese/English fixtures, an empty template, and HTML and JSON reports.
