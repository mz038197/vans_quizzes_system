"""HTTP seam: the take page (fixed and practice) carries only the whitelisted fields of each question (#33, #34).

No correct answer and no explanation reach the student before hand-in.
"""

import html
import json
import re

import app as app_module
from conftest import make_bank, make_class_session
from practice_utils import take_question

WHY = 'SECRET-WHY-explanation'
FILL = 'SECRET-FILL-answer'

QUESTIONS = {
    'single_choice': {'options': ['red', 'blue'], 'correct_answer': 'blue'},
    'multiple_choice': {'options': ['cat', 'dog', 'cow'], 'correct_answers': ['cat', 'cow']},
    'fill_blank': {'correct_answer': FILL},
    'dropdown': {'options': ['p', 'q'], 'correct_answer': 'q'},
    'dropdown_fillblank': {'lines': [{'indent': 0, 'parts': ['x = ', {'slot': '1'}]}],
                           'slots': {'1': {'answer': 'n', 'options': ['n', 'm']}}},
    'parsons': {'code_blocks': {'A': 'total = 0', 'B': 'print(total)'}, 'answer_slots': 2,
                'slot_answers': {'1': 'A', '2': 'B'}},
    'program_code': {'language': 'python', 'starter': '', 'reference_solution': 'print(6)', 'time_limit_ms': 5000,
                     'salt': 'ab', 'tests': [{'id': 't1', 'input': '', 'output': '6', 'hidden': False,
                                              'digest': 'cd'}]},
}

COMMON = {'id', 'question_type', 'question_text', 'points', 'image'}
ALLOWED = {
    'single_choice': COMMON | {'options'},
    'multiple_choice': COMMON | {'options'},
    'fill_blank': COMMON,
    'dropdown': COMMON | {'options'},
    'dropdown_fillblank': COMMON | {'dropdown_fill'},
    'parsons': COMMON | {'parsons'},
    'program_code': COMMON | {'program_code'},
}
ANSWER_KEYS = {'correct_answer', 'correct_answers', 'slot_answers', 'correct_order', 'explanation', 'answer',
               'reference_solution', 'tests', 'output', 'digest'}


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


def _views(page):
    """The question data the take page carries in its data attributes."""
    return [json.loads(html.unescape(raw)) for raw in re.findall(r"data-(?:parsons|dropdown-fill)='([^']*)'", page)]


def _keys_anywhere(value):
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in _keys_anywhere(v)}
    if isinstance(value, list):
        return {k for v in value for k in _keys_anywhere(v)}
    return set()


def _assert_no_answers(page):
    views = _views(page)
    assert len(views) == 2
    for view in views:
        assert not _keys_anywhere(view) & ANSWER_KEYS, view
    assert WHY not in page
    assert FILL not in page
    assert 'TITLE-' not in page
    assert 'window.questionsData' not in page
    # The page can still be answered.
    assert {'1': {'options': ['m', 'n']}} in [view.get('slots') for view in views]
    assert 'data-option-value="blue"' in page
    assert re.search(r"data-parsons='[^']*total = 0", page)


def test_each_type_sends_only_its_whitelisted_fields(client):
    _bank_with_six_types('fixed')
    with app_module.app.app_context():
        questions = app_module.Question.query.filter(app_module.Question.title.like('TITLE-%')).all()
        sent = [take_question(question, 'secret', 'take') for question in questions]
    assert sorted(q['question_type'] for q in sent) == sorted(QUESTIONS)
    for question in sent:
        assert set(question) <= ALLOWED[question['question_type']], question
        assert not _keys_anywhere(question) & ANSWER_KEYS, question


def test_fixed_take_page_has_no_correct_answer_and_no_explanation(client):
    code = _bank_with_six_types('fixed')
    _assert_no_answers(_page(client.get(f'/quiz/{code}')))


def test_practice_take_page_has_no_correct_answer_and_no_explanation(client):
    code = _bank_with_six_types('practice')
    draw = client.post(f'/api/quiz/{code}/draw', json={'student_name': 'Student A'})
    assert draw.status_code == 200, draw.get_json()
    _assert_no_answers(_page(client.get(draw.get_json()['redirect'])))
