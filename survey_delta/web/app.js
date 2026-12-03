(() => {
  "use strict";

  const copy = {
    en: {
      skip: "Skip to comparison", offline: "Runs on your device", language: "Language",
      mainTitle: "Compare survey versions",
      intro: "See what changed in your question definitions and option codes before you migrate.",
      inputs: "Survey files", formats: "XLSX, JSON or CSV bundle (.zip)",
      definitions: "Choose question definitions only.", beforeSchema: "Before schema", afterSchema: "After schema",
      choose: "Choose a file", mapHeaders: "Map CSV headers",
      mappingHelp: "Match each schema field to a source column. Select a column for each required field.",
      applyMapping: "Apply mapping", nativeHeaders: "Use native headers", chooseColumn: "Choose a column",
      skipColumn: "Skip this field", mapped: "Edit CSV mapping", mappingApplied: "CSV column mapping is ready.",
      nativeApplied: "Using native CSV headers.", mappingDuplicate: "Choose a different source column for each field.",
      questions: "Questions", options: "Options", question_id: "Question ID", type: "Field type",
      wording: "Wording", required: "Requiredness", scale: "Scale", metadata: "Metadata",
      code: "Code", label: "Label", sourceColumns: "Source columns",
      compare: "Compare schemas", cancel: "Cancel", example: "Synthetic example",
      demoDescription: "Explore mixed Chinese and English labels, leading-zero codes, and a code whose meaning changes.",
      tryDemo: "Try the example", demoBefore: "Before JSON", demoAfter: "After JSON", downloadReport: "Download report",
      reviewHeading: "Comparison", emptyTitle: "Choose two survey versions",
      emptyText: "Compare your files or try the synthetic example.",
      compatible: "Compatible", review: "Needs review", unsafe: "Unsafe",
      compatibleTitle: "Compatible for direct merge", reviewTitle: "Human review required",
      unsafeTitle: "Unsafe for direct merge", severity: "Severity", severityGroup: "Filter by severity",
      viewGroup: "Report view", all: "All severities", changes: "Changes", codeTable: "Code table", search: "Search",
      searchHint: "Question ID, wording, code…", jump: "Jump to question", jumpHint: "e.g. Q7", go: "Go",
      codeNote: "Review exact before-and-after codes. Confirm any recoding with the survey owner.",
      before: "Before", after: "After", noOptions: "No options", showFull: "Show full value",
      noChanges: "The two schema definitions are identical.", noMatches: "No changes match these filters.",
      noCodeMatches: "No questions match these filters.", noQuestions: "The schemas contain no questions.",
      previous: "Previous", next: "Next",
      range: (first, last, count) => first + "–" + last + " of " + count,
      page: (number, total) => "Page " + number + " of " + total,
      optionRange: (first, last, count) => "Options " + first + "–" + last + " of " + count,
      jumpMissing: id => "Question ID “" + id + "” is absent from both schemas. Check the exact ID.",
      scan: "Reading CSV headers…", readBefore: "Reading the before schema…", readAfter: "Reading the after schema…",
      validateBefore: "Validating the before schema…", validateAfter: "Validating the after schema…",
      comparing: "Comparing question IDs and option codes…", preparing: "Preparing the report…",
      readFailure: "The browser could not read the selected file. Select it again and retry.",
      fileTooLarge: limit => "Choose a file of " + limit + " MiB or less.",
      canceled: "Operation canceled.", compared: "Comparison complete.", invalidFormat: "Choose XLSX, JSON or a CSV bundle (.zip).",
      newerBrowser: "Open index.html in a current Chrome, Edge, Firefox or Safari with local Web Workers enabled.",
      missingAssets: "Keep index.html, its JavaScript files and its stylesheet together. Open index.html from the extracted folder.",
      unexpected: "Comparison stopped because the browser could not complete the operation.",
      downloadReady: name => "Download ready: " + name,
      footer: "Choose question definitions and option code tables only. Files stay in this browser.",
    },
    "zh-CN": {
      skip: "跳到对比结果", offline: "在本机运行", language: "语言",
      mainTitle: "对比问卷版本", intro: "迁移前先核对题目定义和选项编码的变更。",
      inputs: "问卷文件", formats: "XLSX、JSON 或 CSV 压缩包（.zip）",
      definitions: "请选择只包含问卷定义的文件。", beforeSchema: "旧版问卷", afterSchema: "新版问卷",
      choose: "选择文件", mapHeaders: "映射 CSV 表头", mappingHelp: "为每个字段选择对应源列，必填字段需选择。",
      applyMapping: "应用映射", nativeHeaders: "使用原生表头", chooseColumn: "选择源列",
      skipColumn: "跳过此字段", mapped: "编辑 CSV 映射", mappingApplied: "已应用 CSV 列映射。",
      nativeApplied: "已切换为原生 CSV 表头。", mappingDuplicate: "每个字段请选择不同的源列。",
      questions: "题目", options: "选项", question_id: "题目 ID", type: "题型", wording: "措辞",
      required: "必填设置", scale: "量表", metadata: "元数据", code: "编码", label: "标签",
      sourceColumns: "源表头", compare: "对比问卷", cancel: "取消", example: "合成样例",
      demoDescription: "查看中英文标签、带前导零的编码，以及编码含义变化的例子。",
      tryDemo: "试用样例", demoBefore: "旧版 JSON", demoAfter: "新版 JSON", downloadReport: "下载报告",
      reviewHeading: "对比结果", emptyTitle: "选择两个问卷版本", emptyText: "对比自己的文件，或试用合成样例。",
      compatible: "兼容", review: "待确认", unsafe: "不安全", compatibleTitle: "可直接合并",
      reviewTitle: "需人工确认", unsafeTitle: "禁止直接合并", severity: "风险级别", severityGroup: "按风险级别筛选",
      viewGroup: "报告视图", all: "所有级别", changes: "变更", codeTable: "编码表", search: "搜索",
      searchHint: "题目 ID、措辞、编码…", jump: "跳到题目", jumpHint: "例如 Q7", go: "跳转",
      codeNote: "按原始文本核对两版编码。换码需与问卷负责人确认。",
      before: "旧版", after: "新版", noOptions: "无选项", showFull: "查看完整值",
      noChanges: "两版问卷定义相同。", noMatches: "没有符合筛选条件的变更。",
      noCodeMatches: "没有符合筛选条件的题目。", noQuestions: "两版定义中均无题目。",
      previous: "上一页", next: "下一页",
      range: (first, last, count) => "第 " + first + "–" + last + " 条，共 " + count + " 条",
      page: (number, total) => "第 " + number + " 页，共 " + total + " 页",
      optionRange: (first, last, count) => "第 " + first + "–" + last + " 个选项，共 " + count + " 个",
      jumpMissing: id => "两版问卷均未找到题目 ID「" + id + "」。请核对原始 ID。",
      scan: "正在读取 CSV 表头…", readBefore: "正在读取旧版问卷…", readAfter: "正在读取新版问卷…",
      validateBefore: "正在校验旧版问卷…", validateAfter: "正在校验新版问卷…",
      comparing: "正在对比题目 ID 和选项编码…", preparing: "正在生成报告…",
      readFailure: "浏览器无法读取所选文件。请重新选择后重试。",
      fileTooLarge: limit => "请选择 " + limit + " MiB 以内的文件。",
      canceled: "操作已取消。", compared: "对比完成。", invalidFormat: "请选择 XLSX、JSON 或 CSV 压缩包（.zip）。",
      newerBrowser: "请在支持本地 Web Worker 的新版 Chrome、Edge、Firefox 或 Safari 中打开 index.html。",
      missingAssets: "请将 index.html、JavaScript 文件和样式表放在同一文件夹，并从解压后的文件夹打开 index.html。",
      unexpected: "浏览器无法完成该操作。",
      downloadReady: name => "报告可下载：" + name,
      footer: "请选择仅包含题目定义和选项编码的文件。文件始终保留在本浏览器中。",
    },
  };

  const changeLabels = {
    question_added: ["Question added", "新增题目", "检查新增题目是否符合迁移目标。"],
    question_removed: ["Question removed", "删除题目", "新版缺少旧版题目，原字段需单独处理。"],
    question_moved: ["Question moved", "题目移动", "两版共有题目的相对顺序发生变化，题目 ID 保持一致。"],
    type_changed: ["Field type changed", "题型改动", "题型发生变化，原选项和取值含义需重新核对。"],
    wording_changed: ["Wording changed", "措辞变化", "逐字对比发现差异，请人工确认两版问法。"],
    required_changed: ["Requiredness changed", "必填设置变化", "请核对必填设置对迁移规则的影响。"],
    scale_changed: ["Scale changed", "量表变化", "定义的量表发生变化，请核对取值范围和含义。"],
    metadata_changed: ["Metadata changed", "元数据变化", "定义的元数据发生变化，请核对下游字段约定。"],
    option_added: ["Option added", "新增选项", "新版加入了一个编码，请核对新增标签。"],
    option_removed: ["Option removed", "删除选项", "新版缺少旧版编码，请单独处理该编码。"],
    option_reordered: ["Options reordered", "选项重排", "两版共有编码的相对顺序发生变化。"],
    code_label_changed: ["Same code, different label", "同码不同义", "同一文本编码对应的标签发生变化。直接合并会混淆含义。"],
    label_recoded: ["Same label, different code", "同标签换码", "相同标签对应了新编码，需人工核对迁移映射。"],
    label_recode_ambiguous: ["Ambiguous recoding", "换码待确认", "相同标签对应多个编码，请逐项核对。"],
    duplicate_label: ["Duplicate option label", "重复标签", "多个编码使用相同标签，请逐项核对。"],
  };

  const demoQuestions = [
    { question_id: "Q7", type: "single_choice", wording: "Do you agree?\n你同意吗？" },
    { question_id: "Q2", type: "text", wording: "Any comments?" },
  ];
  const demo = {
    before: {
      schema_version: 1,
      questions: demoQuestions,
      options: [
        { question_id: "Q7", code: "01", label: "未作答" },
        { question_id: "Q7", code: "1", label: "不同意" },
        { question_id: "Q7", code: "2", label: "Neither / 中立" },
      ],
    },
    after: {
      schema_version: 1,
      questions: [
        demoQuestions[0],
        { question_id: "Q2", type: "text", wording: "Any comments?!" },
        { question_id: "Q3", type: "text", wording: "Anything else?" },
      ],
      options: [
        { question_id: "Q7", code: "2", label: "Neither / 中立" },
        { question_id: "Q7", code: "1", label: "同意" },
        { question_id: "Q7", code: "01", label: "未作答" },
      ],
    },
  };

  const $ = id => document.getElementById(id);
  const sides = ["before", "after"];
  const severities = ["compatible", "review", "unsafe"];
  const formats = ["json", "csv", "html"];
  const mappingFields = {
    questions: { question_id: true, type: true, wording: true, required: false, scale: false, metadata: false },
    options: { question_id: true, code: true, label: true },
  };
  const pageSize = 12;
  const optionsPerPage = 12;
  const state = {
    locale: "en", files: {}, mappings: {}, editor: null, operation: null,
    report: null, page: 0, view: "changes", status: [], error: null,
  };

  function t(key, ...values) {
    const value = copy[state.locale][key] ?? copy.en[key] ?? key;
    return typeof value === "function" ? value(...values) : value;
  }

  function node(tag, className, content) {
    const result = document.createElement(tag);
    if (className) result.className = className;
    if (content !== undefined) result.textContent = content;
    return result;
  }

  function announce(key, ...args) {
    state.status = key ? [key, ...args] : [];
    $("status").textContent = key ? t(key, ...args) : "";
  }

  function showError(error) {
    state.error = error;
    $("error").hidden = !error;
    if (!error) {
      $("error").textContent = "";
      return;
    }
    const message = error.key ? t(error.key, ...(error.args ?? [])) : error.message || t("unexpected");
    const filename = state.files[error.side]?.name;
    const prefix = error.side ? [t(error.side + "Schema"), message.startsWith(filename + ":") ? "" : filename].filter(Boolean).join(" · ") : "";
    const location = error.location && !message.includes(error.location) ? error.location : "";
    $("error").textContent = [prefix, location, message].filter(Boolean).join(" — ");
  }

  function updateLocale() {
    state.locale = $("language-select").value;
    document.documentElement.lang = state.locale;
    document.querySelectorAll("[data-i18n]").forEach(element => {
      element.textContent = t(element.dataset.i18n);
    });
    $("search-filter").placeholder = t("searchHint");
    $("jump-id").placeholder = t("jumpHint");
    $("downloads").setAttribute("aria-label", t("downloadReport"));
    $("severity-counts").setAttribute("aria-label", t("severityGroup"));
    document.querySelector(".views").setAttribute("aria-label", t("viewGroup"));
    updateControls();
    if (state.editor) renderMapping();
    if (state.report) renderReport();
    announce(...state.status);
    showError(state.error);
  }

  function updateControls() {
    const busy = Boolean(state.operation);
    for (const side of sides) {
      const file = state.files[side];
      const input = $(side + "-file");
      const mapButton = $(side + "-mapping");
      $(side + "-name").textContent = file ? file.name : t("choose");
      input.closest(".file-card").dataset.selected = String(Boolean(file));
      input.disabled = busy;
      input.setAttribute("aria-label", t(side + "Schema"));
      mapButton.hidden = !file || !file.name.toLowerCase().endsWith(".zip");
      mapButton.disabled = busy;
      mapButton.textContent = state.mappings[side] ? t("mapped") : t("mapHeaders");
      mapButton.setAttribute("aria-expanded", String(state.editor?.side === side));
      mapButton.setAttribute("aria-controls", "mapping-panel");
    }
    $("compare-button").disabled = busy || Boolean(state.editor) || !state.files.before || !state.files.after;
    $("demo-button").disabled = busy;
    $("task").hidden = !busy;
    $("result-content").setAttribute("aria-busy", String(busy));
    for (const format of formats) $("download-" + format).disabled = busy;
  }

  function clearReport() {
    state.report = null;
    $("empty").hidden = false;
    $("result-content").hidden = true;
    $("downloads").hidden = true;
    delete $("result-status").dataset.status;
    $("changes").replaceChildren();
    $("code-table").replaceChildren();
    $("question-ids").replaceChildren();
  }

  function selectFile(side, file) {
    showError(null);
    announce();
    clearReport();
    closeMapping();
    delete state.mappings[side];
    if (file && !/\.(?:xlsx|json|zip)$/i.test(file.name)) {
      delete state.files[side];
      $(side + "-file").value = "";
      showError({ key: "invalidFormat", side });
    } else {
      state.files[side] = file;
    }
    updateControls();
  }

  function workerMain() {
    "use strict";
    function byteSource({ name, bytes }) {
      return { name, size: bytes.byteLength, arrayBuffer: async () => bytes };
    }

    globalThis.onmessage = async ({ data }) => {
      const progress = (stage, value) => postMessage({ stage, value });
      let side = data.side;
      let result;
      try {
        if (data.action === "compare") {
          side = "before";
          progress("validateBefore", 2);
          const before = await SurveyDeltaImport.read(byteSource(data.files.before), data.mappings.before);
          side = "after";
          progress("validateAfter", 3);
          const after = await SurveyDeltaImport.read(byteSource(data.files.after), data.mappings.after);
          side = undefined;
          progress("comparing", 4);
          result = SurveyDeltaCompare.compare(before, after);
          result.sources = { old: data.files.before.name, new: data.files.after.name };
        } else if (data.action === "preview") {
          result = await SurveyDeltaImport.previewHeaders(byteSource(data.file));
        } else if (data.action === "export") {
          result = SurveyDeltaReport.serialize(data.format, data.report, data.locale);
        }
        postMessage({ result });
      } catch (error) {
        postMessage({ error: { side, message: String(error.message ?? error), location: error.location } });
      }
    };
  }

  function startOperation(data, stage, done, focusTarget) {
    showError(null);
    const installers = data.action === "export" ?
      [globalThis.SurveyDeltaReport?.install] : [globalThis.SurveyDeltaImport?.install];
    if (data.action === "compare") installers.push(globalThis.SurveyDeltaCompare?.install);
    if (!installers.every(install => typeof install === "function")) {
      showError({ key: "missingAssets" });
      return;
    }

    let worker, url;
    try {
      const parts = installers.map(install => "(" + install.toString() + ")(globalThis);\n");
      parts.push("(" + workerMain.toString() + ")();\n");
      url = URL.createObjectURL(new Blob(parts, { type: "text/javascript" }));
      worker = new Worker(url);
    } catch {
      if (url) URL.revokeObjectURL(url);
      showError({ key: "newerBrowser" });
      return;
    }

    const operation = { worker, url, focusTarget };
    state.operation = operation;
    updateControls();
    $("progress").max = 5;
    $("progress").removeAttribute("value");
    announce(stage);
    // The trigger becomes disabled while work runs, so keep cancellation in the keyboard flow.
    if (document.activeElement === focusTarget || document.activeElement === document.body) $("cancel-button").focus();

    worker.onmessage = ({ data: message }) => {
      if (state.operation !== operation) return;
      if (message.stage) {
        $("progress").value = message.value;
        announce(message.stage);
        return;
      }
      stopOperation();
      if (message.error) {
        showError(message.error);
        announce();
        focusTarget?.focus();
        return;
      }
      done(message.result);
    };
    worker.onerror = () => {
      if (state.operation !== operation) return;
      stopOperation();
      announce();
      showError({ key: "newerBrowser" });
      focusTarget?.focus();
    };
    dispatchOperation(data, operation);
  }

  function readLocalFile(file, operation) {
    const maxBytes = globalThis.SurveyDeltaImport.maxSourceBytes;
    if (file.size > maxBytes) {
      return Promise.reject({ key: "fileTooLarge", args: [maxBytes / (1024 * 1024)] });
    }

    // Read the actual selection on the page. WebKit can reject a cloned File inside a
    // blob worker when index.html opens as a local file. ArrayBuffers transfer directly.
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      operation.reader = reader;
      reader.onload = () => {
        if (reader.result.byteLength !== file.size) reject({ key: "readFailure" });
        else resolve({ name: file.name, bytes: reader.result });
      };
      reader.onerror = () => reject({ key: "readFailure" });
      reader.onabort = () => reject({ key: "canceled" });
      reader.readAsArrayBuffer(file);
    });
  }

  async function dispatchOperation(data, operation) {
    let input = data;
    let side = data.side;
    const transfer = [];

    try {
      if (data.action === "compare") {
        const files = {};
        for (side of sides) {
          if (state.operation !== operation) return;
          $("progress").value = side === "before" ? 0 : 1;
          announce(side === "before" ? "readBefore" : "readAfter");
          files[side] = await readLocalFile(data.files[side], operation);
          transfer.push(files[side].bytes);
        }
        input = { ...data, files };
      } else if (data.action === "preview") {
        const file = await readLocalFile(data.file, operation);
        transfer.push(file.bytes);
        input = { ...data, file };
      }

      if (state.operation === operation) operation.worker.postMessage(input, transfer);
    } catch (error) {
      if (state.operation !== operation) return;
      stopOperation();
      announce();
      showError({ side, key: error.key ?? "unexpected", args: error.args });
      operation.focusTarget?.focus();
    }
  }

  function stopOperation() {
    const operation = state.operation;
    if (!operation) return;
    state.operation = null;
    if (operation.reader?.readyState === FileReader.LOADING) operation.reader.abort();
    operation.worker.terminate();
    URL.revokeObjectURL(operation.url);
    updateControls();
  }

  function closeMapping() {
    state.editor = null;
    $("mapping-panel").hidden = true;
    $("mapping-fields").replaceChildren();
    updateControls();
  }

  function openMapping(side) {
    if (state.editor?.side === side) {
      closeMapping();
      return;
    }
    closeMapping();
    const trigger = $(side + "-mapping");
    startOperation({ action: "preview", side, file: state.files[side] }, "scan", headers => {
      const mapped = state.mappings[side];
      const selected = {};
      for (const [table, fields] of Object.entries(mappingFields)) {
        selected[table] = {};
        for (const field of Object.keys(fields)) {
          selected[table][field] = mapped ? (mapped[table][field] ?? "") : (headers[table].includes(field) ? field : "");
        }
      }
      state.editor = { side, headers, selected };
      $("mapping-panel").hidden = false;
      renderMapping();
      announce();
      updateControls();
      $("mapping-title").focus();
    }, trigger);
  }

  function renderMapping() {
    const editor = state.editor;
    const fieldsContainer = $("mapping-fields");
    fieldsContainer.replaceChildren();
    $("mapping-title").textContent = t("mapHeaders") + " · " + t(editor.side + "Schema");
    for (const [table, fields] of Object.entries(mappingFields)) {
      const group = node("fieldset");
      group.append(node("legend", "", t(table)));
      const headers = editor.headers[table];
      group.append(node("p", "subtle", t("sourceColumns") + " — " + headers.join(" · ")));
      for (const [field, required] of Object.entries(fields)) {
        const label = node("label", "", t(field) + (required ? " *" : ""));
        const input = node("select");
        input.name = table + "." + field;
        input.required = required;
        const placeholder = node("option", "", t(required ? "chooseColumn" : "skipColumn"));
        placeholder.value = "";
        input.append(placeholder);
        for (const header of headers) {
          const option = node("option", "", header);
          option.value = header;
          input.append(option);
        }
        input.value = editor.selected[table][field];
        input.addEventListener("change", () => { editor.selected[table][field] = input.value; });
        label.append(input);
        group.append(label);
      }
      fieldsContainer.append(group);
    }
  }

  function applyMapping(event) {
    event.preventDefault();
    const { side, selected } = state.editor;
    const mapping = {};
    for (const [table, pairs] of Object.entries(selected)) {
      const columns = Object.entries(pairs).filter(([, value]) => value !== "");
      if (new Set(columns.map(([, value]) => value)).size !== columns.length) {
        showError({ key: "mappingDuplicate", side });
        return;
      }
      mapping[table] = Object.fromEntries(columns);
    }
    state.mappings[side] = mapping;
    showError(null);
    announce("mappingApplied");
    clearReport();
    closeMapping();
    ($("compare-button").disabled ? $(side + "-mapping") : $("compare-button")).focus();
  }

  function exampleText(side) {
    return JSON.stringify(demo[side], null, 2) + "\n";
  }

  function exampleName(side) {
    return "survey-" + side + ".json";
  }

  function compare(focusTarget) {
    if (!state.files.before || !state.files.after) return;
    clearReport();
    startOperation({ action: "compare", files: state.files, mappings: state.mappings }, "readBefore", report => {
      state.report = report;
      state.page = 0;
      state.view = "changes";
      $("search-filter").value = "";
      $("severity-filter").value = "all";
      $("jump-id").value = "";
      $("jump-feedback").hidden = true;
      $("empty").hidden = true;
      $("result-content").hidden = false;
      $("downloads").hidden = false;
      renderReport();
      updateSuggestions();
      announce("compared");
      $("results-title").focus();
    }, focusTarget);
  }

  function renderReport() {
    const { report } = state;
    const severity = report.severity;
    $("result-status").dataset.status = severity;
    $("summary-mark").textContent = { compatible: "✓", review: "?", unsafe: "!" }[severity] ?? "?";
    $("result-decision").textContent = t(severity + "Title");
    $("result-explanation").textContent = state.locale === "zh-CN" ? ({
      compatible: "变更可按稳定的题目 ID 和文本编码对齐。",
      review: "请先核对带有待确认标记的变更，再决定迁移方案。",
      unsafe: "至少一项变更会丢失数据或改变含义，请逐项核对后制定迁移方案。",
    })[severity] : report.explanation;
    const counts = { compatible: 0, review: 0, unsafe: 0 };
    for (const change of report.changes) counts[change.severity] += 1;
    for (const level of severities) $("count-" + level).textContent = counts[level];
    renderList();
  }

  function changeTitle(change) {
    return changeLabels[change.kind]?.[state.locale === "zh-CN" ? 1 : 0] ?? change.kind.replace(/_/g, " ");
  }

  function includesTerms(values, terms) {
    const text = values.map(value => {
      if (value === null || value === undefined) return "";
      return typeof value === "string" ? value : JSON.stringify(value);
    }).join("\n").toLowerCase();
    return terms.every(term => text.includes(term));
  }

  function visibleRows() {
    const { report, view } = state;
    const severity = $("severity-filter").value;
    const query = $("search-filter").value.trim().toLowerCase();
    const terms = query ? query.split(/\s+/u) : [];
    const selectedChanges = severity === "all" ? report.changes : report.changes.filter(change => change.severity === severity);
    if (view === "changes") {
      return terms.length ? selectedChanges.filter(change => includesTerms([
        change.question_id, change.kind, changeTitle(change), change.explanation, change.code,
        change.label, change.before, change.after,
      ], terms)) : selectedChanges;
    }

    const identifiers = severity === "all" ? null : new Set(selectedChanges.map(change => change.question_id));
    return report.code_table.filter(row => (!identifiers || identifiers.has(row.question_id)) &&
      (!terms.length || includesTerms([row.question_id, row.before, row.after], terms)));
  }

  function renderList() {
    const options = $("severity-filter").value;
    document.querySelectorAll(".count").forEach(button => {
      button.setAttribute("aria-pressed", String(button.dataset.severity === options));
    });
    const showingChanges = state.view === "changes";
    $("show-changes").setAttribute("aria-pressed", String(showingChanges));
    $("show-code-table").setAttribute("aria-pressed", String(!showingChanges));
    $("changes").hidden = !showingChanges;
    $("code-table").hidden = showingChanges;
    $("code-note").hidden = showingChanges;

    const rows = visibleRows();
    const totalPages = Math.max(1, Math.ceil(rows.length / pageSize));
    state.page = Math.max(0, Math.min(state.page, totalPages - 1));
    const start = state.page * pageSize;
    const end = Math.min(start + pageSize, rows.length);
    $("changes").replaceChildren();
    $("code-table").replaceChildren();
    const region = showingChanges ? $("changes") : $("code-table");
    const makeCard = showingChanges ? changeCard : codeCard;
    for (const row of rows.slice(start, end)) region.append(makeCard(row));
    if (rows.length) {
      $("list-status").textContent = t("range", start + 1, end, rows.length);
    } else if (showingChanges) {
      $("list-status").textContent = t(state.report.changes.length ? "noMatches" : "noChanges");
    } else {
      $("list-status").textContent = t(state.report.code_table.length ? "noCodeMatches" : "noQuestions");
    }

    $("pagination").hidden = totalPages <= 1;
    $("page-number").textContent = t("page", state.page + 1, totalPages);
    $("previous-page").disabled = state.page === 0;
    $("next-page").disabled = state.page + 1 === totalPages;
  }

  function cardFor(id) {
    const card = node("article", "change-card");
    card.dataset.questionId = id;
    card.tabIndex = -1;
    return card;
  }

  function changeCard(change) {
    const card = cardFor(change.question_id);
    card.dataset.kind = change.kind;
    const head = node("header", "change-top");
    const badge = node("span", "severity-badge", t(change.severity));
    badge.dataset.severity = change.severity;
    head.append(node("code", "question-id", change.question_id), node("h3", "", changeTitle(change)), badge);
    if (change.code !== undefined) head.append(node("code", "", change.code));
    if (change.label !== undefined) head.append(node("span", "", change.label));
    const nowRequired = change.severity === "unsafe" &&
      (change.kind === "question_added" || change.kind === "required_changed");
    const zhReason = nowRequired ? "新版要求对此题填写取值，请核对旧版中缺失值的处理方式。" : changeLabels[change.kind]?.[2];
    const explanation = state.locale === "zh-CN" ? (zhReason ?? change.explanation) : change.explanation;
    card.append(head, node("p", "change-reason", explanation));
    const columns = node("div", "sides");
    columns.append(valuePanel("before", change.before), valuePanel("after", change.after));
    card.append(columns);
    return card;
  }

  function valuePanel(side, value) {
    const panel = node("div", "side");
    panel.append(node("h4", "side-heading", t(side)));
    const text = value === undefined || value === null ? "—" :
      typeof value === "string" ? value : JSON.stringify(value, null, 2);
    if (text.length <= 2000) {
      panel.append(node("pre", "", text));
    } else {
      const details = node("details");
      const fullValue = node("pre");
      details.append(node("summary", "", t("showFull")), fullValue);
      details.addEventListener("toggle", () => { fullValue.textContent = details.open ? text : ""; });
      panel.append(node("pre", "", text.slice(0, 2000) + "…"), details);
    }
    return panel;
  }

  function codeCard(question) {
    const card = cardFor(question.question_id);
    const heading = node("h3", "change-top");
    heading.append(node("code", "question-id", question.question_id));
    card.append(heading);
    const columns = node("div", "sides");
    for (const side of sides) columns.append(codePanel(side, question[side]));
    card.append(columns);
    return card;
  }

  function codePanel(side, options) {
    const panel = node("div", "side");
    panel.append(node("h4", "side-heading", t(side)));
    if (!options.length) {
      panel.append(node("p", "subtle", t("noOptions")));
      return panel;
    }
    const table = node("table", "option-table");
    const header = table.createTHead().insertRow();
    for (const label of ["code", "label"]) {
      const head = node("th", "", t(label));
      head.scope = "col";
      header.append(head);
    }
    const body = table.createTBody();
    panel.append(table);
    let page = 0;
    const previous = node("button", "text-button code-next", t("previous"));
    const next = node("button", "text-button code-next", t("next"));
    [previous.type, next.type] = ["button", "button"];
    const status = node("p", "subtle");
    if (options.length > optionsPerPage) panel.append(status, previous, document.createTextNode(" · "), next);

    function renderOptions() {
      const start = page * optionsPerPage;
      const end = Math.min(start + optionsPerPage, options.length);
      body.replaceChildren();
      for (const option of options.slice(start, end)) {
        const row = body.insertRow();
        row.insertCell().append(node("code", "", option.code));
        row.insertCell().textContent = option.label;
      }
      status.textContent = t("optionRange", start + 1, end, options.length);
      previous.disabled = start === 0;
      next.disabled = end === options.length;
    }
    previous.addEventListener("click", () => { page -= 1; renderOptions(); });
    next.addEventListener("click", () => { page += 1; renderOptions(); });
    renderOptions();
    return panel;
  }

  function updateSuggestions() {
    const prefix = $("jump-id").value;
    const suggestionList = $("question-ids");
    suggestionList.replaceChildren();
    let count = 0;
    for (const row of state.report.code_table) {
      if (!row.question_id.startsWith(prefix)) continue;
      const option = node("option");
      option.value = row.question_id;
      suggestionList.append(option);
      count += 1;
      if (count === 50) break;
    }
  }

  function jumpToQuestion(event) {
    event.preventDefault();
    if (!state.report) return;
    const id = $("jump-id").value;
    const onChanges = state.report.changes.findIndex(row => row.question_id === id);
    const onCodes = state.report.code_table.findIndex(row => row.question_id === id);
    if (onChanges < 0 && onCodes < 0) {
      $("jump-feedback").hidden = false;
      $("jump-feedback").textContent = t("jumpMissing", id);
      return;
    }
    $("jump-feedback").hidden = true;
    $("severity-filter").value = "all";
    $("search-filter").value = "";
    const showingChanges = state.view === "changes" && onChanges >= 0;
    state.view = showingChanges ? "changes" : "code-table";
    state.page = Math.floor((showingChanges ? onChanges : onCodes) / pageSize);
    renderList();
    const cards = $(state.view).querySelectorAll(".change-card");
    const card = Array.from(cards).find(item => item.dataset.questionId === id);
    card?.focus();
  }

  function filter(event) {
    if (event?.target.id !== "jump-id") $("jump-feedback").hidden = true;
    state.page = 0;
    renderList();
  }

  function download({ name, type, text }) {
    const url = URL.createObjectURL(new Blob([text], { type }));
    const anchor = node("a");
    anchor.href = url;
    anchor.download = name;
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    announce("downloadReady", name);
  }

  for (const side of sides) {
    $(side + "-file").addEventListener("change", event => selectFile(side, event.target.files[0]));
    $(side + "-mapping").addEventListener("click", () => openMapping(side));
    $("demo-" + side).addEventListener("click", () => {
      download({ name: exampleName(side), type: "application/json;charset=utf-8", text: exampleText(side) });
    });
  }
  $("language-select").addEventListener("change", updateLocale);
  $("compare-button").addEventListener("click", event => compare(event.currentTarget));
  $("demo-button").addEventListener("click", event => {
    closeMapping();
    for (const side of sides) {
      $(side + "-file").value = "";
      state.files[side] = new File([exampleText(side)], exampleName(side), { type: "application/json" });
      delete state.mappings[side];
    }
    updateControls();
    compare(event.currentTarget);
  });
  $("cancel-button").addEventListener("click", () => {
    const focusTarget = state.operation?.focusTarget;
    stopOperation();
    announce("canceled");
    focusTarget?.focus();
  });
  $("mapping-form").addEventListener("submit", applyMapping);
  $("clear-mapping").addEventListener("click", () => {
    const side = state.editor.side;
    delete state.mappings[side];
    showError(null);
    announce("nativeApplied");
    clearReport();
    closeMapping();
    ($("compare-button").disabled ? $(side + "-mapping") : $("compare-button")).focus();
  });

  $("show-changes").addEventListener("click", () => { state.view = "changes"; filter(); });
  $("show-code-table").addEventListener("click", () => { state.view = "code-table"; filter(); });
  $("severity-filter").addEventListener("change", filter);
  let searchTimer;
  $("search-filter").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => { if (state.report) filter(); }, 100);
  });
  document.querySelectorAll(".count").forEach(button => {
    button.addEventListener("click", () => {
      const select = $("severity-filter");
      select.value = select.value === button.dataset.severity ? "all" : button.dataset.severity;
      filter();
    });
  });
  $("jump-id").addEventListener("input", () => {
    $("jump-feedback").hidden = true;
    updateSuggestions();
  });
  $("jump-form").addEventListener("submit", event => {
    clearTimeout(searchTimer);
    jumpToQuestion(event);
  });
  $("previous-page").addEventListener("click", () => { state.page -= 1; renderList(); });
  $("next-page").addEventListener("click", () => { state.page += 1; renderList(); });
  for (const format of formats) {
    const button = $("download-" + format);
    button.addEventListener("click", () => {
      startOperation({ action: "export", format, report: state.report, locale: state.locale }, "preparing",
        result => { download(result); button.focus(); }, button);
    });
  }
  if (navigator.language.toLowerCase().startsWith("zh")) $("language-select").value = "zh-CN";
  updateLocale();
})();
