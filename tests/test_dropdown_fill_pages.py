"""HTTP seam: 下拉選單填空題 (dropdown_fillblank) on create and update, the take page, hand-in, the result page,
the Quiz Bank page and the PDF (ADR 0014).
"""

import html
import json
import re

import app as app_module
from conftest import live_code

GOOD = {
    'lines': [
        {'indent': 0, 'parts': [{'slot': '1'}]},
        {'indent': 0, 'parts': ['size = ', {'slot': '2'}]},
        {'indent': 1, 'parts': ['print(size)']},
    ],
    'slots': {
        '1': {'answer': 'n = 0', 'options': ['n = 1', 'n = 0']},
        '2': {'answer': '"small"', 'options': ['a < b', '"small"', 'x & y']},
    },
}

LEGACY = {'fillblank_text': 'x = {{1}}', 'blanks': [{'options': ['m', 'n'], 'correct_answer': 'n'}]}


def _payload(data):
    return {'title': 'DF', 'question_text': 'Pick', 'question_type': 'dropdown_fillblank', 'points': 4,
            'question_data': data}


def _add(client, data, title='DF'):
    with app_module.app.app_context():
        question = app_module.Question(
            title=title, question_text='Pick the code', question_type='dropdown_fillblank',
            question_data=json.dumps(data), points=4, order_index=1, quiz_bank_id=client._ids['quiz_bank_id'],
        )
        app_module.db.session.add(question)
        app_module.db.session.commit()
        return question.id


def _html(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


# ---- create and update ----

def test_create_saves_good_data(auth_client):
    response = auth_client.post(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions", json=_payload(GOOD))

    assert response.status_code == 200, response.get_json()


def test_create_refuses_the_old_format_and_bad_slots(auth_client):
    url = f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions"
    bad = json.loads(json.dumps(GOOD))
    bad['slots']['2']['options'] = ['"small"']

    old = auth_client.post(url, json=_payload(LEGACY))
    one_option = auth_client.post(url, json=_payload(bad))

    assert old.status_code == 400 and old.get_json()['error'] == '此題格式已停用，請重新出題'
    assert one_option.status_code == 400


def test_create_and_update_refuse_the_new_shape_with_the_old_keys(auth_client):
    question_id = _add(auth_client, GOOD)
    mixed = dict(GOOD, fillblank_text='x = {{1}}', blanks=[{'options': ['m', 'n'], 'correct_answer': 'n'}])

    created = auth_client.post(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions", json=_payload(mixed))
    updated = auth_client.put(f'/api/question/{question_id}', json=_payload(mixed))

    assert (created.status_code, updated.status_code) == (400, 400)
    with app_module.app.app_context():
        assert 'blanks' not in app_module.db.session.get(app_module.Question, question_id).stored_data()


def test_create_refuses_options_that_differ_only_in_outer_spaces(auth_client):
    bad = json.loads(json.dumps(GOOD))
    bad['slots']['1']['options'] = ['n = 0', 'n = 0 ']

    response = auth_client.post(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions", json=_payload(bad))

    assert response.status_code == 400


def test_update_refuses_the_old_format_and_keeps_the_question(auth_client):
    question_id = _add(auth_client, GOOD)

    response = auth_client.put(f'/api/question/{question_id}', json=_payload(LEGACY))

    assert response.status_code == 400
    with app_module.app.app_context():
        assert 'lines' in app_module.db.session.get(app_module.Question, question_id).stored_data()


# ---- take page ----

def _take_view(page, question_id):
    raw = re.search(rf"data-question-id=\"{question_id}\" data-dropdown-fill='([^']*)'", page).group(1)
    return json.loads(html.unescape(raw))


def test_take_page_has_the_program_and_sorted_options_but_no_answer(client):
    question_id = _add(client, GOOD)

    page = _html(client.get(f'/quiz/{live_code(client)}'))

    view = _take_view(page, question_id)
    assert view['lines'] == GOOD['lines']
    assert view['slots'] == {'1': {'options': ['n = 0', 'n = 1']}, '2': {'options': ['"small"', 'a < b', 'x & y']}}
    assert 'answer' not in json.dumps(view)
    # The option text reaches the page as data, never as markup.
    assert 'a < b' not in page and 'x & y' not in page and '<option' not in page


def test_practice_take_page_has_the_same_view(client):
    question_id = _add(client, GOOD)
    with app_module.app.app_context():
        bank = app_module.db.session.get(app_module.QuizBank, client._ids['quiz_bank_id'])
        bank.quiz_mode, bank.session_question_count, bank.category_ratios = 'practice', 2, '{"": 100}'
        app_module.db.session.commit()
    code = live_code(client)
    draw = client.post(f'/api/quiz/{code}/draw', json={'student_name': '學生甲'})
    assert draw.status_code == 200, draw.get_json()

    page = _html(client.get(draw.get_json()['redirect']))

    view = _take_view(page, question_id)
    assert view['slots']['2'] == {'options': ['"small"', 'a < b', 'x & y']}
    assert 'answer' not in json.dumps(view)


# ---- hand-in and result ----

def _hand_in(client, question_id, answer):
    response = client.post(f'/api/quiz/{live_code(client)}/submit', json={
        'student_name': '學生甲', 'quiz_bank_id': client._ids['quiz_bank_id'], 'answers': {str(question_id): answer},
    })
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def _card(page, question_id):
    return re.search(rf'<article class="qz-rv [^"]*" id="rv-{question_id}".*?</article>', page, re.S).group(0)


def test_hand_in_scores_all_or_nothing_by_option_text(client):
    question_id = _add(client, GOOD)

    right = _hand_in(client, question_id, {'slot_answers': {'1': 'n = 0', '2': '"small"'}})
    wrong = _hand_in(client, question_id, {'slot_answers': {'1': 'n = 0', '2': 'a < b'}})
    missing = _hand_in(client, question_id, {'slot_answers': {'1': 'n = 0'}})

    assert (right['score'], wrong['score'], missing['score']) == (4, 0, 0)


def test_result_shows_the_filled_program_with_marks_then_the_correct_program(client):
    question_id = _add(client, GOOD)
    result = _hand_in(client, question_id, {'slot_answers': {'1': 'n = 0', '2': 'a < b'}})

    card = _card(_html(client.get(result['result_url'])), question_id)

    mine, correct = card.split('正確答案', 1)
    assert 'class="pz-cell pz-ok"' in mine and 'class="pz-cell pz-bad"' in mine
    assert 'a &lt; b' in mine and 'print(size)' in mine
    assert '&#34;small&#34;' in correct and 'pz-answer' in correct


def test_a_right_result_shows_no_second_program(client):
    question_id = _add(client, GOOD)
    result = _hand_in(client, question_id, {'slot_answers': {'1': 'n = 0', '2': '"small"'}})

    card = _card(_html(client.get(result['result_url'])), question_id)

    assert card.count('pz-code-box') == 1


# ---- old format: disabled, never a broken page ----

DISABLED = '此題格式已停用，請重新出題'


def test_an_old_question_shows_the_notice_on_the_take_page(client):
    _add(client, LEGACY)

    page = _html(client.get(f'/quiz/{live_code(client)}'))

    assert DISABLED in page
    assert "data-dropdown-fill='" not in page


def test_an_old_question_scores_nothing_and_shows_the_notice_on_the_result(client):
    question_id = _add(client, LEGACY)

    result = _hand_in(client, question_id, {'blank_0': 'n'})

    assert result['score'] == 0
    assert DISABLED in _card(_html(client.get(result['result_url'])), question_id)


def test_the_quiz_bank_page_lists_the_disabled_questions_for_the_teacher(auth_client):
    _add(auth_client, GOOD, title='Good one')
    _add(auth_client, LEGACY, title='Old one')

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}"))

    notice = re.search(r'<div class="note note-warn df-disabled".*?</div>', page, re.S).group(0)
    assert 'Old one' in notice and 'Good one' not in notice
    assert DISABLED in page


def test_the_quiz_bank_page_shows_the_program_with_the_answers_and_the_options(auth_client):
    _add(auth_client, GOOD)

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}"))

    assert 'df-disabled' not in page
    assert 'pz-answer' in page and 'print(size)' in page
    assert 'a &lt; b' in page and 'x &amp; y' in page


def test_the_pdf_shows_numbered_slots_and_an_answer_list(auth_client):
    _add(auth_client, GOOD)
    _add(auth_client, LEGACY, title='Old one')

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}/export-pdf"))

    assert '___1___\nsize = ___2___\n    print(size)' in page
    assert 'a &lt; b' in page
    assert re.search(r'空格 ?2：\s*&#34;small&#34;', page)
    assert DISABLED in page


def test_the_question_api_gives_the_editor_the_rows_and_slots(auth_client):
    good = _add(auth_client, GOOD)
    old = _add(auth_client, LEGACY)

    listed = {q['id']: q for q in auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions").get_json()}

    assert listed[good]['dropdown_fill'] == {'lines': GOOD['lines'], 'slots': GOOD['slots']}
    assert listed[old]['dropdown_fill'] is None
