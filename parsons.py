"""Parsons questions (程式碼排序題): read the stored `question_data` in one place (ADR 0013).

A question is a program in rows. A row is an indent level and parts. A part is fixed text or a slot.
The student puts a fragment in each slot. Two stored shapes give the same rows:

- `answer_slots`, `slot_indents`, `fixed_blocks`: one row is one slot or one fixed text.
- `lines`: [{indent, parts: [text | {"slot": "1"}]}], for a row with a slot inside it.

Both have `code_blocks` {label: fragment} and `slot_answers` {slot: label}.

The take page names a fragment by an identifier, not by its label (#33). `key` is from
fragment_key(secret key, Take key, question id). The identifier is a keyed hash of the key and the label.
"""

import hashlib
import hmac

MAX_INDENT = 10
IDENTIFIER_LENGTH = 8


def rows(data):
    if data.get('lines'):
        return data['lines']
    fixed = data.get('fixed_blocks') or {}
    indents = data.get('slot_indents') or {}
    count = data.get('answer_slots') or len(data.get('correct_order') or [])
    result = []
    for number in range(1, count + 1):
        slot = str(number)
        if slot in fixed:
            result.append({'indent': fixed[slot].get('indent') or 0, 'parts': [fixed[slot].get('content', '')]})
        else:
            result.append({'indent': indents.get(slot) or 0, 'parts': [{'slot': slot}]})
    return result


def slots(data):
    return [part['slot'] for row in rows(data) for part in row['parts'] if isinstance(part, dict)]


def answers(data):
    """{slot: label} of the right fragments."""
    if data.get('slot_answers'):
        return data['slot_answers']
    return {str(number): label for number, label in enumerate(data.get('correct_order') or [], 1)}


def fragment_key(secret, take_key, question_id):
    """The key of the identifiers of one question in one Take. Only this function builds it."""
    return (secret, take_key, question_id)


def identifier(key, label):
    """The name of a fragment on the take page: 8 hex characters, so it never looks like a label."""
    secret, take_key, question_id = key
    if isinstance(secret, str):
        secret = secret.encode()
    message = '\x1f'.join((str(take_key), str(question_id), str(label))).encode()
    return hmac.new(secret, message, hashlib.sha256).hexdigest()[:IDENTIFIER_LENGTH]


def take_view(data, key=None):
    """What the take page may have: the rows and the fragments, not which fragment is right.

    With `key` (the take page), each fragment has its identifier as `id`, and the list is in identifier order.
    Without `key` (print), a fragment has only its `text`, in text order.
    A fragment that is right in two slots is offered twice, because a fragment moves from the list to a slot.
    """
    right = answers(data)
    used = [right.get(slot) for slot in slots(data)]
    offered = [(label, text) for label, text in (data.get('code_blocks') or {}).items()
               for _ in range(max(1, used.count(label)))]
    if key is None:
        fragments = sorted(({'text': text} for _, text in offered), key=lambda fragment: fragment['text'])
    else:
        fragments = sorted(({'id': identifier(key, label), 'text': text} for label, text in offered),
                           key=lambda fragment: fragment['id'])
    return {'lines': rows(data), 'fragments': fragments}


def hand_in_labels(questions, hand_in, secret, take_key):
    """The hand-in {question id: answer} with Parsons identifiers turned back into labels (#35).

    Do this before grading and before the Submission is stored. Answers of other types stay.
    """
    if not isinstance(hand_in, dict):
        return hand_in
    result = dict(hand_in)
    for question in questions:
        name = str(question.id)
        if question.question_type == 'parsons' and name in result:
            key = fragment_key(secret, take_key, question.id)
            result[name] = _labels_of(question.stored_data(), result[name], key)
    return result


def _labels_of(data, user_answer, key):
    """The hand-in of one question as a Submission stores it: {'slot_answers': {slot: label}}.

    A label from an older page stays. A value that is neither a label nor an identifier counts as an empty slot.
    """
    blocks = data.get('code_blocks') or {}
    sent = _sent_slots(user_answer)
    by_name = {identifier(key, label): label for label in blocks}
    labels = {}
    for slot, value in sent.items():
        if isinstance(value, str) and value in blocks:
            labels[slot] = value
        elif isinstance(value, str) and value in by_name:
            labels[slot] = by_name[value]
    return {'slot_answers': labels}


def given_slots(user_answer):
    """{slot: label} of a hand-in. A value that is not a label counts as empty."""
    return {slot: label for slot, label in _sent_slots(user_answer).items() if isinstance(label, str)}


def _sent_slots(user_answer):
    """The hand-in as {slot: value}. Older pages also sent an ordered list."""
    if isinstance(user_answer, list):
        order = user_answer
    elif not isinstance(user_answer, dict):
        return {}
    elif isinstance(user_answer.get('slot_answers'), dict):
        return {str(slot): label for slot, label in user_answer['slot_answers'].items()}
    elif isinstance(user_answer.get('order'), list):
        order = user_answer['order']
    else:
        return {str(slot): label for slot, label in user_answer.items()}
    return {str(number): label for number, label in enumerate(order, 1)}


def _comparable(text):
    if text is None:
        return None
    return '\n'.join(line.rstrip() for line in str(text).replace('\r\n', '\n').split('\n')).strip('\n')


def _same(data, given_label, right_label):
    """Two fragments with the same text are the same answer."""
    blocks = data.get('code_blocks') or {}
    if given_label not in blocks or right_label not in blocks:
        return False
    return _comparable(blocks[given_label]) == _comparable(blocks[right_label])


def is_correct(data, user_answer):
    """Every slot that has an answer holds a fragment with that text, and no other slot is filled."""
    right = answers(data)
    given = given_slots(user_answer)
    wanted = [slot for slot in slots(data) if slot in right]
    return bool(wanted) and set(given) == set(wanted) and all(_same(data, given[slot], right[slot]) for slot in wanted)


def program(data, filled):
    """The rows to print, with `filled` {slot: label} in the slots.

    Each row has its line numbers. A slot part has the fragment text and a state: ok, bad or empty.
    """
    blocks = data.get('code_blocks') or {}
    right = answers(data)
    result = []
    line = 1
    for row in rows(data):
        parts = []
        height = 1
        for part in row['parts']:
            if isinstance(part, dict):
                label = filled.get(part['slot'])
                text = blocks.get(label)
                if text is None:
                    state = 'empty'
                else:
                    state = 'ok' if _same(data, label, right.get(part['slot'])) else 'bad'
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


def plain(data, filled):
    """The program as text, for print. An empty slot is a line to write on."""
    text = []
    for row in program(data, filled):
        joined = ''.join(part['text'] or '________' if 'slot' in part else part['text'] for part in row['parts'])
        text += ['    ' * row['indent'] + line for line in joined.split('\n')]
    return '\n'.join(text)


def unused_fragments(data):
    """The fragments that are right in no slot (干擾片段)."""
    right = answers(data)
    used = {right.get(slot) for slot in slots(data)}
    return [text for label, text in sorted((data.get('code_blocks') or {}).items()) if label not in used]


def data_error(data):
    """A message when stored data would break grading or a page, else None. Data of other types passes."""
    message = '排序題的資料不完整，請檢查每一個空格'
    blocks = data.get('code_blocks')
    lines = data.get('lines')
    if blocks is None and lines is None:
        return None
    right = data.get('slot_answers', {})
    if not _texts(blocks) or not _texts(right):
        return message
    if lines is None:
        fixed = data.get('fixed_blocks') or {}
        if not isinstance(data.get('answer_slots', 0), int) or not isinstance(fixed, dict):
            return message
        return None if all(isinstance(block, dict) for block in fixed.values()) else message
    if not isinstance(lines, list):
        return message
    seen = []
    for row in lines:
        if not isinstance(row, dict) or not isinstance(row.get('indent'), int) or not isinstance(row.get('parts'), list):
            return message
        for part in row['parts']:
            if isinstance(part, dict):
                if not isinstance(part.get('slot'), str):
                    return message
                seen.append(part['slot'])
            elif not isinstance(part, str):
                return message
    if not seen or len(seen) != len(set(seen)) or set(seen) != set(right):
        return message
    if any(label not in blocks for label in right.values()):
        return message
    return None


def _texts(mapping):
    return isinstance(mapping, dict) and all(isinstance(value, str) for value in mapping.values())
