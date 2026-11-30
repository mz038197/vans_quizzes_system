"""HTTP seam: Parsons Fragments on the take page use identifiers, not the stored labels (#33, #35).

At hand-in the server maps identifiers back to labels. Old pages still send labels, and those count too.
"""

import html
import json
import re

import pytest

import app as app_module
from conftest import live_code, make_bank, make_class_session

DATA = {
    'code_blocks': {'A': 'total = 0', 'B': 'for n in xs:', 'C': 'total += n', 'D': 'print(total)', 'E': 'pass'},
    'answer_slots': 4,
    'slot_answers': {'1': 'A', '2': 'B', '3': 'C', '4': 'D'},
    'slot_indents': {'1': 0, '2': 0, '3': 1, '4': 0},
}
LABELS = set(DATA['code_blocks'])


def _add(bank_id, data=DATA):
    with app_module.app.app_context():
        question = app_module.Question(
            title='P', question_text='Order', question_type='parsons', question_data=json.dumps(data),
            points=5, order_index=1, quiz_bank_id=bank_id, category='基礎',
        )
        app_module.db.session.add(question)
        app_module.db.session.commit()
        return question.id


def _view(page, question_id):
    assert page.status_code == 200, page.status_code
    raw = re.search(rf"data-question-id=\"{question_id}\" data-parsons='([^']*)'", page.get_data(as_text=True))
    return json.loads(html.unescape(raw.group(1)))


def _assert_identifiers(view):
    names = [fragment['id'] for fragment in view['fragments']]
    assert sorted(fragment['text'] for fragment in view['fragments']) == sorted(DATA['code_blocks'].values())
    assert not set(names) & LABELS
    assert all(re.fullmatch(r'[0-9a-f]{8}', name) for name in names), names
    assert names == sorted(names)
    assert all(set(fragment) == {'id', 'text'} for fragment in view['fragments'])


def test_fixed_take_page_names_fragments_by_identifier_not_label(client):
    question_id = _add(client._ids['quiz_bank_id'])

    _assert_identifiers(_view(client.get(f'/quiz/{live_code(client)}'), question_id))


def test_practice_take_page_names_fragments_by_identifier_not_label(client):
    bank_id = make_bank('Practice')
    with app_module.app.app_context():
        bank = app_module.db.session.get(app_module.QuizBank, bank_id)
        bank.quiz_mode = 'practice'
        bank.session_question_count = 1
        bank.category_ratios = '{"基礎": 100}'
        app_module.db.session.commit()
    question_id = _add(bank_id)
    code = make_class_session({'quiz_bank_id': bank_id})

    draw = client.post(f'/api/quiz/{code}/draw', json={'student_name': 'Student A'})
    assert draw.status_code == 200, draw.get_json()

    _assert_identifiers(_view(client.get(draw.get_json()['redirect']), question_id))


def test_a_reload_gives_the_same_identifiers(client):
    question_id = _add(client._ids['quiz_bank_id'])
    code = live_code(client)

    first = _view(client.get(f'/quiz/{code}'), question_id)
    again = _view(client.get(f'/quiz/{code}'), question_id)

    assert again == first


def _send(client, question_id, answer):
    response = client.post(f'/api/quiz/{live_code(client)}/submit', json={
        'student_name': '學生甲', 'quiz_bank_id': client._ids['quiz_bank_id'],
        'answers': {str(question_id): answer},
    })
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def _stored(sent, question_id):
    with app_module.app.app_context():
        submission = app_module.db.session.get(app_module.Submission, sent['submission_id'])
        return submission.score, json.loads(submission.answers)[str(question_id)]


def _hand_in(client, question_id, slots):
    return _stored(_send(client, question_id, {'slot_answers': slots}), question_id)


def _marks(client, result_url):
    page = client.get(result_url)
    assert page.status_code == 200, page.status_code
    return re.findall(r'class="pz-cell pz-(ok|bad|empty)"', page.get_data(as_text=True))


def _right_identifiers(view):
    by_text = {fragment['text']: fragment['id'] for fragment in view['fragments']}
    return {slot: by_text[DATA['code_blocks'][label]] for slot, label in DATA['slot_answers'].items()}


def test_hand_in_with_identifiers_in_the_right_slots_gets_full_marks(client):
    question_id = _add(client._ids['quiz_bank_id'])
    view = _view(client.get(f'/quiz/{live_code(client)}'), question_id)

    score, stored = _hand_in(client, question_id, _right_identifiers(view))

    assert score == 5
    assert stored == {'slot_answers': DATA['slot_answers']}


def test_hand_in_with_old_labels_in_the_right_slots_gets_full_marks(client):
    question_id = _add(client._ids['quiz_bank_id'])

    score, stored = _hand_in(client, question_id, dict(DATA['slot_answers']))

    assert score == 5
    assert stored == {'slot_answers': DATA['slot_answers']}


def test_an_unknown_identifier_counts_as_an_empty_slot(client):
    question_id = _add(client._ids['quiz_bank_id'])
    view = _view(client.get(f'/quiz/{live_code(client)}'), question_id)
    slots = _right_identifiers(view)
    slots['5'] = '0badc0de'

    score, stored = _hand_in(client, question_id, slots)

    assert score == 5
    assert stored == {'slot_answers': DATA['slot_answers']}


def test_result_page_shows_a_hand_in_with_identifiers_as_the_right_fragments(client):
    question_id = _add(client._ids['quiz_bank_id'])
    view = _view(client.get(f'/quiz/{live_code(client)}'), question_id)
    names = _right_identifiers(view)

    sent = _send(client, question_id, {'slot_answers': names})

    assert _marks(client, sent['result_url']) == ['ok'] * 4
    page = client.get(sent['result_url']).get_data(as_text=True)
    assert not any(name in page for name in names.values())


def test_an_old_ordered_list_of_labels_is_stored_as_slot_labels(client):
    question_id = _add(client._ids['quiz_bank_id'])

    score, stored = _stored(_send(client, question_id, ['A', 'B', 'C', 'D']), question_id)

    assert score == 5
    assert stored == {'slot_answers': DATA['slot_answers']}


@pytest.mark.parametrize('old, marks', [
    (['A', 'B', 'C', 'D'], ['ok'] * 4),
    ({'order': ['A', 'B']}, ['ok', 'ok', 'empty', 'empty']),
    ({'1': 'A', '2': 'B'}, ['ok', 'ok', 'empty', 'empty']),
    ({'slot_answers': {'1': 'A', '2': 'C'}}, ['ok', 'bad', 'empty', 'empty']),
])
def test_result_page_still_reads_an_old_stored_hand_in(client, old, marks):
    question_id = _add(client._ids['quiz_bank_id'])
    sent = _send(client, question_id, {})
    with app_module.app.app_context():
        submission = app_module.db.session.get(app_module.Submission, sent['submission_id'])
        submission.answers = json.dumps({str(question_id): old})
        app_module.db.session.commit()

    assert _marks(client, sent['result_url']) == marks
