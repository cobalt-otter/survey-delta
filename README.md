# SurveyDelta 1.0

Compare two versions of a survey definition before migrating a codebook. SurveyDelta shows the question, the old and new values, and the reason to keep a change, review it, or block a direct merge. Every comparison includes the full ordered code table. All processing runs on your computer.

问卷改版时，同一个编码可能已换了含义。SurveyDelta 按明确的题目 ID 和文本编码对齐定义，报告改动并保留两版编码表。工具处理题目与选项定义，不读取答卷，不自动改码、合并或分析答卷。

## Start in a browser · 浏览器快速开始

1. Download the [v1.0 browser ZIP](https://github.com/cobalt-otter/survey-delta/releases/download/v1.0.0/survey-delta-web-1.0.0.zip), extract the entire directory, and open `index.html`. From a source checkout, open [survey_delta/web/index.html](survey_delta/web/index.html). No Python or server is required. The app opens from disk and works offline.
2. Choose English or 简体中文. Run the built-in demo, or select a baseline and candidate definition. For CSV files, put `questions.csv` and `options.csv` together in a ZIP. Use the mapping preview for nonnative headers.
3. Compare, filter by severity or question, and inspect the before/after values and code table. Download the report you need.

下载并完整解压浏览器版，双击 `index.html`，选「简体中文」。先试合成示例，观察 Q7 的编码 `1` 从「不同意」变为「同意」如何触发禁止直接合并。也可分别选择两版定义，预览 CSV 表头映射，按风险级别和题目 ID 查找待核对的内容。可下载 JSON、CSV 或可离线打开的 HTML 报告。

## Command line · 命令行

Use Python 3.9 or later. In a source checkout:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
survey-delta validate examples/v1/before.xlsx
survey-delta compare examples/v1/before.xlsx examples/v1/after.zip --out reports/demo
```

On Windows PowerShell, create the environment with `py -3 -m venv .venv` and run `.\.venv\Scripts\python.exe -m pip install .`. Prefix the examples with `.\.venv\Scripts\python.exe -m survey_delta` in place of `survey-delta` to use it without activation. The demo comparison intentionally exits with **2**. Open `reports/demo/report.html` or read `report.json` and `report.csv` beside it.

Pass `--markdown /path/to/new-review.md` to `survey-delta compare` to also write a Markdown change table for pull requests or issue comments. It never overwrites an existing file or symlink, and does not change the command's stdout or exit code. / 给 `compare` 加 `--markdown 新文件.md` 可同时生成适合粘贴到 PR 的 Markdown 变更表，不覆盖已有文件，也不改变原有退出码和 stdout 输出。

在项目目录运行上面的命令即可校验输入和生成报告。Windows 可直接调用虚拟环境内的 Python。安装后比较可以断网运行；完全离线安装需要事先准备依赖包，见[分发说明](docs/DISTRIBUTION.md)。

```sh
survey-delta template empty.xlsx --format xlsx
survey-delta template empty.zip --format csv
survey-delta template empty.json --format json
survey-delta preview tests/golden/non-native-bom.zip
survey-delta validate tests/golden/non-native-bom.zip --map tests/golden/csv-mapping.json
survey-delta compare examples/v1/before.xlsx tests/golden/non-native-bom.zip \
  --new-map tests/golden/csv-mapping.json --lang en --out reports/mapped
survey-delta ui
survey-delta ui --output offline-viewer
```

`ui` opens the installed local page. `ui --no-open` prints its location. `ui --output` copies all browser assets to a **new** directory. The v0.1 module invocation `python -m survey_delta compare OLD NEW --out DIR` remains available.

## What the result means · 如何判读

| Exit | Severity | Legacy JSON decision | Review rule |
| --- | --- | --- | --- |
| 0 | `compatible` 可直接合并 | `direct_merge` | Stable definitions, moves, option reordering, optional additions and new codes. Compatibility assumes consumers join on IDs and codes. |
| 1 | `review` 需人工确认 | `manual_review` | Wording or punctuation changed, a requirement was relaxed, metadata changed, or labels are ambiguous. Confirm intent with the questionnaire owner. |
| 2 | `unsafe` 禁止直接合并 | `blocked` | Deleted definitions or codes, changed types or scales, tightened requirements, reused codes with a different label, or a label that moved to a different code. |
| 3 | Invalid input or output error | No new comparison | Read the file, table, row/column or JSON path in the error. A previously generated report still belongs to its earlier run. |

The overall result uses the highest severity. A text-only change never establishes semantic equivalence. The before/after code table preserves `01` and `1` as two strings. A possible recode is evidence for human review. The application does not apply one.

## Inputs, limits and verification

- **Formats.** Native XLSX, UTF-8 CSV pairs and versioned JSON. Both languages can appear in one definition. The CLI also accepts a directory containing the two CSV tables. Use the versioned [JSON Schema](survey_delta/schema-v1.json) and the [format and migration guide](docs/FORMATS.md) for exact data types, limits and v0.1 compatibility.
- **Bounded inputs.** Up to 8 MiB per input, 256 archive members, 32 MiB of expanded ZIP members, 16 MiB of decoded definition text, 10,000 questions, 50,000 choices, and 4,096 characters per text field. Only explicit IDs match. Legacy binary XLS, macros, password-protected files, answer exports, proprietary platform exports, and non-UTF-8 CSV are outside the supported formats.
- **Browser support.** The UI requires a current desktop Chromium browser with Web Workers, Blob URLs and raw-deflate `DecompressionStream`. Use Chrome or Edge 120+ as the supported baseline. File-selection permissions, local-file handling and downloads can be restricted by managed browsers. On macOS, native Safari 27.2 was tested with the demo and a selected XLSX/CSV ZIP pair; its downloads were not separately tested. Firefox, mobile browsers, screen readers and native spreadsheet editor round-trips remain unverified.
- **Tests.** Run `python -m unittest discover -s tests -v` for the CLI, format and parity fixtures. Browser test setup and clean-build steps are in [Contributing](CONTRIBUTING.md) and [Distribution](docs/DISTRIBUTION.md). The [benchmark](docs/PERFORMANCE.md) describes the measured environment and synthetic input sizes.

[Architecture](docs/ARCHITECTURE.md) · [Changes](CHANGELOG.md) · [中文合成样例](examples/example-zh.xlsx) · [English synthetic workbook](examples/example-en.xlsx) · [MITNC-1.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

本分支中本项目有权授权的原创材料使用 [MITNC-1.0](LICENSE)。已发布的旧版、第三方组件和单独标注许可的快照，均保留各自的原许可。
