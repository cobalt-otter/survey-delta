(function installSurveyDeltaReport(scope) {
  "use strict";

  const outputTypes = {
    json: "application/json;charset=utf-8",
    csv: "text/csv;charset=utf-8",
    html: "text/html;charset=utf-8",
  };

  const words = {
    en: {
      title: "SurveyDelta comparison",
      changes: "Changes",
      noChanges: "The two schema definitions are identical.",
      codeTable: "Code table",
      codesNote: "Codes are exact text. Confirm any recoding with the survey owner before using a migration mapping.",
      before: "Before",
      after: "After",
      question: "Question ID",
      change: "Change",
      reason: "Explanation",
      code: "Code",
      label: "Label",
      scope: "Schema definitions only",
      review: "Needs human review",
      unsafe: "Unsafe for direct merge",
      compatible: "Compatible",
      noChoices: "No options",
    },
    "zh-CN": {
      title: "SurveyDelta 问卷对比报告",
      changes: "变更",
      noChanges: "两版问卷定义相同。",
      codeTable: "编码表",
      codesNote: "编码按原始文本保留。使用迁移映射前，请与问卷负责人核对换码。",
      before: "旧版",
      after: "新版",
      question: "题目 ID",
      change: "变更",
      reason: "说明",
      code: "编码",
      label: "标签",
      scope: "仅包含问卷定义",
      review: "需人工确认",
      unsafe: "禁止直接合并",
      compatible: "兼容",
      noChoices: "无选项",
    },
  };

  function csvCell(text) {
    return /[",\r\n]/u.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
  }

  function csv(report) {
    // JSON literals keep text codes exact and make formula-like cells start with a literal quote.
    const json = value => JSON.stringify(value ?? null);
    const rows = [];
    const add = row => rows.push(row.map(csvCell).join(",") + "\r\n");
    add(["record", "question_id_json", "kind", "severity", "code_json", "label_json", "before_json", "after_json"]);

    for (const change of report.changes) {
      add(["change", json(change.question_id), change.kind, change.severity, json(change.code),
        json(change.label), json(change.before), json(change.after)]);
    }

    for (const question of report.code_table) {
      for (const side of ["before", "after"]) {
        for (const option of question[side]) {
          add(["code_table", json(question.question_id), side, "", json(option.code), json(option.label), "null", "null"]);
        }
      }
    }

    return "\uFEFF" + rows.join("");
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[character]);
  }

  function viewValue(value) {
    if (value === null || value === undefined) return "—";
    if (typeof value === "string") return value;
    return JSON.stringify(value, null, 2);
  }

  function html(report, locale) {
    const strings = words[locale] ?? words.en;
    const language = locale === "zh-CN" ? "zh-CN" : "en";
    const changes = report.changes.map(change => [
      "<tr><th scope=\"row\"><code>", escapeHtml(change.question_id), "</code></th>",
      "<td><strong>", escapeHtml(change.kind.replace(/_/g, " ")), "</strong><br>",
      escapeHtml(strings[change.severity] ?? change.severity), "</td>",
      "<td>", escapeHtml(change.explanation),
      change.code === undefined ? "" : "<br><code>" + escapeHtml(change.code) + "</code>",
      change.label === undefined ? "" : "<br>" + escapeHtml(change.label), "</td>",
      "<td><pre>", escapeHtml(viewValue(change.before)), "</pre></td>",
      "<td><pre>", escapeHtml(viewValue(change.after)), "</pre></td></tr>",
    ].join("")).join("");

    function options(rows) {
      if (!rows.length) return "<p>" + strings.noChoices + "</p>";
      const choices = rows.map(row => "<tr><td><code>" + escapeHtml(row.code) + "</code></td><td>" +
        escapeHtml(row.label) + "</td></tr>").join("");
      return "<table><thead><tr><th scope=\"col\">" + strings.code + "</th><th scope=\"col\">" +
        strings.label + "</th></tr></thead><tbody>" + choices + "</tbody></table>";
    }

    const codeTables = report.code_table.map(question => {
      if (!question.before.length && !question.after.length) return "";
      return "<section><h3><code>" + escapeHtml(question.question_id) + "</code></h3>" +
        '<div class="sides"><div><h4>' + strings.before + "</h4>" + options(question.before) +
        "</div><div><h4>" + strings.after + "</h4>" + options(question.after) + "</div></div></section>";
    }).join("");

    const sources = report.sources
      ? '<p class="sources">' + strings.before + " · <bdi>" + escapeHtml(report.sources.old) +
        "</bdi><br>" + strings.after + " · <bdi>" + escapeHtml(report.sources.new) + "</bdi></p>"
      : "";

    return [
      '<!doctype html><html lang="', language, '"><head><meta charset="utf-8">',
      '<meta name="viewport" content="width=device-width, initial-scale=1">',
      '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'">',
      "<title>", strings.title, "</title><style>",
      "body{background:#f6f6ef;color:#172921;margin:0 auto;padding:2rem 1.25rem;max-width:75rem;font:1rem/1.5 system-ui,sans-serif}",
      "h1,h2{font-family:Georgia,serif;line-height:1.15}h1{font-size:2.4rem}h2{margin-top:2.1rem}",
      "h3,h4{margin:.5rem 0}.decision{background:#e5ede2;padding:1rem;border-radius:.5rem;border-inline-start:.4rem solid #45735b}",
      ".sources bdi{white-space:pre-wrap;overflow-wrap:anywhere}",
      ".table-wrapper{overflow:auto}table{width:100%;border-collapse:collapse;background:white;margin-bottom:1rem}",
      "th,td{text-align:start;padding:.6rem;border:1px solid #d0dcd2;vertical-align:top;overflow-wrap:anywhere}td{white-space:pre-wrap}",
      "th{background:#e9efe6}pre{margin:0;font:inherit;white-space:pre-wrap;overflow-wrap:anywhere}",
      "code{font-size:.95em;white-space:pre-wrap}.sides{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,18rem),1fr));gap:1rem}",
      "@media print{body{background:white;padding:0}.table-wrapper{overflow:visible}tr{break-inside:avoid}}",
      "</style></head><body><header><p>", strings.scope, "</p><h1>", strings.title,
      '</h1>', sources, '</header><main><p class="decision"><strong>', escapeHtml(strings[report.severity] ?? report.severity),
      "</strong><br>", escapeHtml(report.explanation), "</p><h2>", strings.changes, "</h2>",
      changes ? '<div class="table-wrapper" tabindex="0"><table><thead><tr><th scope="col">' + strings.question +
        '</th><th scope="col">' + strings.change + '</th><th scope="col">' + strings.reason +
        '</th><th scope="col">' + strings.before + '</th><th scope="col">' + strings.after +
        "</th></tr></thead><tbody>" + changes + "</tbody></table></div>" : "<p>" + strings.noChanges + "</p>",
      "<h2>", strings.codeTable, "</h2><p>", strings.codesNote, "</p>",
      codeTables || "<p>" + strings.noChoices + "</p>", "</main></body></html>\n",
    ].join("");
  }

  function serialize(format, report, locale) {
    if (!Object.hasOwn(outputTypes, format)) throw new TypeError("Unknown export format");
    let text;
    if (format === "json") text = JSON.stringify(report, null, 2) + "\n";
    if (format === "csv") text = csv(report);
    if (format === "html") text = html(report, locale);
    return { name: "report." + format, type: outputTypes[format], text };
  }

  scope.SurveyDeltaReport = { install: installSurveyDeltaReport, serialize };
})(globalThis);
