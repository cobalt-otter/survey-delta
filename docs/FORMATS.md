# Definition formats and migration

A comparison joins exact question IDs. Options belong to a question and join by exact code. Case, punctuation, whitespace in nonblank strings and leading zeros carry through. No normalization or fuzzy alignment is performed. The order of records is meaningful for display. Insertions alone do not move questions that retain their relative order.

## Native XLSX

Use a standard non-macro `.xlsx` with exactly two worksheets. The browser and CLI both read UTF-8 XML and UTF-16 XML with a little-endian or big-endian byte order mark (BOM). Each XML part can use its own encoding. Row 1 contains these case-sensitive headers in this order:

| Worksheet | Required header sequence |
| --- | --- |
| `Questions` (v0.1) | `question_id,type,wording` |
| `Questions` (extended) | `question_id,type,wording,required,scale,metadata` |
| `Options` | `question_id,code,label` |

Each populated record needs its first three fields. A question with no choices has no rows in Options. Blank records may be skipped. IDs and codes must be stored as Excel **text**, even when a numeric display format would show leading zeros. A formula with a cached text result is rejected. The type is a stable literal such as `single_choice`, `multiple_choice` or `text`. Definitions can use other type names consistently.

Optional values in the extended header can be blank. `required` takes a Boolean or literal lowercase `true` / `false`. `scale` holds JSON such as `{"min":0,"max":10,"step":1}`. These numbers must be safe integers with minimum below maximum and positive step. `metadata` holds a JSON object of string keys and string values such as `{"section":"Feedback / 反馈"}`. Read errors identify a cell where one exists, e.g. `Options!B5`.

## Typed CSV bundle

A regular, single-volume ZIP using stored or deflated members contains exactly two root files, `questions.csv` and `options.csv`. The CLI can also read the same two-file directory. CSV uses UTF-8, with an optional BOM in either member, comma delimiters, double-quote escaping and quoted multiline fields. CSV cells are literal strings. Formula-like fields beginning with `=` are rejected. Use `true` or `false` for requiredness and JSON text for scale or metadata. Textual `01` and `1` remain distinct. Re-export other encodings as UTF-8 first.

For different headers, preview the two source header lists, then map canonical field names to exact source headers. Each selected column is consumed once. Provide mappings for both tables and resolve unmatched columns before comparing. There is no vendor-specific header inference. See the [mapped input](../tests/golden/non-native-bom.zip) and its [mapping JSON](../tests/golden/csv-mapping.json). The browser provides the same explicit selection workflow. The CLI prints raw headers as JSON with `preview` and accepts `--map`, `--old-map` or `--new-map`.

## Versioned JSON

```json
{
  "schema_version": 1,
  "questions": [
    {"question_id": "Q7", "type": "single_choice", "wording": "Would you return? / 会再来吗？",
     "required": true, "metadata": {"section": "Experience"}}
  ],
  "options": [
    {"question_id": "Q7", "code": "01", "label": "未作答"},
    {"question_id": "Q7", "code": "1", "label": "不同意"}
  ]
}
```

Arrays preserve record order. JSON requires actual Booleans and objects for optional fields. Omit a field when unspecified. Duplicate object keys, unknown fields, repeated question IDs, unknown question references, repeated option codes within a question, missing required fields and numeric IDs/codes are invalid. Two codes may have the same display label; the report flags the ambiguity. See the [machine-readable schema](../survey_delta/schema-v1.json). Semantic limits and cross-record uniqueness are enforced by the importers.

## Report schema and v0.1 migration

Legacy XLSX inputs, `compare OLD NEW --out DIR`, UTF-8 JSON, self-contained HTML, the `decision` values and exit codes remain supported. V1 adds `severity`, `explanation` and `code_table`. Each code table entry has `question_id` plus ordered `before` and `after` arrays of `{code,label}` records. Use these arrays for exact code history. In both the browser and CLI, `report.json` records the baseline and candidate filenames in `sources.old` and `sources.new`. The HTML report shows those filenames beside the before and after labels. Both exports use basenames only.

V1 adds visible question-move and duplicate-label findings. A duplicate label can now make an unchanged schema require review. Missing `required`, `scale` and `metadata` compare as false, unspecified and empty respectively. Optional questions and choices are compatible additions. A new required question and a tightened existing requirement are unsafe. An exact-label recode is unsafe, even if it looks like a formatting cleanup.

`report.csv` uses UTF-8 with BOM. Rows with `record=change` carry the event and severity; rows with `record=code_table` identify the old/new side under `kind`. Columns ending in `_json` contain JSON literals: decode them once with a JSON parser. This keeps strings distinct from numbers or null and keeps input text from becoming spreadsheet formulas. The JSON view retains every field and explanation.

Across all accepted rows, the UTF-8 bytes of every question ID, type, wording, metadata key/value and option reference/code/label are counted toward a 16 MiB logical-text budget. Repeated shared-string references count on every occurrence. ZIP64, encrypted archives and macro-enabled XLSX packages are unsupported.

Raw response databases and sheets do not belong in these inputs. A file mislabeled by a user cannot be classified by intent. Supply only definition tables and schema metadata.
