import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { Worker } from "node:worker_threads";
import { crc32, deflateRawSync } from "node:zlib";

await import("../survey_delta/web/imports.js");

const importer = () => {
  assert.ok(globalThis.SurveyDeltaImport, "browser importer must be installed");
  return globalThis.SurveyDeltaImport;
};

function bytesFile(name, content) {
  return new File([content], name);
}

async function fixture(name) {
  return bytesFile(name, await readFile(new URL("../examples/" + name, import.meta.url)));
}

function jsonFile(source) {
  return bytesFile("schema.json", source);
}

function archive(name, entries, {
  compress = true, declaredSize, localExtra = Buffer.alloc(0), directoryExtra = Buffer.alloc(0),
} = {}) {
  const files = [];
  const directory = [];
  let offset = 0;
  for (const [path, content] of entries) {
    const filename = Buffer.from(path);
    const data = Buffer.from(content);
    const body = compress ? deflateRawSync(data) : data;
    const local = Buffer.alloc(30 + filename.length + localExtra.length);
    const central = Buffer.alloc(46 + filename.length + directoryExtra.length);
    local.writeUInt32LE(0x04034b50);
    local.writeUInt16LE(20, 4);
    local.writeUInt16LE(compress ? 8 : 0, 8);
    local.writeUInt32LE(crc32(data), 14);
    local.writeUInt32LE(body.length, 18);
    local.writeUInt32LE(declaredSize ?? data.length, 22);
    local.writeUInt16LE(filename.length, 26);
    local.writeUInt16LE(localExtra.length, 28);
    filename.copy(local, 30);
    localExtra.copy(local, 30 + filename.length);
    central.writeUInt32LE(0x02014b50);
    central.writeUInt16LE(20, 4);
    local.copy(central, 6, 4, 30);
    central.writeUInt32LE(offset, 42);
    central.writeUInt16LE(directoryExtra.length, 30);
    filename.copy(central, 46);
    directoryExtra.copy(central, 46 + filename.length);
    files.push(local, body);
    directory.push(central);
    offset += local.length + body.length;
  }
  const tail = Buffer.alloc(22);
  tail.writeUInt32LE(0x06054b50);
  tail.writeUInt16LE(entries.length, 8);
  tail.writeUInt16LE(entries.length, 10);
  tail.writeUInt32LE(directory.reduce((total, entry) => total + entry.length, 0), 12);
  tail.writeUInt32LE(offset, 16);
  return new File([...files, ...directory, tail], name);
}

function csvBundle(questions, options, extra = [], constraints) {
  return archive("definitions.zip", [
    ["questions.csv", questions],
    ["options.csv", options],
    ...extra,
  ], constraints);
}

const legacyQuestions = "question_id,type,wording\nQ7,choice,Pick one\n";
const legacyOptions = "question_id,code,label\nQ7,01,不同意\nQ7,1,Agree\n";

test("loads v0.1 XLSX text codes exactly, including leading zeros and Chinese labels", async () => {
  const schema = await importer().read(await fixture("example-zh.xlsx"));
  assert.equal(schema.schema_version, 1);
  assert.deepEqual(schema.questions[0], {
    question_id: "Q7",
    type: "single_choice",
    wording: "我愿意继续使用这个服务。",
  });
  assert.deepEqual(schema.options.map(({ code, label }) => [code, label]), [
    ["1", "不同意"], ["2", "有些同意"], ["3", "非常同意"], ["01", "每周"], ["1", "每天"],
  ]);
});

test("reads the synthetic semantic change and option reorder verbatim", async () => {
  const changed = await importer().read(await fixture("acceptance/q7-code-meaning-changed.xlsx"));
  const reordered = await importer().read(await fixture("acceptance/option-reordered.xlsx"));
  assert.deepEqual(changed.options[0], { question_id: "Q7", code: "1", label: "同意" });
  assert.deepEqual(reordered.options.slice(0, 3).map(({ code }) => code), ["3", "1", "2"]);
});

test("includes the original XLSX location for a duplicate option code", async () => {
  await assert.rejects(
    () => fixture("acceptance/duplicate-code.xlsx").then((file) => importer().read(file)),
    /Options!B5.*duplicate.*code/i,
  );
});

test("allows an empty definition template", async () => {
  const schema = await importer().read(await fixture("template.xlsx"));
  assert.deepEqual(schema, { schema_version: 1, questions: [], options: [] });
});

test("reads typed CSV with BOM, quoted multiline text, and exact string codes", async () => {
  const bundle = csvBundle(
    "\uFEFFquestion_id,type,wording,required,scale,metadata\r\n" +
    'Q7,choice,"选项 ""A""\r\nor B",true,"{""min"":1,""max"":5,""step"":1}","{""group"":""a""}"\r\n',
    legacyOptions,
  );
  const schema = await importer().read(bundle);
  assert.deepEqual(schema.questions[0], {
    question_id: "Q7", type: "choice", wording: '选项 "A"\r\nor B', required: true,
    scale: { min: 1, max: 5, step: 1 }, metadata: { group: "a" },
  });
  assert.deepEqual(schema.options.map(({ code }) => code), ["01", "1"]);
});

test("previews raw headers and requires an explicit complete one-to-one CSV mapping", async () => {
  const bundle = csvBundle(
    "Prompt,Key,Kind,Needed\nCheck the schema,Q7,text,false\n",
    "Stored,Display,Item\n01,Yes,Q7\n",
    [],
    { compress: false },
  );
  assert.deepEqual(await importer().previewHeaders(bundle), {
    questions: ["Prompt", "Key", "Kind", "Needed"], options: ["Stored", "Display", "Item"],
  });
  await assert.rejects(() => importer().read(bundle), /questions\.csv!.*header/i);
  const mapping = {
    questions: { question_id: "Key", type: "Kind", wording: "Prompt", required: "Needed" },
    options: { question_id: "Item", code: "Stored", label: "Display" },
  };
  assert.deepEqual(await importer().read(bundle, mapping), {
    schema_version: 1,
    questions: [{ question_id: "Q7", type: "text", wording: "Check the schema", required: false }],
    options: [{ question_id: "Q7", code: "01", label: "Yes" }],
  });
  mapping.questions.type = "Key";
  await assert.rejects(() => importer().read(bundle, mapping), /questions\.csv!.+mapping/i);
});

test("locates CSV header, record, duplicate, and formula errors", async () => {
  const checks = [
    [legacyQuestions, "question_id,code,code\nQ7,01,Agree", /options\.csv!C1.*duplicate/i],
    [legacyQuestions, "question_id,code,label\nQ7,,Agree", /options\.csv!B2.*code/i],
    [legacyQuestions, "question_id,code,label\nQ7,1,Agree\nQ7,1,Yes", /options\.csv!B3.*duplicate/i],
    [legacyQuestions, "question_id,code,label\nQ7,1,=SUM(A1)", /options\.csv!C2.*formula/i],
    [legacyQuestions, 'question_id,code,label\nQ7,1,"Agree\nnext"\nQ7,1,Yes',
      /options\.csv!B4.*duplicate/i],
    [legacyQuestions + "Q7,text,Repeat\n", legacyOptions, /questions\.csv!A3.*duplicate/i],
    ["question_id,type,wording\n,text,Missing ID\n", legacyOptions, /questions\.csv!A2.*question_id/i],
    [legacyQuestions, 'question_id,code,label\nQ7,1,"a"oops', /options\.csv!C2/i],
  ];
  for (const [questions, options, expected] of checks) {
    await assert.rejects(() => importer().read(csvBundle(questions, options)), expected);
  }
});

test("rejects additional ZIP entries and impossible expansion declarations before decoding", async () => {
  const extra = csvBundle(legacyQuestions, legacyOptions, [["responses.csv", "PRIVATE\n"]]);
  await assert.rejects(() => importer().previewHeaders(extra), /responses\.csv/i);
  const tooLarge = csvBundle(legacyQuestions, legacyOptions, [], { declaredSize: 33 * 1024 * 1024 });
  await assert.rejects(() => importer().read(tooLarge), /32 MiB/i);
  const understated = csvBundle(legacyQuestions, legacyOptions, [], { declaredSize: 2 });
  await assert.rejects(() => importer().read(understated), /size|length/i);
});

test("validates JSON version, exact field types, and duplicate object keys", async () => {
  const good = '{"schema_version":1,"questions":[{"question_id":"01","type":"choice","wording":"A"}],"options":[]}';
  assert.deepEqual(await importer().read(jsonFile("\uFEFF" + good)), {
    schema_version: 1, questions: [{ question_id: "01", type: "choice", wording: "A" }], options: [],
  });
  const checks = [
    [good.replace('"01"', "1"), /questions\[0\]\.question_id.*text/i],
    [good.replace("version\":1", 'version":2'), /schema_version/i],
    [good.replace('"wording":"A"', '"wording":"A","word\\u0069ng":"B"'), /duplicate.*wording/i],
    [good.replace('"wording":"A"', '"wording":"\\ud800"'), /wording.*unicode/i],
    [good.replace('"wording":"A"', '"wording":"A","required":null'), /required.*boolean/i],
  ];
  for (const [source, expected] of checks) {
    await assert.rejects(() => importer().read(jsonFile(source)), expected);
  }
});

const workbookNS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
const officeNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const relationNS = "http://schemas.openxmlformats.org/package/2006/relationships";
const manifestNS = "http://schemas.openxmlformats.org/package/2006/content-types";

function xlsx({ extraSheet = "", questionRows = "", optionRows = "", sharedStrings, xlsxQuestions } = {}) {
  const wrap = (rows) => '<worksheet xmlns="' + workbookNS +
    '"><dimension ref="A1:XFD1048576"/><sheetData>' + rows + "</sheetData></worksheet>";
  const entries = [
    ["[Content_Types].xml", '<Types xmlns="' + manifestNS +
      '"><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/></Types>'],
    ["xl/workbook.xml", '<workbook xmlns="' + workbookNS + '" xmlns:r="' + officeNS +
      '"><sheets><sheet name="Questions" r:id="q"/><sheet name="Options" r:id="o"/>' +
      extraSheet + "</sheets></workbook>"],
    ["xl/_rels/workbook.xml.rels", '<Relationships xmlns="' + relationNS +
      '"><Relationship Id="q" Type="' + officeNS + '/worksheet" Target="worksheets/q.xml"/>' +
      '<Relationship Id="o" Type="' + officeNS + '/worksheet" Target="worksheets/o.xml"/>' +
      (sharedStrings ? '<Relationship Id="s" Type="' + officeNS +
        '/sharedStrings" Target="sharedStrings.xml"/>' : "") + "</Relationships>"],
    ["xl/worksheets/q.xml", xlsxQuestions ?? wrap(row(1, ["question_id", "type", "wording"]) + questionRows)],
    ["xl/worksheets/o.xml", wrap(row(1, ["question_id", "code", "label"]) + optionRows)],
  ];
  if (sharedStrings) entries.push(["xl/sharedStrings.xml", sharedStrings]);
  return archive("native.xlsx", entries);
}

function cell(reference, value) {
  return '<c r="' + reference + '" t="inlineStr"><is><t>' + value + "</t></is></c>";
}

function row(number, values) {
  return '<row r="' + number + '">' +
    values.map((value, index) => cell(String.fromCharCode(65 + index) + number, value)).join("") +
    "</row>";
}

test("uses actual sparse rows and reads explicit text/Unicode shared strings", async () => {
  const schema = await importer().read(xlsx({
    questionRows: row(1048576, ["Q7", "choice", "选项 &amp; notes"]),
    optionRows: '<row r="42">' + cell("A42", "Q7") + cell("B42", "01") +
      '<c r="C42" t="s"><v>0</v></c></row>',
    sharedStrings: '<sst xmlns="' + workbookNS +
      '"><si><r><t>中</t></r><r><t>文</t></r><rPh sb="0" eb="1"><t>ignored</t></rPh></si></sst>',
  }));
  assert.equal(schema.questions[0].wording, "选项 & notes");
  assert.equal(schema.options[0].label, "中文");
});

test("XLSX reports formulas and numeric identities and rejects any extra sheet first", async () => {
  const badRow = (data) => '<row r="5">' + data +
    cell("B5", "choice") + cell("C5", "Synthetic") + "</row>";
  const numeric = xlsx({ questionRows: badRow('<c r="A5" t="n"><v>1</v></c>') });
  await assert.rejects(() => importer().read(numeric), /Questions!A5.*question_id.*text/i);
  const formula = xlsx({ questionRows: badRow('<c r="A5" t="str"><f>A1</f><v>Q7</v></c>') });
  await assert.rejects(() => importer().read(formula), /Questions!A5.*formula/i);
  const extra = xlsx({
    extraSheet: '<sheet name="Responses" r:id="r"/>',
    xlsxQuestions: "This worksheet must not be opened.",
  });
  await assert.rejects(() => importer().read(extra), /Responses!A1.*unexpected worksheet/i);
});

test("prevents an unbounded XLSX column gap and rejects populated extra columns", async () => {
  const populated = '<row r="3">' + cell("XFD3", "Unexpected") + "</row>";
  await assert.rejects(
    () => importer().read(xlsx({ questionRows: populated })),
    /Questions!XFD3.*unexpected column/i,
  );
});


test("installs the same reader in a worker without a document", async () => {
  const input = await fixture("example-zh.xlsx");
  const worker = new Worker([
    'const { parentPort, workerData } = require("node:worker_threads");',
    "(" + importer().install.toString() + ")(globalThis);",
    'const input = { name: "example-zh.xlsx", size: workerData.byteLength, arrayBuffer: async () => workerData };',
    "SurveyDeltaImport.read(input).then((data) => parentPort.postMessage(data));",
  ].join("\n"), { eval: true, workerData: await input.arrayBuffer() });
  try {
    const schema = await new Promise((resolve, reject) => {
      worker.once("message", resolve);
      worker.once("error", reject);
      worker.once("exit", (status) => reject(new Error("worker exited before responding: " + status)));
    });
    assert.deepEqual(schema.options.slice(3).map(({ code }) => code), ["01", "1"]);
  } finally {
    await worker.terminate();
  }
});

test("decodes Excel shared-string escapes once and keeps literal text", async () => {
  const input = xlsx({
    questionRows: row(2, ["Q7", "choice", "_x0041_"]),
    optionRows: '<row r="2">' + cell("A2", "Q7") + cell("B2", "01") +
      '<c r="C2" t="s"><v>0</v></c></row>',
    sharedStrings: '<sst xmlns="' + workbookNS +
      '"><si><t>a-x005F_-b _x005F_x0041_ _xD83D__xDE00_</t></si></sst>',
  });
  const schema = await importer().read(input);
  assert.equal(schema.questions[0].wording, "_x0041_");
  assert.equal(schema.options[0].label, "a-x005F_-b _x0041_ 😀");
});

test("bounds aggregate UTF-8 text even when XLSX repeats one shared string", async () => {
  const text = "题🙂".repeat(2048);
  const questionBytes = 9; // Q7, choice, A
  const optionBytes = 2 + 4 + 7 * 2048; // Q7, four-digit code, 3+4 bytes per label pair
  const withinLimit = Math.floor((16 * 1024 * 1024 - questionBytes) / optionBytes);
  const input = (count) => xlsx({
    questionRows: row(2, ["Q7", "choice", "A"]),
    optionRows: Array.from({ length: count }, (_, index) => {
      const number = index + 2;
      return '<row r="' + number + '">' + cell("A" + number, "Q7") +
        cell("B" + number, String(index).padStart(4, "0")) +
        '<c r="C' + number + '" t="s"><v>0</v></c></row>';
    }).join(""),
    sharedStrings: '<sst xmlns="' + workbookNS + '"><si><t>' + text + '</t></si></sst>',
  });
  assert.equal((await importer().read(input(withinLimit))).options.length, withinLimit);
  await assert.rejects(() => importer().read(input(withinLimit + 1)), (error) => {
    assert.equal(error.location, "Options!C" + (withinLimit + 2));
    assert.match(error.message, /definition text exceeds 16 MiB/);
    return true;
  });
});

test("rejects ZIP64 extra data even when the ZIP sizes and versions are ordinary", async () => {
  const zip64 = Buffer.alloc(20);
  zip64.writeUInt16LE(1);
  zip64.writeUInt16LE(16, 2);
  for (const extra of [{ localExtra: zip64 }, { directoryExtra: zip64 }]) {
    await assert.rejects(
      () => importer().previewHeaders(csvBundle(legacyQuestions, legacyOptions, [], extra)),
      /ZIP64/i,
    );
  }
});
