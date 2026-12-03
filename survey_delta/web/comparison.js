/* Compare validated, ordered schema rows by literal ID and code. */
(function installSurveyDeltaCompare(scope) {
  "use strict";

  const decisions = ["direct_merge", "manual_review", "blocked"];
  const severities = ["compatible", "review", "unsafe"];
  const reportExplanations = [
    "The detected changes preserve the existing question IDs, types, requirements, and codes.",
    "Confirm the flagged definition changes before combining survey versions.",
    "The definitions contain destructive or incompatible changes. Resolve the flagged changes before migrating.",
  ];
  const rules = {
    question_added: [
      "compatible", "The added question is optional.",
    ],
    question_removed: [
      "unsafe", "The candidate definition no longer includes this question ID.",
    ],
    question_moved: [
      "compatible", "The question moved relative to other shared IDs.",
    ],
    type_changed: [
      "unsafe", "The question type changed. Existing values may be incompatible with the new type.",
    ],
    wording_changed: [
      "review", "The exact wording changed. Confirm whether the two versions ask the same question.",
    ],
    required_changed: [
      "review", "The question became optional. Review how missing values should be handled.",
    ],
    scale_changed: [
      "unsafe", "The scale definition changed. Check the allowed values before migrating.",
    ],
    metadata_changed: [
      "review", "The metadata changed. Confirm which downstream uses depend on it.",
    ],
    option_added: [
      "compatible", "A new code was added to the definition.",
    ],
    option_removed: [
      "unsafe", "The candidate definition no longer includes this code.",
    ],
    option_reordered: [
      "compatible", "The display order of shared codes changed.",
    ],
    code_label_changed: [
      "unsafe", "A stored code has different label text. Confirm what the code represents in each version.",
    ],
    label_recoded: [
      "unsafe", "An exact label appears under a different code. Confirm the intended mapping in the code table.",
    ],
    label_recode_ambiguous: [
      "review", "An exact label lost and gained codes. Duplicate labels make the intended mapping ambiguous.",
    ],
    duplicate_label: [
      "review", "More than one code shares this exact label. Review the codes individually.",
    ],
  };
  const requiredExplanation = "Earlier definitions allowed this question to be absent. The candidate requires a value.";
  const emptyOptions = new Map();

  function indexDefinition(schema) {
    // Maps preserve insertion order for numeric-looking IDs and codes.
    const indexed = new Map();
    for (const question of schema.questions) {
      indexed.set(question.question_id, { ...question, options: new Map() });
    }
    for (const { question_id, code, label } of schema.options) {
      indexed.get(question_id).options.set(code, label);
    }
    return indexed;
  }

  function change(questionId, kind, before, after, detail = {}) {
    const [defaultSeverity, defaultExplanation] = rules[kind];
    const { severity = defaultSeverity, explanation = defaultExplanation, ...extra } = detail;
    return {
      question_id: questionId,
      kind,
      decision: decisions[severities.indexOf(severity)],
      severity,
      explanation,
      before,
      after,
      ...extra,
    };
  }

  function codesByLabel(options) {
    const groups = new Map();
    for (const [code, label] of options) {
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(code);
    }
    return groups;
  }

  function labelChanges(changes, questionId, old, current) {
    const oldLabels = codesByLabel(old);
    const newLabels = codesByLabel(current);
    const labels = new Set([...oldLabels.keys(), ...newLabels.keys()]);
    for (const label of labels) {
      const before = oldLabels.get(label) ?? [];
      const after = newLabels.get(label) ?? [];
      const lost = before.some((code) => current.get(code) !== label);
      const gained = after.some((code) => old.get(code) !== label);
      if (lost && gained) {
        if (before.length === 1 && after.length === 1) {
          changes.push(change(questionId, "label_recoded", before[0], after[0], { label }));
        } else {
          changes.push(change(questionId, "label_recode_ambiguous", before, after, { label }));
        }
      }
      if (before.length > 1 || after.length > 1) {
        changes.push(change(questionId, "duplicate_label", before, after, { label }));
      }
    }
  }

  function optionChanges(changes, questionId, old, current) {
    for (const [code, label] of old) {
      if (!current.has(code)) {
        changes.push(change(questionId, "option_removed", label, null, { code }));
      } else if (current.get(code) !== label) {
        changes.push(change(questionId, "code_label_changed", label, current.get(code), { code }));
      }
    }
    for (const [code, label] of current) {
      if (!old.has(code)) {
        changes.push(change(questionId, "option_added", null, label, { code }));
      }
    }

    labelChanges(changes, questionId, old, current);
    const before = Array.from(old.keys()).filter((code) => current.has(code));
    const after = Array.from(current.keys()).filter((code) => old.has(code));
    if (before.length !== after.length || before.some((code, index) => code !== after[index])) {
      changes.push(change(questionId, "option_reordered", before, after));
    }
  }

  function sameFields(before, after) {
    if (before === after) return true;
    if (before === null || after === null) return false;
    const keys = Object.keys(before);
    return keys.length === Object.keys(after).length && keys.every(
      (key) => Object.prototype.hasOwnProperty.call(after, key) && before[key] === after[key],
    );
  }

  function questionChanges(changes, questionId, previous, current) {
    for (const field of ["type", "wording"]) {
      if (previous[field] !== current[field]) {
        changes.push(change(questionId, field + "_changed", previous[field], current[field]));
      }
    }
    const requiredBefore = previous.required ?? false;
    const requiredAfter = current.required ?? false;
    if (requiredBefore !== requiredAfter) {
      const detail = requiredAfter ? { severity: "unsafe", explanation: requiredExplanation } : {};
      changes.push(change(questionId, "required_changed", requiredBefore, requiredAfter, detail));
    }
    for (const [field, defaultValue] of [["scale", null], ["metadata", {}]]) {
      const before = previous[field] ?? defaultValue;
      const after = current[field] ?? defaultValue;
      if (!sameFields(before, after)) {
        changes.push(change(questionId, field + "_changed", before, after));
      }
    }
  }

  function snapshot(question) {
    const result = {
      type: question.type,
      wording: question.wording,
      options: Object.fromEntries(question.options),
    };
    if (question.required) result.required = true;
    if (question.scale) result.scale = question.scale;
    if (question.metadata && Object.keys(question.metadata).length) result.metadata = question.metadata;
    return result;
  }

  function codeRow(questionId, old, current) {
    return {
      question_id: questionId,
      before: Array.from(old, ([code, label]) => ({ code, label })),
      after: Array.from(current, ([code, label]) => ({ code, label })),
    };
  }

  function compare(oldSchema, newSchema) {
    const old = indexDefinition(oldSchema);
    const current = indexDefinition(newSchema);
    const changes = [];
    const codeTable = [];
    const newPositions = new Map();
    for (const questionId of current.keys()) {
      if (old.has(questionId)) newPositions.set(questionId, newPositions.size + 1);
    }
    let oldPosition = 0;
    for (const [questionId, previous] of old) {
      if (!current.has(questionId)) {
        changes.push(change(questionId, "question_removed", snapshot(previous), null));
        labelChanges(changes, questionId, previous.options, emptyOptions);
        codeTable.push(codeRow(questionId, previous.options, emptyOptions));
        continue;
      }
      const candidate = current.get(questionId);
      oldPosition += 1;
      if (oldPosition !== newPositions.get(questionId)) {
        changes.push(change(questionId, "question_moved", oldPosition, newPositions.get(questionId)));
      }
      questionChanges(changes, questionId, previous, candidate);
      optionChanges(changes, questionId, previous.options, candidate.options);
      codeTable.push(codeRow(questionId, previous.options, candidate.options));
    }

    for (const [questionId, added] of current) {
      if (old.has(questionId)) continue;
      const detail = added.required ? { severity: "unsafe", explanation: requiredExplanation } : {};
      changes.push(change(questionId, "question_added", null, snapshot(added), detail));
      labelChanges(changes, questionId, emptyOptions, added.options);
      codeTable.push(codeRow(questionId, emptyOptions, added.options));
    }

    let highest = 0;
    for (const item of changes) {
      highest = Math.max(highest, severities.indexOf(item.severity));
    }
    return {
      schema_version: 1,
      decision: decisions[highest],
      severity: severities[highest],
      explanation: reportExplanations[highest],
      changes,
      code_table: codeTable,
    };
  }

  scope.SurveyDeltaCompare = { compare, install: installSurveyDeltaCompare };
})(globalThis);
