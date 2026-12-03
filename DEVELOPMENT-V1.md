# SurveyDelta 1.0 release checklist

## Baseline and ownership

Version 0.1 is preserved in the history of `main` at `f791a722b3a1e4ec5831a1fea7f7eb72015e0104` (tree `7a0ccb7f4cce05c99a2bd70c89b4c9feb72bc0c2`). The local working tree and public main matched before development. The existing virtual environment, generated reports and ignored caches stay local. Work takes place on `release/v1.0` in a separate project-contained worktree.

## Delivery checks

- [x] Strict XLSX, typed CSV pair and versioned JSON imports preserve IDs, labels, row order and codes. Nonnative CSV uses explicit mapping with header preview. Reject response sheets, formulas, nontext IDs and ambiguous definitions.
- [x] Deterministic Python and browser engines report moves, wording, type, requiredness, scale, metadata and choice changes, alongside the full before/after code table. Retain the v0.1 compare command and existing exit codes.
- [x] Validate, template, preview, compare and offline UI commands work from an installed wheel. JSON, CSV and HTML reports are readable and self-contained.
- [x] Local browser UI supports both languages, file selection, mapping, demo, keyboard operation, errors, progress/cancel, filters, jump and downloads. Run a real browser on synthetic inputs.
- [x] Shared goldens establish Python/browser parity; large synthetic benchmarks capture cold start, time and memory. Check dependencies, release contents, secrets and third-party notices.
- [x] Build distributions from a checked snapshot, compare repeat-build checksums, and run the installed wheel outside the source checkout.

The remaining publication gates run against the commit itself. The [verification workflow](https://github.com/cobalt-otter/survey-delta/actions/workflows/test.yml) records actual macOS, Windows and Linux results. A successful release run on main creates an annotated tag and attaches the checked assets. The [v1.0.0 release](https://github.com/cobalt-otter/survey-delta/releases/tag/v1.0.0) and `git ls-remote origin main refs/tags/v1.0.0\*` provide public readback.

## Coordination

Separate file owners handle Python imports, browser imports, the two comparison engines, browser presentation, shared golden/e2e tests and release tooling. Integration owns the command-line surface, report writer, packaging metadata, CI and release verification.

All fixtures are synthetic survey definitions. The tool evaluates schema compatibility and leaves response data and corrective mappings to the user.
