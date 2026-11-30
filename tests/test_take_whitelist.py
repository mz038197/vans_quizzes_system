"""HTTP seam: the take page (fixed and practice) carries only the whitelisted fields of each question (#33, #34).

No correct answer and no explanation reach the student before hand-in.
"""

import html
import json
import re

import app as app_module
from conftest import make_bank, make_class_session

WHY = 'SECRET-WHY-explanation'
FILL = 'SECRET-FILL-answer'

QUESTIONS = {
    'single_choice': {'options': ['red', 'blue'], 'correct_answer': 'blue'},
    'multiple_choice': {'options': ['cat', 'dog', 'cow'], 'correct_answers': ['cat', 'cow']},
    'fill_blank': {'correct_answer': FILL},
    'dropdown': {'options': ['p', 'q'], 'correct_answer': 'q'},
    'dropdown_fillblank': {'fillblank_text': 'x = {{1}}', 'blanks': [{'options': ['m', 'n'], 'correct_answer': 'n'}]},
    'parsons': {'code_blocks': {'A': 'total = 0', 'B': 'print(total)'}, 'answer_slots': 2,
                'slot_answers': {'1': 'A', '2': 'B'}},
}

COMMON = {'id', 'question_type', 'question_text', 'points', 'image'}
ALLOWED = {
    'single_choice': COMMON | {'options'},
    'multiple_choice': COMMON | {'options'},
    'fill_blank': COMMON,
    'dropdown': COMMON | {'options'},
    'dropdown_fillblank': COMMON | {'fillblank_text', 'blanks'},
    'parsons': COMMON | {'parsons'},
}
ANSWER_KEYS = {'correct_answer', 'correct_answers', 'slot_answers', 'correct_order', 'explanation'}


def _bank_with_six_types(mode='fixed'):
    bank_id = make_bank('Six Types')
    with app_module.app.app_context():
        bank = app_module.db.session.get(app_module.QuizBank, bank_id)
        bank.quiz_mode = mode
        if mode == 'practice':
            bank.session_question_count = len(QUESTIONS)
            bank.category_ratios = '{"基礎": 100}'
        for index, (kind, data) in enumerate(QUESTIONS.items()):
            app_module.db.session.add(app_module.Question(
                title=f'TITLE-{kind}', question_text=f'Text of {kind}', question_type=kind, points=1,
                order_index=index, quiz_bank_id=bank_id, category='基礎',
                question_data=json.dumps({**data, 'explanation': WHY}),
            ))
        app_module.db.session.commit()
    return make_class_session({'quiz_bank_id': bank_id})


def _page(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def _sent_questions(page):
    return json.loads(re.search(r'window\.questionsData = (.*);\r?\n', page).group(1))


def _keys_anywhere(value):
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys_anywhere(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys_anywhere(v)}
    return set()


def _assert_no_answers(page):
    sent = _sent_questions(page)
    assert sorted(q['question_type'] for q in sent) == sorted(QUESTIONS)
    for question in sent:
        assert set(question) <= ALLOWED[question['question_type']], question
        assert not _keys_anywhere(question) & ANSWER_KEYS, question
    assert WHY not in page
    assert FILL not in page
    assert 'TITLE-' not in page
    for raw in re.findall(r"data-parsons='([^']*)'", page):
        view = json.loads(html.unescape(raw))
        assert not _keys_anywhere(view) & ANSWER_KEYS
    # The page can still be answered.
    blanks = next(q for q in sent if q['question_type'] == 'dropdown_fillblank')['blanks']
    assert blanks == [{'options': ['m', 'n']}]
    assert 'data-option-value="blue"' in page
    assert re.search(r"data-parsons='[^']*total = 0", page)


def test_fixed_take_page_has_no_correct_answer_and_no_explanation(client):
    code = _bank_with_six_types('fixed')
    _assert_no_answers(_page(client.get(f'/quiz/{code}')))


def test_practice_take_page_has_no_correct_answer_and_no_explanation(client):
    code = _bank_with_six_types('practice')
    draw = client.post(f'/api/quiz/{code}/draw', json={'student_name': 'Student A'})
    assert draw.status_code == 200, draw.get_json()
    _assert_no_answers(_page(client.get(draw.get_json()['redirect'])))


def test_a_broken_blank_keeps_its_place_so_later_blanks_do_not_move(client):
    bank_id = make_bank('Broken Blank')
    with app_module.app.app_context():
        app_module.db.session.add(app_module.Question(
            title='B', question_text='Fill', question_type='dropdown_fillblank', points=1,
            order_index=0, quiz_bank_id=bank_id, category='基礎',
            question_data=json.dumps({'fillblank_text': '{{1}} {{2}}',
                                      'blanks': ['junk', {'options': ['m', 'n'], 'correct_answer': 'n'}]}),
        ))
        app_module.db.session.commit()

    sent = _sent_questions(_page(client.get(f"/quiz/{make_class_session({'quiz_bank_id': bank_id})}")))

    assert sent[0]['blanks'] == [{'options': []}, {'options': ['m', 'n']}]
