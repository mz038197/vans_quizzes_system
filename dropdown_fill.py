"""下拉選單填空題 (dropdown_fillblank): read the stored `question_data` in one place (ADR 0014).

A question is a program in rows, as a Parsons question (ADR 0013, program_rows.py). A row is an indent level and parts.
A part is fixed text or a Slot. Each Slot has its own options; the student picks one option in each Slot.

    {"lines": [{"indent": 0, "parts": ["x = ", {"slot": "1"}, "(input())"]}],
     "slots": {"1": {"answer": "int", "options": ["int", "str", "list"]}}}

The old shape (`fillblank_text`, `blanks`) is not read and not converted.
"""

import program_rows

DISABLED = '此題格式已停用，請重新出題'
INVALID = '下拉選單填空題的資料不完整，請檢查每一個空格'
OLD_KEYS = ('fillblank_text', 'blanks')


def data_error(data):
    """A message when the data is not a usable question, else None. The old shape gets DISABLED."""
    if not isinstance(data, dict) or 'lines' not in data:
        return DISABLED
    slots = data.get('slots')
    if any(key in data for key in OLD_KEYS) or not isinstance(slots, dict):
        return INVALID
    if not program_rows.rows_ok(data['lines'], slots, strict=True):
        return INVALID
    return None if all(_good_slot(item) for item in slots.values()) else INVALID


def _good_slot(item):
    """Two or more options, each one text that is not empty and not the same as another without its outer spaces.

    The answer is one of the options, as it is in the program. Spaces inside an option stay.
    """
    if not isinstance(item, dict) or set(item) != {'answer', 'options'}:
        return False
    answer, options = item['answer'], item['options']
    if not isinstance(options, list) or len(options) < 2 or not all(isinstance(option, str) for option in options):
        return False
    stripped = [option.strip() for option in options]
    if not all(stripped) or len(set(stripped)) != len(stripped):
        return False
    return isinstance(answer, str) and answer in options


def is_disabled(data):
    """True when pages cannot use the question: the old shape, or data that does not read.

    Pages show DISABLED for such a question, and it scores 0. Nothing deletes it.
    """
    return data_error(data) is not None


def take_view(data):
    """What the take page may have: the rows and the options of each Slot, not the answer. None when disabled.

    The rows are built again from text and {'slot': name} only, so no other stored key reaches the page.
    The options are in text order, so their order does not tell the answer.
    """
    if is_disabled(data):
        return None
    return {
        'lines': [{'indent': row['indent'],
                   'parts': [part if isinstance(part, str) else {'slot': part['slot']} for part in row['parts']]}
                  for row in data['lines']],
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
    if is_disabled(data):
        return False
    given = given_slots(user_answer)
    return all(given.get(slot) == answer for slot, answer in answers(data).items())


def slots(data):
    """The Slot names in program order."""
    return program_rows.slot_names(data['lines'])


def program(data, filled):
    """The rows to show, with `filled` {slot: option text} in the Slots (templates/_parsons.html prints them)."""
    right = answers(data)
    return program_rows.program(data['lines'], lambda slot: (filled.get(slot), filled.get(slot) == right[slot]))


def pdf_text(data):
    """The program as text, for the PDF. The n-th Slot is ___n___."""
    numbers = {slot: n for n, slot in enumerate(slots(data), 1)}
    return '\n'.join('    ' * row['indent'] + ''.join(
        f'___{numbers[part["slot"]]}___' if isinstance(part, dict) else part for part in row['parts'])
        for row in data['lines'])


def print_slots(data):
    """For print: each Slot in program order with its number, its options in text order, and its answer."""
    return [{'number': n, 'options': sorted(data['slots'][slot]['options']), 'answer': data['slots'][slot]['answer']}
            for n, slot in enumerate(slots(data), 1)]


def editor_view(data):
    """What the question editor loads: the rows and the Slots with their answers. None when disabled."""
    if is_disabled(data):
        return None
    return {'lines': data['lines'], 'slots': data['slots']}
