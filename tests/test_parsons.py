"""HTTP seam: Parsons questions on the take page, at hand-in, on the result, Quiz Bank and PDF pages, and in the API.

Two stored shapes (ADR 0013): one fragment per row (`answer_slots`, `fixed_blocks`), and `lines` with parts
for a row that has a slot inside it.
"""

import html
import json
import re

import app as app_module
from conftest import live_code

ROWS = {
    'code_blocks': {'A': 'total = 0', 'B': 'if a<b:', 'C': 'else:', 'D': 'else:', 'E': 'while <x>:'},
    'answer_slots': 4,
    'slot_answers': {'1': 'A', '2': 'B', '3': 'C'},
    'slot_indents': {'1': 0, '2': 0, '3': 1, '4': 0},
    'fixed_blocks': {'4': {'content': 'print("<done>")', 'indent': 0}},
}

INLINE = {
    'code_blocks': {'A': '1', 'B': '11', 'C': 'total = total + n', 'D': '10'},
    'answer_slots': 3,
    'slot_answers': {'1': 'A', '2': 'B', '3': 'C'},
    'lines': [
        {'indent': 0, 'parts': ['total = 0']},
        {'indent': 0, 'parts': ['for n in range(', {'slot': '1'}, ', ', {'slot': '2'}, '):']},
        {'indent': 1, 'parts': [{'slot': '3'}]},
    ],
}


def _add(client, data):
    with app_module.app.app_context():
        question = app_module.Question(
            title='P', question_text='Order', question_type='parsons', question_data=json.dumps(data),
            points=5, order_index=1, quiz_bank_id=client._ids['quiz_bank_id'],
        )
        app_module.db.session.add(question)
        app_module.db.session.commit()
        return question.id


def _html(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def _take_view(client, question_id):
    page = _html(client.get(f'/quiz/{live_code(client)}'))
    raw = re.search(rf"data-question-id=\"{question_id}\" data-parsons='([^']*)'", page).group(1)
    return json.loads(html.unescape(raw))


def _hand_in(client, question_id, slots):
    response = client.post(f'/api/quiz/{live_code(client)}/submit', json={
        'student_name': '學生甲', 'quiz_bank_id': client._ids['quiz_bank_id'],
        'answers': {str(question_id): {'slot_answers': slots}},
    })
    assert response.status_code == 200, response.get_data(as_text=True)
    return _html(client.get(response.get_json()['result_url']))


def _earned(question_id):
    with app_module.app.app_context():
        submission = app_module.Submission.query.order_by(app_module.Submission.id.desc()).first()
        return submission.score


def _card(page, question_id_title='Order'):
    """The result card of the Parsons question."""
    cards = re.findall(r'<article class="qz-rv .*?</article>', page, re.S)
    return next(card for card in cards if question_id_title in card)


# ---- take page ----

def test_take_page_gives_rows_and_fragments_but_no_answers_to_the_player(client):
    view = _take_view(client, _add(client, ROWS))

    assert view['lines'][2] == {'indent': 1, 'parts': [{'slot': '3'}]}
    assert view['lines'][3] == {'indent': 0, 'parts': ['print("<done>")']}
    assert sorted(t['text'] for t in view['fragments']) == ['else:', 'else:', 'if a<b:', 'total = 0', 'while <x>:']
    assert set(view) == {'lines', 'fragments'}


def test_take_page_keeps_inline_slots_in_their_row(client):
    view = _take_view(client, _add(client, INLINE))

    assert view['lines'][1]['parts'] == ['for n in range(', {'slot': '1'}, ', ', {'slot': '2'}, '):']


def test_a_fragment_that_fills_two_slots_is_offered_twice(client):
    data = {'code_blocks': {'A': 'x', 'B': 'y'}, 'answer_slots': 3, 'slot_answers': {'1': 'A', '2': 'B', '3': 'A'}}

    view = _take_view(client, _add(client, data))

    assert sorted(t['text'] for t in view['fragments']) == ['x', 'x', 'y']


# ---- grading ----

def test_hand_in_scores_the_right_fragments(client):
    question_id = _add(client, ROWS)

    _hand_in(client, question_id, {'1': 'A', '2': 'B', '3': 'C'})

    assert _earned(question_id) == 5


def test_hand_in_compares_the_fragment_text_not_its_label(client):
    question_id = _add(client, ROWS)

    _hand_in(client, question_id, {'1': 'A', '2': 'B', '3': 'D'})  # D is the other "else:"

    assert _earned(question_id) == 5


def test_hand_in_with_one_wrong_or_empty_slot_scores_nothing(client):
    question_id = _add(client, INLINE)

    _hand_in(client, question_id, {'1': 'A', '2': 'D', '3': 'C'})
    assert _earned(question_id) == 0

    _hand_in(client, question_id, {'1': 'A', '2': 'B'})
    assert _earned(question_id) == 0

    _hand_in(client, question_id, {'1': 'A', '2': 'B', '3': 'C'})
    assert _earned(question_id) == 5


# ---- result page ----

def test_result_shows_the_program_with_a_mark_on_each_slot_and_no_labels(client):
    question_id = _add(client, ROWS)

    card = _card(_hand_in(client, question_id, {'1': 'A', '2': 'E'}))

    mine, correct = card.split('正確答案', 1)
    assert 'total = 0' in mine and 'while &lt;x&gt;:' in mine and '<x>' not in card
    assert len(re.findall(r'class="pz-cell pz-ok"', mine)) == 1
    assert len(re.findall(r'class="pz-cell pz-bad"', mine)) == 1
    assert len(re.findall(r'class="pz-cell pz-empty"', mine)) == 1
    assert 'if a&lt;b:' in correct and 'print(&#34;&lt;done&gt;&#34;)' in correct
    assert '→' not in card


def test_a_right_result_shows_no_second_program(client):
    question_id = _add(client, INLINE)

    card = _card(_hand_in(client, question_id, {'1': 'A', '2': 'B', '3': 'C'}))

    assert 'for n in range(' in card and '正確答案' not in card


# ---- Quiz Bank page and PDF ----

def test_quiz_bank_page_shows_the_program_and_the_unused_fragments(client, auth_client):
    _add(auth_client, ROWS)

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}"))

    assert 'if a&lt;b:' in page and 'while &lt;x&gt;:' in page and '<x>' not in page
    assert '干擾片段' in page


def test_pdf_page_shows_an_inline_question(auth_client):
    _add(auth_client, INLINE)

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}/export-pdf"))

    assert 'for n in range(' in page and 'total = total + n' in page


# ---- API ----

def _post(auth_client, data):
    return auth_client.post(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions", json={
        'title': 'P', 'question_text': 'Order', 'question_type': 'parsons', 'points': 1, 'question_data': data,
    })


def test_api_keeps_an_inline_question(auth_client):
    assert _post(auth_client, INLINE).status_code == 200


def test_api_rejects_lines_that_do_not_match_the_answers(auth_client):
    missing_answer = {**INLINE, 'slot_answers': {'1': 'A', '2': 'B'}}
    unknown_fragment = {**INLINE, 'slot_answers': {'1': 'A', '2': 'B', '3': 'Z'}}
    bad_part = {**INLINE, 'lines': [{'indent': 0, 'parts': [7]}]}

    for data in (missing_answer, unknown_fragment, bad_part):
        response = _post(auth_client, data)
        assert response.status_code == 400, data
        assert '排序題' in response.get_json()['error']


def test_api_gives_the_editor_rows_for_both_shapes(auth_client):
    for data in (ROWS, INLINE):
        assert _post(auth_client, data).status_code == 200

    questions = auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions").get_json()
    rows, inline = [q for q in questions if q['question_type'] == 'parsons']

    assert rows['parsons_rows'][3] == {'indent': 0, 'parts': ['print("<done>")']}
    assert rows['parsons_unused'] == ['else:', 'while <x>:']
    assert inline['parsons_rows'] == INLINE['lines']
    assert inline['parsons_answers'] == {'1': 'A', '2': 'B', '3': 'C'}


def test_an_empty_slot_never_matches_a_right_fragment_that_is_gone(client):
    # the old editor could store an answer whose fragment it did not store
    question_id = _add(client, {'code_blocks': {'B': 'y'}, 'answer_slots': 1, 'slot_answers': {'1': 'C'}})

    _hand_in(client, question_id, {})

    assert _earned(question_id) == 0


def test_a_hand_in_with_odd_values_scores_nothing(client):
    question_id = _add(client, ROWS)

    _hand_in(client, question_id, {'1': ['A'], '2': {'x': 1}, '3': None})

    assert _earned(question_id) == 0


def test_api_rejects_data_that_would_break_the_pages(auth_client):
    cases = [
        {**INLINE, 'slot_answers': {'1': ['A'], '2': 'B', '3': 'C'}},
        {**INLINE, 'code_blocks': {**INLINE['code_blocks'], 'A': 5}},
        {**ROWS, 'answer_slots': '2'},
        {**ROWS, 'fixed_blocks': {'4': 'print()'}},
        {**ROWS, 'slot_answers': ['A']},
    ]
    for data in cases:
        assert _post(auth_client, data).status_code == 400, data
