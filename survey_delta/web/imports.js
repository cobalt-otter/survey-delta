/* Offline XLSX, CSV bundle and JSON definition import. The installer is self-contained
 * so the same implementation can run in an offline Blob worker and a Node test. */
(function installSurveyDeltaImport(scope) {
  "use strict";

  const MAX_INPUT = 8 * 1024 * 1024;
  const MAX_INFLATED = 32 * 1024 * 1024;
  const MAX_DEFINITION_TEXT = 16 * 1024 * 1024;
  const MAX_ZIP_ENTRIES = 256;
  const MAX_TEXT = 4096;
  const RECORD_LIMITS = { questions: 10000, options: 50000 };
  const QUESTION = ["question_id", "type", "wording"];
  const EXTENDED = [...QUESTION, "required", "scale", "metadata"];
  const OPTION = ["question_id", "code", "label"];
  const TABLES = ["questions", "options"];
  const SHEETS = { Questions: "questions", Options: "options" };
  const CSV_MEMBERS = { questions: "questions.csv", options: "options.csv" };
  const BLANK = /^[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]*$/u;
  const UTF8 = new TextDecoder("utf-8", { fatal: true });
  const UTF16LE = new TextDecoder("utf-16le", { fatal: true });
  const UTF16BE = new TextDecoder("utf-16be", { fatal: true });

  function fail(filename, location, message) {
    const error = new Error(filename + (location ? ": " + location : "") + ": " + message);
    error.name = "SurveyDeltaImportError";
    error.location = location;
    throw error;
  }

  function columnName(index) {
    let result = "";
    for (let value = index + 1; value > 0; value = Math.floor((value - 1) / 26)) {
      result = String.fromCharCode(65 + (value - 1) % 26) + result;
    }
    return result;
  }

  function cellLocation(member, row, column) {
    return member + "!" + columnName(column) + row;
  }

  function decode(bytes, filename, member, decoder = UTF8) {
    try {
      return decoder.decode(bytes);
    } catch {
      fail(filename, member, "expected " + decoder.encoding.toUpperCase() + " text");
    }
  }

  function decodeXML(bytes, filename, member) {
    let decoder = UTF8;
    if (bytes[0] === 0xff && bytes[1] === 0xfe) decoder = UTF16LE;
    else if (bytes[0] === 0xfe && bytes[1] === 0xff) decoder = UTF16BE;
    return decode(bytes, filename, member, decoder);
  }

  function isObject(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value);
  }

  function own(object, key) {
    return Object.prototype.hasOwnProperty.call(object, key);
  }

  function validateText(value, bad, nonempty = true) {
    if (typeof value !== "string" || (nonempty && BLANK.test(value))) {
      bad(nonempty ? "must be nonempty text" : "must be text");
    }
    if (value.length > MAX_TEXT * 2) bad("must contain at most " + MAX_TEXT + " characters");
    let codePoints = 0;
    let bytes = 0;
    for (let index = 0; index < value.length; index++) {
      const code = value.charCodeAt(index);
      if (code >= 0xd800 && code <= 0xdfff) {
        const low = value.charCodeAt(index + 1);
        if (code >= 0xdc00 || !(low >= 0xdc00 && low <= 0xdfff)) bad("must contain valid Unicode");
        index++;
        bytes += 4;
      } else {
        bytes += code < 0x80 ? 1 : code < 0x800 ? 2 : 3;
      }
      codePoints++;
      if (codePoints > MAX_TEXT) bad("must contain at most " + MAX_TEXT + " characters");
    }
    return bytes;
    return value;
  }

  function parseJSON(source, filename, location) {
    let value;
    try {
      value = JSON.parse(source);
    } catch {
      fail(filename, location, "invalid JSON");
    }
    // JSON.parse accepts duplicate names. Inspect the valid token stream to
    // catch collisions after unescaping keys, including keys inside metadata.
    const tokens = /"(?:\\[\s\S]|[^"\\])*"|[{}\[\]]/g;
    const objects = [];
    for (const token of source.matchAll(tokens)) {
      const leading = token[0][0];
      if (leading === "{" || leading === "[") {
        objects.push(leading === "{" ? new Set() : null);
        if (objects.length > 32) fail(filename, location, "JSON nesting exceeds 32 levels");
      } else if (leading === "}" || leading === "]") {
        objects.pop();
      } else if (objects.at(-1)) {
        let next = token.index + token[0].length;
        while (/[\u0009\u000a\u000d\u0020]/.test(source.charAt(next))) next++;
        if (source[next] === ":") {
          const key = JSON.parse(token[0]);
          const seen = objects.at(-1);
          if (seen.has(key)) fail(filename, location, "duplicate JSON key " + JSON.stringify(key));
          seen.add(key);
        }
      }
    }
    return value;
  }

  function resultBuilder(filename) {
    const schema = { schema_version: 1, questions: [], options: [] };
    const seen = new Map();
    let definitionBytes = 0;
    const countText = (bytes, location) => {
      definitionBytes += bytes;
      if (definitionBytes > MAX_DEFINITION_TEXT) fail(filename, location, "definition text exceeds 16 MiB");
    };
    return {
      schema,
      add(table, record, locate, kind) {
        const bad = (field, message) => fail(filename, locate(field), field + " " + message);
        const fields = table === "questions" ? QUESTION : OPTION;
        const isJSON = kind === "json";
        if (!isObject(record)) fail(filename, locate(), "expected an object");
        const allowed = table === "questions" ? EXTENDED : OPTION;
        for (const field of Object.keys(record)) {
          if (!allowed.includes(field)) bad(field, "is an unexpected field");
        }
        const item = {};
        for (const field of fields) {
          const value = record[field];
          countText(validateText(value, (message) => bad(field, message)), locate(field));
          item[field] = value;
        }
        if (schema[table].length >= RECORD_LIMITS[table]) {
          fail(filename, locate("question_id"), "too many " + table + " (limit " + RECORD_LIMITS[table] + ")");
        }
        if (table === "questions") {
          if (seen.has(item.question_id)) bad("question_id", "is a duplicate");
          if (own(record, "required") && (isJSON || record.required !== "")) {
            const value = record.required;
            if (typeof value === "boolean") {
              item.required = value;
            } else if (!isJSON && (value === "true" || value === "false")) {
              item.required = value === "true";
            } else {
              bad("required", "must be a boolean (true or false)");
            }
          }
          for (const field of ["scale", "metadata"]) {
            if (!own(record, field) || (!isJSON && record[field] === "")) continue;
            const value = !isJSON && typeof record[field] === "string"
              ? parseJSON(record[field], filename, locate(field))
              : record[field];
            if (!isObject(value)) bad(field, "must be an object");
            if (field === "scale") {
              if (Object.keys(value).length !== 3 || !["min", "max", "step"]
                .every((key) => own(value, key) && Number.isSafeInteger(value[key])) ||
                value.min >= value.max || value.step <= 0) {
                bad(field, "requires safe integers min < max and step > 0");
              }
            } else {
              for (const [key, text] of Object.entries(value)) {
                const location = locate(field);
                countText(validateText(key, (message) => bad(field, "key " + message), false), location);
                countText(validateText(text, (message) => bad(field, "value " + message), false), location);
              }
            }
            item[field] = value;
          }
          seen.set(item.question_id, new Set());
        } else {
          const codes = seen.get(item.question_id);
          if (!codes) bad("question_id", "does not identify a defined question");
          if (codes.has(item.code)) bad("code", "is a duplicate option code");
          codes.add(item.code);
        }
        schema[table].push(item);
      },
    };
  }

  function readJSON(source, filename) {
    const value = parseJSON(source, filename, null);
    if (!isObject(value)) fail(filename, null, "expected a JSON schema object");
    if (value.schema_version !== 1) fail(filename, "schema_version", "expected version 1");
    for (const key of Object.keys(value)) {
      if (key !== "schema_version" && !TABLES.includes(key)) fail(filename, key, "unexpected field");
    }
    const result = resultBuilder(filename);
    for (const table of TABLES) {
      if (!Array.isArray(value[table])) fail(filename, table, "expected an array");
      if (value[table].length > RECORD_LIMITS[table]) {
        fail(filename, table, "too many records (limit " + RECORD_LIMITS[table] + ")");
      }
      value[table].forEach((record, index) => {
        const path = table + "[" + index + "]";
        result.add(table, record, (field) => field ? path + "." + field : path, "json");
      });
    }
    return result.schema;
  }

  function nativeColumns(headers, table, bad) {
    const extended = table === "questions" && EXTENDED.slice(QUESTION.length)
      .some((field, index) => headers[index + QUESTION.length] === field);
    const fields = table === "questions" ? (extended ? EXTENDED : QUESTION) : OPTION;
    fields.forEach((field, index) => {
      if (headers[index] !== field) bad(index, "expected header " + JSON.stringify(field));
    });
    if (headers.length > fields.length) bad(fields.length, "unexpected column");
    return new Map(fields.map((name, index) => [name, index]));
  }

  function explicitColumns(headers, table, mapping, bad) {
    if (!isObject(mapping)) bad(0, "expected a CSV mapping object");
    const fields = table === "questions" ? EXTENDED : OPTION;
    const required = table === "questions" ? QUESTION : OPTION;
    const choices = new Map(headers.map((name, index) => [name, index]));
    const columns = new Map();
    const used = new Set();
    for (const field of required) {
      if (!own(mapping, field)) bad(0, "CSV mapping is missing " + field);
    }
    for (const [field, header] of Object.entries(mapping)) {
      if (!fields.includes(field)) bad(0, "unknown CSV mapping field " + field);
      const index = choices.get(header);
      if (index === undefined) bad(0, "CSV mapping refers to an unknown header for " + field);
      if (used.has(index)) bad(index, "CSV mapping uses this header more than once");
      used.add(index);
      columns.set(field, index);
    }
    for (let index = 0; index < headers.length; index++) {
      if (!used.has(index)) bad(index, "CSV mapping must use every source header");
    }
    return columns;
  }

  function tableReader(filename, member, table, kind, result, mapping) {
    let columns;
    let width = 0;
    const bad = (row, column, message) => fail(filename, cellLocation(member, row, column), message);
    return {
      headers(row, headers) {
        const headerError = (column, message) => bad(row, column, message);
        validateHeaders(filename, member, row, headers, kind);
        width = headers.length;
        columns = mapping === undefined
          ? nativeColumns(headers, table, headerError)
          : explicitColumns(headers, table, mapping, headerError);
      },
      row(row, values) {
        const record = {};
        for (const [column, cell] of values) {
          if (column >= width) bad(row, column, "unexpected column");
          if (cell.formula || (kind === "csv" && cell.value.startsWith("="))) {
            bad(row, column, "definition field contains a formula");
          }
        }
        for (const [field, column] of columns) {
          record[field] = values.get(column)?.value ?? "";
        }
        result.add(table, record, (field) => cellLocation(member, row, columns.get(field) ?? 0), kind);
      },
      width() {
        return width;
      },
    };
  }

  const CRC_TABLE = Uint32Array.from({ length: 256 }, (_, byte) => {
    let crc = byte;
    for (let bit = 0; bit < 8; bit++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
    return crc;
  });

  function crc32(bytes) {
    let crc = 0xffffffff;
    for (const byte of bytes) crc = (crc >>> 8) ^ CRC_TABLE[(crc ^ byte) & 0xff];
    return (crc ^ 0xffffffff) >>> 0;
  }

  function zipDirectory(buffer, filename, decodeMember = decode) {
    const bytes = new Uint8Array(buffer);
    const view = new DataView(buffer);
    const u16 = (offset) => view.getUint16(offset, true);
    const u32 = (offset) => view.getUint32(offset, true);
    const bad = (member, message) => fail(filename, member, message);
    const signature = (offset, magic) => offset >= 0 && offset + 4 <= bytes.length && u32(offset) === magic;
    const checkExtraFields = (start, length, path) => {
      const end = start + length;
      for (let position = start; position < end;) {
        if (position + 4 > end) bad(path, "invalid ZIP extra field");
        if (u16(position) === 1) bad(path, "ZIP64 extra fields are unsupported");
        position += 4 + u16(position + 2);
        if (position > end) bad(path, "invalid ZIP extra field length");
      }
    };

    // Locate the central directory without inflating or decoding member data.
    let tail = bytes.length - 22;
    const floor = Math.max(0, tail - 65535);
    while (tail >= floor &&
      (!signature(tail, 0x06054b50) || tail + 22 + u16(tail + 20) !== bytes.length)) tail--;
    if (tail < floor) bad(null, "invalid ZIP end record");
    const count = u16(tail + 10);
    const start = u32(tail + 16);
    if (u16(tail + 4) !== 0 || u16(tail + 6) !== 0 || u16(tail + 8) !== count ||
      start + u32(tail + 12) !== tail) {
      bad(null, "invalid or unsupported ZIP directory (ZIP64 and multi-volume archives are unsupported)");
    }
    if (count > MAX_ZIP_ENTRIES) bad(null, "ZIP exceeds " + MAX_ZIP_ENTRIES + " entries");
    const entries = new Map();
    let inflated = 0;
    let position = start;
    for (let index = 0; index < count; index++) {
      if (position + 46 > tail || !signature(position, 0x02014b50)) {
        bad(null, "invalid ZIP directory entry");
      }
      const version = u16(position + 6);
      const flags = u16(position + 8);
      const method = u16(position + 10);
      const crc = u32(position + 16);
      const packed = u32(position + 20);
      const size = u32(position + 24);
      const nameLength = u16(position + 28);
      const next = position + 46 + nameLength + u16(position + 30) + u16(position + 32);
      const local = u32(position + 42);
      if (next > tail || !nameLength) bad(null, "invalid ZIP member name or length");
      const path = decode(bytes.subarray(position + 46, position + 46 + nameLength), filename, null);
      const pathParts = path.replace(/\/$/, "").split("/");
      if (/[\x00-\x1f\\]/.test(path) || pathParts.some((part) => !part || part === "." || part === "..")) {
        bad(null, "invalid ZIP member path");
      }
      if (entries.has(path)) bad(path, "duplicate ZIP member");
      if (version >= 45 || u16(position + 34) !== 0 || (flags & ~0x080e) !== 0 ||
          (method !== 0 && method !== 8)) {
        bad(path, "unsupported ZIP entry (use unencrypted stored or deflated files)");
      }
      checkExtraFields(position + 46 + nameLength, u16(position + 30), path);
      position = next;
      inflated += size;
      if (inflated > MAX_INFLATED) bad(path, "inflated archive exceeds 32 MiB");
      if (local + 30 > start || !signature(local, 0x04034b50) ||
        u16(local + 6) !== flags || u16(local + 8) !== method || u16(local + 26) !== nameLength ||
        ((flags & 8) === 0 &&
          (u32(local + 14) !== crc || u32(local + 18) !== packed || u32(local + 22) !== size))) {
        bad(path, "ZIP local header does not match the directory");
      }
      const data = local + 30 + nameLength + u16(local + 28);
      if (data + packed > start || (method === 0 && size !== packed) ||
        path !== decode(bytes.subarray(local + 30, local + 30 + nameLength), filename, path)) {
        bad(path, "invalid ZIP member length or name");
      }
      checkExtraFields(local + 30 + nameLength, u16(local + 28), path);
      entries.set(path, { local, data, packed, size, crc, method });
    }
    if (position !== tail) bad(null, "invalid ZIP directory length");
    let end = 0;
    for (const entry of Array.from(entries.values()).sort((a, b) => a.local - b.local)) {
      if (entry.local < end) bad(null, "ZIP member byte ranges overlap");
      end = entry.data + entry.packed;
    }

    return {
      names: Array.from(entries.keys()),
      async text(path) {
        const entry = entries.get(path);
        if (!entry) bad(path, "missing ZIP member");
        const compressed = bytes.subarray(entry.data, entry.data + entry.packed);
        const content = entry.method === 0
          ? compressed
          : await inflate(compressed, entry.size, filename, path);
        if (crc32(content) !== entry.crc) bad(path, "ZIP checksum mismatch");
        return decodeMember(content, filename, path);
      },
    };
  }

  async function inflate(compressed, size, filename, member) {
    let decompressor;
    try {
      decompressor = new DecompressionStream("deflate-raw");
    } catch {
      fail(filename, member, "ZIP decompression needs Chrome/Edge 103+, Firefox 113+, or Safari 16.4+");
    }
    // Limit each input chunk before it enters the native transform. Counting only
    // the output after supplying an entire archive would allow a large allocation.
    let offset = 0;
    const source = new ReadableStream({
      pull(controller) {
        if (offset === compressed.length) {
          controller.close();
          return;
        }
        const next = Math.min(offset + 4096, compressed.length);
        controller.enqueue(compressed.subarray(offset, next));
        offset = next;
      },
    }, { highWaterMark: 0 });
    const reader = source.pipeThrough(decompressor).getReader();
    const output = new Uint8Array(size);
    let length = 0;
    try {
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        if (length + value.length > size) {
          await reader.cancel().catch(() => {});
          fail(filename, member, "inflated member exceeds its declared size");
        }
        output.set(value, length);
        length += value.length;
      }
    } catch (error) {
      if (error.name === "SurveyDeltaImportError") throw error;
      fail(filename, member, "invalid deflated ZIP member");
    } finally {
      reader.releaseLock();
    }
    if (length !== size) fail(filename, member, "inflated member has the wrong size");
    return output;
  }

  function* csvRows(source, filename, member, maxColumns) {
    let index = 0;
    let line = 1;
    while (index < source.length) {
      const startLine = line;
      const fields = [];
      const bad = (message) => fail(filename, cellLocation(member, startLine, fields.length), message);
      if (source[index] !== "\n" && source[index] !== "\r") {
        for (;;) {
          if (fields.length === maxColumns) bad("unexpected column");
          let value;
          if (source[index] === '"') {
            const start = ++index;
            let escaped = false;
            for (;;) {
              const quote = source.indexOf('"', index);
              if (quote < 0) bad("unterminated CSV quote");
              index = quote + 1;
              if (source[index] !== '"') break;
              escaped = true;
              index++;
            }
            const field = source.slice(start, index - 1);
            const newlines = /\r\n|[\r\n]/g;
            while (newlines.exec(field)) line++;
            value = escaped ? field.replace(/""/g, '"') : field;
            if (index < source.length && ![",", "\r", "\n"].includes(source[index])) {
              bad("unexpected text after closing CSV quote");
            }
          } else {
            const start = index;
            while (index < source.length && ![",", "\r", "\n"].includes(source[index])) index++;
            value = source.slice(start, index);
          }
          fields.push(value);
          if (source[index] !== ",") break;
          index++;
        }
      }
      yield { row: startLine, fields };
      if (source[index] === "\r" && source[index + 1] === "\n") index++;
      if (index < source.length) {
        index++;
        line++;
      }
    }
  }

  function csvOnly(archive, filename) {
    for (const name of archive.names) {
      if (name !== CSV_MEMBERS.questions && name !== CSV_MEMBERS.options) {
        fail(filename, name, "unexpected CSV ZIP member");
      }
    }
    for (const member of Object.values(CSV_MEMBERS)) {
      if (!archive.names.includes(member)) fail(filename, member, "missing required CSV ZIP member");
    }
  }

  function validateHeaders(filename, member, row, headers, kind) {
    const seen = new Set();
    const bad = (col, message) => fail(filename, cellLocation(member, row, col), message);
    headers.forEach((header, col) => {
      validateText(header, (message) => bad(col, "header " + message));
      if (kind === "csv" && header.startsWith("=")) bad(col, "header contains a formula");
      if (seen.has(header)) bad(col, "duplicate header " + JSON.stringify(header));
      seen.add(header);
    });
    if (headers.length === 0) bad(0, "missing header");
  }

  async function readCSV(archive, filename, mapping, preview = false) {
    csvOnly(archive, filename);
    if (mapping !== undefined && (!isObject(mapping) ||
        !TABLES.every((name) => own(mapping, name)) || Object.keys(mapping).length !== 2)) {
      fail(filename, null, "CSV mapping must contain questions and options objects");
    }
    const headerSets = {};
    const result = resultBuilder(filename);
    for (const table of TABLES) {
      const member = CSV_MEMBERS[table];
      const maxColumns = table === "questions" ? EXTENDED.length : OPTION.length;
      const rows = csvRows(await archive.text(member), filename, member, maxColumns);
      const header = rows.next().value ?? { row: 1, fields: [] };
      if (preview) {
        validateHeaders(filename, member, header.row, header.fields, "csv");
        headerSets[table] = header.fields;
        continue;
      }
      const reader = tableReader(filename, member, table, "csv", result, mapping?.[table]);
      reader.headers(header.row, header.fields);
      for (const { row, fields } of rows) {
        if (fields.length === 0) continue;
        if (fields.length < reader.width()) {
          fail(filename, cellLocation(member, row, fields.length), "incomplete CSV record");
        }
        reader.row(row, new Map(fields.map((value, index) => [index, { value }])));
      }
    }
    return preview ? headerSets : result.schema;
  }

  const SPREADSHEET_NS = [
    "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "http://purl.oclc.org/ooxml/spreadsheetml/main",
  ];
  const OFFICE_REL_NS = [
    "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "http://purl.oclc.org/ooxml/officeDocument/relationships",
  ];
  const CONTENT_NS = "http://schemas.openxmlformats.org/package/2006/content-types";
  const PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships";
  const XML_NS = "http://www.w3.org/XML/1998/namespace";
  const WORKBOOK_CONTENT = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml";
  const ENTITIES = new Map([["&amp;", "&"], ["&lt;", "<"], ["&gt;", ">"], ["&quot;", '"'], ["&apos;", "'"]]);
  const XML_FORBIDDEN = /[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]/u;

  function xmlValue(raw, bad) {
    if (!raw.includes("&")) return raw;
    return raw.replace(/&(?:#(?:[0-9]+|x[0-9a-fA-F]+)|amp|lt|gt|quot|apos);|&/g, (entity) => {
      if (ENTITIES.has(entity)) return ENTITIES.get(entity);
      if (entity === "&") bad("invalid XML entity");
      const value = entity[2] === "x"
        ? Number.parseInt(entity.slice(3, -1), 16)
        : Number(entity.slice(2, -1));
      if (value > 0x10ffff || (value >= 0xd800 && value <= 0xdfff)) bad("invalid XML character reference");
      const character = String.fromCodePoint(value);
      if (XML_FORBIDDEN.test(character)) bad("invalid XML character reference");
      return character;
    });
  }

  // OOXML uses a narrow XML profile. Visit elements in document order without
  // building a worksheet DOM or trusting its declared row/column dimensions.
  function walkXML(source, filename, member, visit) {
    const bad = (message) => fail(filename, member, message);
    if (XML_FORBIDDEN.test(source)) bad("invalid XML character");
    const xml = source.includes("\r") ? source.replace(/\r\n?/g, "\n") : source;
    const spaces = /[\t\n ]*/y;
    const name = /[A-Za-z_][A-Za-z0-9_.-]*(?::[A-Za-z_][A-Za-z0-9_.-]*)?/y;
    const stack = [];
    const initialNamespaces = Object.assign(Object.create(null), { xml: XML_NS });
    let position = 0;
    let rootSeen = false;

    const skip = () => {
      spaces.lastIndex = position;
      spaces.exec(xml);
      position = spaces.lastIndex;
    };
    const tagName = () => {
      name.lastIndex = position;
      const match = name.exec(xml);
      if (!match) bad("invalid XML name");
      position = name.lastIndex;
      return match[0];
    };
    const namespaceName = (full, namespaces, attribute) => {
      const colon = full.indexOf(":");
      const prefix = colon < 0 ? "" : full.slice(0, colon);
      const local = colon < 0 ? full : full.slice(colon + 1);
      const uri = (attribute && !prefix) ? "" : (namespaces[prefix] || "");
      if (prefix && !uri) bad("unbound XML namespace prefix");
      return { local, uri };
    };

    while (position < xml.length) {
      if (xml[position] !== "<") {
        const next = xml.indexOf("<", position);
        const text = xml.slice(position, next < 0 ? xml.length : next);
        if (text.includes("]]>")) bad("invalid XML text");
        if (!stack.length && /[^\t\n ]/.test(text)) bad("unexpected XML text outside the root");
        if (stack.length) visit.text?.(stack, xmlValue(text, bad));
        position = next < 0 ? xml.length : next;
        continue;
      }
      if (xml.startsWith("<!--", position) || xml.startsWith("<?", position) ||
          xml.startsWith("<![CDATA[", position)) {
        const comment = xml.startsWith("<!--", position);
        const processing = xml.startsWith("<?", position);
        const start = position + (comment ? 4 : processing ? 2 : 9);
        const marker = comment ? "-->" : processing ? "?>" : "]]>";
        const end = xml.indexOf(marker, start);
        if (end < 0) bad("unterminated XML markup");
        if (comment && xml.slice(start, end).includes("--")) bad("invalid XML comment");
        if (!comment && !processing) {
          if (!stack.length) bad("XML CDATA outside the root");
          visit.text?.(stack, xml.slice(start, end));
        }
        position = end + marker.length;
        continue;
      }
      if (xml.startsWith("<!", position)) bad("XML declarations such as DOCTYPE are unsupported");
      position++;
      if (xml[position] === "/") {
        position++;
        const closing = tagName();
        skip();
        if (xml[position++] !== ">" || stack.at(-1)?.full !== closing) bad("unbalanced XML tags");
        visit.close?.(stack);
        stack.pop();
        continue;
      }

      if (!stack.length) {
        if (rootSeen) bad("XML has more than one root");
        rootSeen = true;
      }
      if (stack.length >= 64) bad("XML nesting exceeds 64 levels");
      const full = tagName();
      const rawAttributes = new Map();
      let empty = false;
      for (;;) {
        const prior = position;
        skip();
        if (xml[position] === ">") {
          position++;
          break;
        }
        if (xml.startsWith("/>", position)) {
          position += 2;
          empty = true;
          break;
        }
        if (rawAttributes.size >= 128 || position === prior) bad("invalid XML attributes");
        const attribute = tagName();
        if (rawAttributes.has(attribute)) bad("duplicate XML attribute");
        skip();
        if (xml[position++] !== "=") bad("expected XML attribute value");
        skip();
        const quote = xml[position++];
        if (quote !== '"' && quote !== "'") bad("expected a quoted XML attribute");
        const end = xml.indexOf(quote, position);
        if (end < 0) bad("unterminated XML attribute");
        const value = xml.slice(position, end);
        if (value.includes("<")) bad("invalid XML attribute");
        rawAttributes.set(attribute, xmlValue(value.replace(/[\t\n]/g, " "), bad));
        position = end + 1;
      }

      const inherited = stack.at(-1)?.namespaces ?? initialNamespaces;
      let namespaces = inherited;
      for (const [key, value] of rawAttributes) {
        if (key !== "xmlns" && !key.startsWith("xmlns:")) continue;
        if (namespaces === inherited) namespaces = Object.create(inherited);
        const prefix = key === "xmlns" ? "" : key.slice(6);
        if (prefix === "xmlns" || (prefix === "xml" && value !== XML_NS)) bad("invalid XML namespace");
        namespaces[prefix] = value;
      }
      const attrs = new Map();
      for (const [key, value] of rawAttributes) {
        if (key === "xmlns" || key.startsWith("xmlns:")) continue;
        const { local, uri } = namespaceName(key, namespaces, true);
        const resolved = uri ? uri + " " + local : local;
        if (attrs.has(resolved)) bad("duplicate XML attribute");
        attrs.set(resolved, value);
      }
      stack.push({ full, ...namespaceName(full, namespaces, false), namespaces, attrs });
      visit.open?.(stack, attrs);
      if (empty) {
        visit.close?.(stack);
        stack.pop();
      }
    }
    if (stack.length || !rootSeen) bad("incomplete XML document");
  }

  function xmlPath(stack, namespace, ...names) {
    return stack.length === names.length && names.every((name, index) =>
      stack[index].local === name && stack[index].uri === namespace);
  }

  function spreadsheetPath(stack, ...names) {
    return SPREADSHEET_NS.includes(stack[0].uri) && xmlPath(stack, stack[0].uri, ...names);
  }

  function relationPath(filename, member, workbook, target) {
    if (!target || /[\x00-\x20\\#?:%]/.test(target)) fail(filename, member, "invalid workbook part path");
    const base = target.startsWith("/") ? [] : workbook.split("/").slice(0, -1);
    for (const segment of target.replace(/^\//, "").split("/")) {
      if (!segment || segment === "." || (segment === ".." && !base.length)) {
        fail(filename, member, "invalid workbook part path");
      }
      if (segment === "..") base.pop();
      else base.push(segment);
    }
    return base.join("/");
  }

  async function workbookLayout(archive, filename) {
    const manifest = "[Content_Types].xml";
    let workbook;
    walkXML(await archive.text(manifest), filename, manifest, {
      open(stack, attrs) {
        if (!xmlPath(stack, CONTENT_NS, "Types", "Override") ||
            attrs.get("ContentType") !== WORKBOOK_CONTENT) return;
        const part = attrs.get("PartName");
        if (workbook || !part?.startsWith("/")) fail(filename, manifest, "invalid workbook part declaration");
        workbook = relationPath(filename, manifest, "", part);
      },
    });
    if (!workbook) fail(filename, manifest, "missing native XLSX workbook part");

    // Catalog comes before relationships, shared strings, or any sheet content.
    const ids = new Map();
    walkXML(await archive.text(workbook), filename, workbook, {
      open(stack, attrs) {
        if (!spreadsheetPath(stack, "workbook", "sheets", "sheet")) return;
        const sheet = attrs.get("name") ?? "(unnamed worksheet)";
        const location = cellLocation(sheet, 1, 0);
        if (!own(SHEETS, sheet)) fail(filename, location, "unexpected worksheet");
        if (ids.has(sheet)) fail(filename, location, "duplicate worksheet");
        const id = OFFICE_REL_NS.map((uri) => attrs.get(uri + " id")).find(Boolean);
        if (!id) fail(filename, location, "missing worksheet relationship");
        ids.set(sheet, id);
      },
    });
    for (const sheet of Object.keys(SHEETS)) {
      if (!ids.has(sheet)) fail(filename, cellLocation(sheet, 1, 0), "missing required worksheet");
    }

    const slash = workbook.lastIndexOf("/") + 1;
    const member = workbook.slice(0, slash) + "_rels/" + workbook.slice(slash) + ".rels";
    const relationships = new Map();
    let shared;
    walkXML(await archive.text(member), filename, member, {
      open(stack, attrs) {
        if (!xmlPath(stack, PACKAGE_REL_NS, "Relationships", "Relationship")) return;
        const id = attrs.get("Id");
        if (!id || relationships.has(id)) fail(filename, member, "invalid or duplicate relationship");
        const kind = attrs.get("Type") ?? "";
        const external = (attrs.get("TargetMode") ?? "Internal") !== "Internal";
        const target = attrs.get("Target");
        relationships.set(id, { kind, external, target });
        if (!OFFICE_REL_NS.some((uri) => kind === uri + "/sharedStrings")) return;
        if (shared || external) fail(filename, member, "invalid shared strings relationship");
        shared = relationPath(filename, member, workbook, target);
      },
    });
    const paths = {};
    for (const [sheet, id] of ids) {
      const relationship = relationships.get(id);
      if (!relationship || relationship.external ||
          !OFFICE_REL_NS.some((uri) => relationship.kind === uri + "/worksheet")) {
        fail(filename, cellLocation(sheet, 1, 0), "invalid worksheet relationship");
      }
      paths[sheet] = relationPath(filename, member, workbook, relationship.target);
    }
    if (paths.Questions === paths.Options || Object.values(paths).includes(shared)) {
      fail(filename, member, "definition worksheets must be separate XML parts");
    }
    return { paths, shared };
  }

  function sharedStrings(source, filename, member) {
    const values = [];
    let text = "";
    let sst = false;
    walkXML(source, filename, member, {
      open(stack) {
        if (spreadsheetPath(stack, "sst")) sst = true;
        if (spreadsheetPath(stack, "sst", "si")) text = "";
      },
      text(stack, value) {
        if (spreadsheetPath(stack, "sst", "si", "t") || spreadsheetPath(stack, "sst", "si", "r", "t")) {
          text += value;
        }
      },
      close(stack) {
        if (!spreadsheetPath(stack, "sst", "si")) return;
        const max = (RECORD_LIMITS.questions + 1) * EXTENDED.length +
          (RECORD_LIMITS.options + 1) * OPTION.length;
        if (values.length === max) fail(filename, member, "too many shared XLSX strings");
        // A single pass decodes escaped UTF-16 units while leaving the literal
        // escape written as _x005F_xHHHH_ intact.
        values.push(text.replace(/_x([0-9a-fA-F]{4})_/g, (_, hex) =>
          String.fromCharCode(Number.parseInt(hex, 16))));
      },
    });
    if (!sst) fail(filename, member, "expected an XLSX shared strings table");
    return values;
  }

  const INVALID_CELL = Symbol("invalid typed XLSX cell");

  function worksheet(source, filename, sheet, table, strings, result) {
    const reader = tableReader(filename, sheet, table, "xlsx", result);
    const rowPath = ["worksheet", "sheetData", "row"];
    const cellPath = [...rowPath, "c"];
    const integer = /^[0-9]+$/;
    let dataSeen = false;
    let header = false;
    let row = 0;
    let column = -1;
    let cells;
    let cell;
    const bad = (message, targetColumn = Math.max(0, column)) =>
      fail(filename, cellLocation(sheet, row || 1, targetColumn), message);
    const cellReference = /^([A-Z]{1,3})([1-9][0-9]{0,6})$/;

    function readCell() {
      if (cell.type === "inlineStr") return cell.inline;
      if (cell.raw === null || cell.raw === "") return undefined;
      if (cell.type === "s") {
        const index = Number(cell.raw);
        if (!integer.test(cell.raw) || !Number.isSafeInteger(index) || index >= strings.length) {
          bad("invalid XLSX shared string reference");
        }
        return strings[index];
      }
      if (cell.type === "str") return cell.raw;
      if (cell.type === "b" && (cell.raw === "0" || cell.raw === "1")) return cell.raw === "1";
      return INVALID_CELL;
    }

    walkXML(source, filename, sheet, {
      open(stack, attrs) {
        if (spreadsheetPath(stack, "worksheet", "sheetData")) {
          if (dataSeen) bad("duplicate worksheet data");
          dataSeen = true;
        } else if (spreadsheetPath(stack, ...rowPath)) {
          const reference = attrs.get("r");
          const next = reference === undefined ? row + 1 : Number(reference);
          if ((reference !== undefined && !integer.test(reference)) || next <= row || next > 1048576) {
            bad("invalid or out-of-order XLSX row", 0);
          }
          row = next;
          column = -1;
          cells = new Map();
        } else if (spreadsheetPath(stack, ...cellPath)) {
          const reference = attrs.get("r");
          let next = column + 1;
          if (reference !== undefined) {
            const match = cellReference.exec(reference);
            if (!match || Number(match[2]) !== row) bad("invalid XLSX cell reference");
            next = 0;
            for (const character of match[1]) next = next * 26 + character.charCodeAt(0) - 64;
            next--;
          }
          if (next <= column || next >= 16384) bad("invalid or out-of-order XLSX cell", next);
          column = next;
          cell = { type: attrs.get("t") ?? "n", formula: false, inline: "", raw: null };
        } else if (spreadsheetPath(stack, ...cellPath, "f")) {
          cell.formula = true;
        } else if (spreadsheetPath(stack, ...cellPath, "v")) {
          if (cell.raw !== null) bad("duplicate XLSX cell value");
          cell.raw = "";
        }
      },
      text(stack, text) {
        if (spreadsheetPath(stack, ...cellPath, "v")) {
          cell.raw += text;
        } else if (spreadsheetPath(stack, ...cellPath, "is", "t") ||
            spreadsheetPath(stack, ...cellPath, "is", "r", "t")) {
          cell.inline += text;
        }
      },
      close(stack) {
        if (spreadsheetPath(stack, ...cellPath)) {
          const value = cell.formula ? undefined : readCell();
          if ((value !== undefined && value !== "") || cell.formula) {
            cells.set(column, { value, formula: cell.formula });
          }
          cell = undefined;
        } else if (spreadsheetPath(stack, ...rowPath)) {
          if (row === 1) {
            const max = table === "questions" ? EXTENDED.length : OPTION.length;
            let width = 0;
            for (const [index, value] of cells) {
              if (index >= max) bad("unexpected column", index);
              if (value.formula) bad("header contains a formula", index);
              width = index + 1;
            }
            reader.headers(row, Array.from({ length: width }, (_, index) => cells.get(index)?.value));
            header = true;
          } else {
            if (!header) fail(filename, cellLocation(sheet, 1, 0), "missing header");
            if (cells.size > 0) reader.row(row, cells);
          }
          cells = undefined;
        }
      },
    });
    if (!header) fail(filename, cellLocation(sheet, 1, 0), "missing header");
  }

  async function readXLSX(archive, filename) {
    const { paths, shared } = await workbookLayout(archive, filename);
    const strings = shared ? sharedStrings(await archive.text(shared), filename, shared) : [];
    const result = resultBuilder(filename);
    for (const [sheet, table] of Object.entries(SHEETS)) {
      worksheet(await archive.text(paths[sheet]), filename, sheet, table, strings, result);
    }
    return result.schema;
  }

  async function input(file, accepted) {
    const filename = file?.name ?? "(unnamed file)";
    const ext = filename.toLowerCase().match(/\.[^.]+$/)?.[0];
    if (!accepted.includes(ext)) fail(filename, null, "expected " + accepted.join(", "));
    if (!Number.isSafeInteger(file?.size) || file.size > MAX_INPUT) {
      fail(filename, null, "input exceeds 8 MiB");
    }
    let buffer;
    try {
      buffer = await file.arrayBuffer();
    } catch {
      fail(filename, null, "could not read the selected file");
    }
    if (buffer.byteLength !== file.size) fail(filename, null, "file size changed while reading");
    return { filename, ext, buffer };
  }

  async function read(file, mapping) {
    const { filename, ext, buffer } = await input(file, [".xlsx", ".zip", ".json"]);
    if (mapping !== undefined && ext !== ".zip") fail(filename, null, "mapping requires a CSV ZIP bundle");
    if (ext === ".json") return readJSON(decode(new Uint8Array(buffer), filename, null), filename);
    if (ext === ".xlsx") return readXLSX(zipDirectory(buffer, filename, decodeXML), filename);
    return readCSV(zipDirectory(buffer, filename), filename, mapping);
  }

  async function previewHeaders(file) {
    const { filename, buffer } = await input(file, [".zip"]);
    return readCSV(zipDirectory(buffer, filename), filename, undefined, true);
  }

  scope.SurveyDeltaImport = Object.freeze({
    read, previewHeaders, maxSourceBytes: MAX_INPUT, install: installSurveyDeltaImport,
  });
})(globalThis);
