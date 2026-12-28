"""Compare validated definitions by literal question IDs and option codes."""

from collections import defaultdict


DECISIONS = ("direct_merge", "manual_review", "blocked")
SEVERITIES = ("compatible", "review", "unsafe")
REPORT_EXPLANATIONS = (
    "The detected changes preserve the existing question IDs, types, requirements, and codes.",
    "Confirm the flagged definition changes before combining survey versions.",
    "The definitions contain destructive or incompatible changes. Resolve the flagged changes before migrating.",
)
RULES = {
    "question_added": (
        "compatible", "The added question is optional.",
    ),
    "question_removed": (
        "unsafe", "The candidate definition no longer includes this question ID.",
    ),
    "question_moved": (
        "compatible", "The question moved relative to other shared IDs.",
    ),
    "type_changed": (
        "unsafe", "The question type changed. Existing values may be incompatible with the new type.",
    ),
    "wording_changed": (
        "review", "The exact wording changed. Confirm whether the two versions ask the same question.",
    ),
    "required_changed": (
        "review", "The question became optional. Review how missing values should be handled.",
    ),
    "scale_changed": (
        "unsafe", "The scale definition changed. Check the allowed values before migrating.",
    ),
    "metadata_changed": (
        "review", "The metadata changed. Confirm which downstream uses depend on it.",
    ),
    "option_added": (
        "compatible", "A new code was added to the definition.",
    ),
    "option_removed": (
        "unsafe", "The candidate definition no longer includes this code.",
    ),
    "option_reordered": (
        "compatible", "The display order of shared codes changed.",
    ),
    "code_label_changed": (
        "unsafe", "A stored code has different label text. Confirm what the code represents in each version.",
    ),
    "label_recoded": (
        "unsafe", "An exact label appears under a different code. Confirm the intended mapping in the code table.",
    ),
    "label_recode_ambiguous": (
        "review", "An exact label lost and gained codes. Duplicate labels make the intended mapping ambiguous.",
    ),
    "duplicate_label": (
        "review", "More than one code shares this exact label. Review the codes individually.",
    ),
}
REQUIRED_EXPLANATION = "Earlier definitions allowed this question to be absent. The candidate requires a value."


def _change(qid, kind, before, after, *, severity=None, explanation=None, **detail):
    default_severity, default_explanation = RULES[kind]
    severity = severity or default_severity
    return {
        "question_id": qid,
        "kind": kind,
        "decision": DECISIONS[SEVERITIES.index(severity)],
        "severity": severity,
        "explanation": explanation or default_explanation,
        "before": before,
        "after": after,
        **detail,
    }


def _codes_by_label(options):
    groups = defaultdict(list)
    for code, label in options.items():
        groups[label].append(code)
    return groups


def _label_changes(qid, old, new):
    old_labels, new_labels = _codes_by_label(old), _codes_by_label(new)
    # Stable insertion order matches the browser's Set([...oldKeys, ...newKeys])
    # and avoids PYTHONHASHSEED-dependent report ordering.
    for label in dict.fromkeys((*old_labels, *new_labels)):
        old_codes, new_codes = old_labels.get(label, []), new_labels.get(label, [])
        lost = any(new.get(code) != label for code in old_codes)
        gained = any(old.get(code) != label for code in new_codes)
        if lost and gained:
            if len(old_codes) == len(new_codes) == 1:
                yield _change(qid, "label_recoded", old_codes[0], new_codes[0], label=label)
            else:
                yield _change(qid, "label_recode_ambiguous", old_codes, new_codes, label=label)
        if len(old_codes) > 1 or len(new_codes) > 1:
            yield _change(qid, "duplicate_label", old_codes, new_codes, label=label)


def _option_changes(qid, old, new):
    for code, label in old.items():
        if code not in new:
            yield _change(qid, "option_removed", label, None, code=code)
        elif label != new[code]:
            yield _change(qid, "code_label_changed", label, new[code], code=code)
    for code, label in new.items():
        if code not in old:
            yield _change(qid, "option_added", None, label, code=code)

    yield from _label_changes(qid, old, new)
    before = [code for code in old if code in new]
    after = [code for code in new if code in old]
    if before != after:
        yield _change(qid, "option_reordered", before, after)


def _question_changes(qid, previous, current):
    for field in ("type", "wording"):
        if previous[field] != current[field]:
            yield _change(qid, f"{field}_changed", previous[field], current[field])

    before, after = previous.get("required", False), current.get("required", False)
    if before != after:
        if after:
            yield _change(qid, "required_changed", before, after,
                          severity="unsafe", explanation=REQUIRED_EXPLANATION)
        else:
            yield _change(qid, "required_changed", before, after)

    for field, default in (("scale", None), ("metadata", {})):
        before, after = previous.get(field, default), current.get(field, default)
        if before != after:
            yield _change(qid, f"{field}_changed", before, after)


def _snapshot(question):
    result = {"type": question["type"], "wording": question["wording"],
              "options": dict(question["options"])}
    for field in ("required", "scale", "metadata"):
        if question.get(field):
            result[field] = question[field]
    return result


def _code_row(qid, old, new):
    return {
        "question_id": qid,
        "before": [{"code": code, "label": label} for code, label in old.items()],
        "after": [{"code": code, "label": label} for code, label in new.items()],
    }


def compare(old, new):
    """Return a definition-only report in the order of the input question IDs."""
    changes = []
    code_table = []
    new_positions = {
        qid: position
        for position, qid in enumerate((qid for qid in new if qid in old), start=1)
    }
    old_position = 0
    for qid, previous in old.items():
        old_options = previous["options"]
        if qid not in new:
            changes.append(_change(qid, "question_removed", _snapshot(previous), None))
            changes.extend(_label_changes(qid, old_options, {}))
            code_table.append(_code_row(qid, old_options, {}))
            continue
        current = new[qid]
        new_options = current["options"]
        old_position += 1
        if old_position != new_positions[qid]:
            changes.append(_change(qid, "question_moved", old_position, new_positions[qid]))
        changes.extend(_question_changes(qid, previous, current))
        changes.extend(_option_changes(qid, old_options, new_options))
        code_table.append(_code_row(qid, old_options, new_options))

    for qid, added in new.items():
        if qid in old:
            continue
        if added.get("required"):
            changes.append(_change(
                qid, "question_added", None, _snapshot(added), severity="unsafe",
                explanation=REQUIRED_EXPLANATION,
            ))
        else:
            changes.append(_change(qid, "question_added", None, _snapshot(added)))
        changes.extend(_label_changes(qid, {}, added["options"]))
        code_table.append(_code_row(qid, {}, added["options"]))

    highest = max((SEVERITIES.index(item["severity"]) for item in changes), default=0)
    return {
        "schema_version": 1,
        "decision": DECISIONS[highest],
        "severity": SEVERITIES[highest],
        "explanation": REPORT_EXPLANATIONS[highest],
        "changes": changes,
        "code_table": code_table,
    }
