"""Compare exact question identifiers, option codes, labels and wording."""

from collections import defaultdict


DECISIONS = ("direct_merge", "manual_review", "blocked")
RULES = {
    "question_added": "direct_merge",
    "question_removed": "blocked",
    "type_changed": "blocked",
    "wording_changed": "manual_review",
    "option_added": "direct_merge",
    "option_removed": "blocked",
    "option_reordered": "direct_merge",
    "code_label_changed": "blocked",
    "label_recoded": "blocked",
    "label_recode_ambiguous": "manual_review",
}


def _change(qid, kind, before, after, **detail):
    return {"question_id": qid, "kind": kind, "decision": RULES[kind],
            "before": before, "after": after, **detail}


def _codes_by_label(options):
    groups = defaultdict(list)
    for code, label in options.items():
        groups[label].append(code)
    return groups


def _option_changes(qid, old, new):
    for code, label in old.items():
        if code not in new:
            yield _change(qid, "option_removed", label, None, code=code)
        elif label != new[code]:
            yield _change(qid, "code_label_changed", label, new[code], code=code)
    for code, label in new.items():
        if code not in old:
            yield _change(qid, "option_added", None, label, code=code)

    # Compare exact labels independently of code reuse, so swaps are visible.
    old_labels, new_labels = _codes_by_label(old), _codes_by_label(new)
    for label, old_codes in old_labels.items():
        new_codes = new_labels.get(label, [])
        lost = set(old_codes).difference(new_codes)
        gained = set(new_codes).difference(old_codes)
        if lost and gained:
            if len(old_codes) == len(new_codes) == 1:
                yield _change(qid, "label_recoded", old_codes[0], new_codes[0], label=label)
            else:
                yield _change(qid, "label_recode_ambiguous", old_codes, new_codes, label=label)

    before = [code for code in old if code in new]
    after = [code for code in new if code in old]
    if before != after:
        yield _change(qid, "option_reordered", before, after)


def compare(old, new):
    """Return a deterministic definition-only change report without rewriting input."""
    changes = []
    for qid, previous in old.items():
        if qid not in new:
            changes.append(_change(qid, "question_removed", previous, None))
            continue
        current = new[qid]
        for field, kind in (("type", "type_changed"), ("wording", "wording_changed")):
            if previous[field] != current[field]:
                changes.append(_change(qid, kind, previous[field], current[field]))
        changes.extend(_option_changes(qid, previous["options"], current["options"]))

    for qid, added in new.items():
        if qid not in old:
            changes.append(_change(qid, "question_added", None, added))

    highest = max((DECISIONS.index(item["decision"]) for item in changes), default=0)
    return {"schema_version": 1, "decision": DECISIONS[highest], "changes": changes}
