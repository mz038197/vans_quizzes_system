"""Program rows: the part that Parsons questions and 下拉選單填空題 share (ADR 0013, ADR 0014).

A program is a list of rows. A row is {"indent": N, "parts": [text | {"slot": name}]}.
This module knows only the rows. parsons.py and dropdown_fill.py each read their own stored data.
"""

MAX_INDENT = 10


def slot_names(lines):
    """The Slot names in program order."""
    return [part['slot'] for row in lines for part in row['parts'] if isinstance(part, dict)]


def rows_ok(lines, names, strict=False):
    """True when `lines` is rows of text and Slot parts, with each name of `names` in exactly one Slot.

    strict: an indent is 0 to MAX_INDENT, and a row or a Slot part has no other keys.
    """
    if not isinstance(lines, list):
        return False
    seen = []
    for row in lines:
        if not isinstance(row, dict) or not isinstance(row.get('indent'), int) or not isinstance(row.get('parts'), list):
            return False
        if strict and (type(row['indent']) is not int or not 0 <= row['indent'] <= MAX_INDENT
                       or set(row) != {'indent', 'parts'}):
            return False
        for part in row['parts']:
            if isinstance(part, dict):
                if not isinstance(part.get('slot'), str) or (strict and set(part) != {'slot'}):
                    return False
                seen.append(part['slot'])
            elif not isinstance(part, str):
                return False
    return bool(seen) and len(seen) == len(set(seen)) and set(seen) == set(names)


def program(lines, fill):
    """The rows to show (templates/_parsons.html prints them). `fill(slot)` gives (text or None, is right).

    Each row has its line numbers. A Slot part has the text and a state: ok, bad or empty.
    """
    result = []
    line = 1
    for row in lines:
        parts = []
        height = 1
        for part in row['parts']:
            if isinstance(part, dict):
                text, right = fill(part['slot'])
                state = 'empty' if text is None else 'ok' if right else 'bad'
                parts.append({'slot': part['slot'], 'text': text or '', 'state': state})
            else:
                text = part
                parts.append({'text': part})
            height = max(height, len((text or '').split('\n')))
        result.append({
            'indent': min(MAX_INDENT, max(0, int(row.get('indent') or 0))),
            'numbers': '\n'.join(str(n) for n in range(line, line + height)),
            'parts': parts,
            'inline': len(row['parts']) > 1,
        })
        line += height
    return result
