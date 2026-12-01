"""下拉選單填空題 (dropdown_fillblank): read the stored `question_data` in one place (ADR 0014).

A question is a program in rows, as a Parsons question (ADR 0013). A row is an indent level and parts.
A part is fixed text or a Slot. Each Slot has its own options; the student picks one option in each Slot.

    {"lines": [{"indent": 0, "parts": ["x = ", {"slot": "1"}, "(input())"]}],
     "slots": {"1": {"answer": "int", "options": ["int", "str", "list"]}}}

The old shape (`fillblank_text`, `blanks`) is not read and not converted.
"""

DISABLED = '此題格式已停用，請重新出題'
INVALID = '下拉選單填空題的資料不完整，請檢查每一個空格'
MAX_INDENT = 10


def data_error(data):
    """A message when the data is not a usable question, else None."""
    if not isinstance(data, dict) or 'lines' not in data:
        return DISABLED
    lines, slots = data.get('lines'), data.get('slots')
    if not isinstance(lines, list) or not isinstance(slots, dict):
        return INVALID
    seen = []
    for row in lines:
        if not isinstance(row, dict) or not isinstance(row.get('parts'), list):
            return INVALID
        indent = row.get('indent')
        if type(indent) is not int or not 0 <= indent <= MAX_INDENT:
            return INVALID
        for part in row['parts']:
            if isinstance(part, dict) and isinstance(part.get('slot'), str):
                seen.append(part['slot'])
            elif not isinstance(part, str):
                return INVALID
    if not seen or len(seen) != len(set(seen)) or set(seen) != set(slots):
        return INVALID
    return None if all(_good_slot(item) for item in slots.values()) else INVALID


def _good_slot(item):
    if not isinstance(item, dict):
        return False
    answer, options = item.get('answer'), item.get('options')
    if not isinstance(options, list) or len(options) < 2 or len(set(map(str, options))) != len(options):
        return False
    if not all(isinstance(option, str) and option.strip() for option in options):
        return False
    return isinstance(answer, str) and answer in options


def is_legacy(data):
    """True when the question cannot be used: the old shape, or data that does not read.

    Pages show DISABLED for such a question, and it scores 0. Nothing deletes it.
    """
    return data_error(data) is not None


def take_view(data):
    """What the take page may have: the rows and the options of each Slot, not the answer. None for a legacy question.

    The options are in text order, so their order does not tell the answer.
    """
    if is_legacy(data):
        return None
    return {
        'lines': data['lines'],
        'slots': {slot: {'options': sorted(item['options'])} for slot, item in data['slots'].items()},
    }


def answers(data):
    """{slot: answer text}."""
    return {slot: item['answer'] for slot, item in data['slots'].items()}


def given_slots(user_answer):
    """{slot: option text} of a hand-in {"slot_answers": {slot: text}}. A value that is not text is left out."""
    if not isinstance(user_answer, dict) or not isinstance(user_answer.get('slot_answers'), dict):
        return {}
    return {str(slot): text for slot, text in user_answer['slot_answers'].items() if isinstance(text, str)}


def is_correct(data, user_answer):
    """All or nothing: every Slot holds its answer. A missing or unknown value is wrong."""
    if is_legacy(data):
        return False
    given = given_slots(user_answer)
    return all(given.get(slot) == answer for slot, answer in answers(data).items())


def slots(data):
    """The Slot names in program order."""
    return [part['slot'] for row in data['lines'] for part in row['parts'] if isinstance(part, dict)]


def program(data, filled):
    """The rows to show, with `filled` {slot: option text} in the Slots (templates/_parsons.html prints them).

    Each row has its line number. A Slot part has the text and a state: ok, bad or empty.
    """
    right = answers(data)
    result = []
    for number, row in enumerate(data['lines'], 1):
        parts = []
        for part in row['parts']:
            if isinstance(part, dict):
                text = filled.get(part['slot'])
                state = 'empty' if text is None else 'ok' if text == right[part['slot']] else 'bad'
                parts.append({'slot': part['slot'], 'text': text or '', 'state': state})
            else:
                parts.append({'text': part})
        result.append({'indent': row['indent'], 'numbers': str(number), 'parts': parts, 'inline': len(parts) > 1})
    return result


def plain(data):
    """The program as text, for print. The n-th Slot is ___n___."""
    numbers = {slot: n for n, slot in enumerate(slots(data), 1)}
    return '\n'.join('    ' * row['indent'] + ''.join(
        f'___{numbers[part["slot"]]}___' if isinstance(part, dict) else part for part in row['parts'])
        for row in data['lines'])


def print_slots(data):
    """For print: each Slot in program order with its number, its options in text order, and its answer."""
    return [{'number': n, 'options': sorted(data['slots'][slot]['options']), 'answer': data['slots'][slot]['answer']}
            for n, slot in enumerate(slots(data), 1)]


def editor_view(data):
    """What the question editor loads: the rows and the Slots with their answers. None for a legacy question."""
    if is_legacy(data):
        return None
    return {'lines': data['lines'], 'slots': data['slots']}
