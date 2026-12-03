const assert = require("node:assert/strict");
const { existsSync } = require("node:fs");
const { join } = require("node:path");
const test = require("node:test");

const source = join(__dirname, "../survey_delta/web/report.js");
if (existsSync(source)) require(source);

function exporter() {
  assert.equal(typeof globalThis.SurveyDeltaReport?.serialize, "function");
  return globalThis.SurveyDeltaReport;
}

const report = {
  schema_version: 1,
  decision: "blocked",
  severity: "unsafe",
  explanation: "The stored values changed meaning.",
  changes: [{
    question_id: "Q7",
    kind: "code_label_changed",
    decision: "blocked",
    severity: "unsafe",
    explanation: "Unsafe <script>window.injected = true</script>",
    code: "1",
    before: "不同意",
    after: "同意",
  }],
  code_table: [{
    question_id: "Q7",
    before: [
      { code: "01", label: "=SUM(1,2)" },
      { code: "1", label: "不同意" },
    ],
    after: [
      { code: "01", label: " \t@SUM(1,2)" },
      { code: "1", label: "同意" },
    ],
  }],
};

test("JSON export preserves the exact report fields and text option codes", () => {
  const output = exporter().serialize("json", report, "en");
  assert.equal(output.name, "report.json");
  assert.equal(output.type, "application/json;charset=utf-8");
  assert.deepEqual(JSON.parse(output.text), report);
});

test("CSV matches the CLI columns and uses JSON text values for codes and spreadsheet formulas", () => {
  const output = exporter().serialize("csv", report, "en");
  assert.equal(output.name, "report.csv");
  assert.equal(output.text.charCodeAt(0), 0xFEFF);
  assert.match(output.text, /^\uFEFFrecord,question_id_json,kind,severity,code_json,label_json,before_json,after_json\r\n/);
  assert.match(output.text, /^change,"""Q7""",code_label_changed,unsafe,"""1""",null,"""不同意""","""同意"""\r$/m);
  assert.match(output.text, /^code_table,"""Q7""",before,,"""01""","""=SUM\(1,2\)""",null,null\r$/m);
  assert.match(output.text, /^code_table,"""Q7""",after,,"""1""","""同意""",null,null\r$/m);
  assert.match(output.text, /^code_table,"""Q7""",after,,"""01""",""" \\t@SUM\(1,2\)""",null,null\r$/m);
});

test("HTML renders translated headings, escapes report text, and contains no executable script", () => {
  const output = exporter().serialize("html", report, "zh-CN");
  assert.equal(output.name, "report.html");
  assert.match(output.text, /<html lang="zh-CN">/);
  assert.match(output.text, /<h2>编码表<\/h2>/);
  assert.match(output.text, /&lt;script&gt;window.injected = true&lt;\/script&gt;/);
  assert.doesNotMatch(output.text, /<script\b/i);
  assert.match(output.text, /<code>01<\/code>/);
});

test("HTML identifies and escapes both source filenames with localized labels", () => {
  const namedReport = {
    ...report,
    sources: { old: "问卷 & 旧版.xlsx", new: "问卷新版.xlsx" },
  };
  const english = exporter().serialize("html", namedReport, "en").text;
  const chinese = exporter().serialize("html", namedReport, "zh-CN").text;
  assert.match(english, /Before · <bdi>问卷 &amp; 旧版\.xlsx<\/bdi>/u);
  assert.match(english, /After · <bdi>问卷新版\.xlsx<\/bdi>/u);
  assert.match(chinese, /旧版 · <bdi>问卷 &amp; 旧版\.xlsx<\/bdi>/u);
  assert.match(chinese, /新版 · <bdi>问卷新版\.xlsx<\/bdi>/u);
});
