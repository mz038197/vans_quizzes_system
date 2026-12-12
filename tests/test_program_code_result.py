"""HTTP seam: a 程式題 on the result page, the Teacher view and the 成績 page (VC-188, ADR 0017).

Students hand in through the Class Session code (the same hand-in as VC-186). The result page and the
Teacher view are the same template (result.html); only the Teacher view shows the Reference Solution and
the note about Test Cases added after the hand-in.
"""

import json
import re

import app as app_module
import program_code
from conftest import make_bank, make_class_session

SOURCE = 'n = int(input())\nprint(n * 2)\n'
REFERENCE = 'n = int(input())\nprint(2 * n)  # reference\n'
DATA = {
    'language': 'python',
    'starter': '',
    'reference_solution': REFERENCE,
    'time_limit_ms': 2000,
    'tests': [
        {'input': '11\n', 'output': '22\n', 'hidden': False},
        {'input': '12\n', 'output': '24\n', 'hidden': True},
        {'input': '13\n', 'output': '26\n', 'hidden': True},
        {'input': '14\n', 'output': '28\n', 'hidden': False},
    ],
}
POINTS = 12


def _take():
    bank_id = make_bank('Program Bank')
    with app_module.app.app_context():
        question = app_module.Question(
            title='PC', question_text='把 n 乘以 2', question_type='program_code', points=POINTS,
            order_index=0, quiz_bank_id=bank_id,
            question_data=json.dumps(program_code.prepare_for_save(DATA, None)))
        app_module.db.session.add(question)
        app_module.db.session.commit()
        question_id, stored = question.id, question.stored_data()
    code = make_class_session({'quiz_bank_id': bank_id})
    return {'code': code, 'bank_id': bank_id, 'question_id': question_id, 'stored': stored}


def _case(take, index, outcome='ok', right=True, time_ms=7):
    test = take['stored']['tests'][index]
    stdout = test['output'] if right else 'wrong\n'
    return {'id': test['id'], 'outcome': outcome, 'time_ms': time_ms,
            'digest': program_code.digest(take['stored']['salt'], stdout) if outcome == 'ok' else ''}


def _cases(take, passed):
    """The first `passed` Test Cases pass, the rest get a wrong answer."""
    return [_case(take, i, right=i < passed) for i in range(len(take['stored']['tests']))]


def _answer(take, cases=None, source=SOURCE, compile_result=None, draft_source=None, judged=True):
    answer = {'language': 'python',
              'judged': {'source': source, 'compile': compile_result or {'ok': True}, 'cases': cases or []}
              if judged else None}
    if draft_source is not None:
        answer['draft_source'] = draft_source
    return answer


def _hand_in(client, take, answer, name='學生甲'):
    response = client.post(f"/api/quiz/{take['code']}/submit", json={
        'student_name': name, 'quiz_bank_id': take['bank_id'],
        'answers': {str(take['question_id']): answer},
    })
    assert response.status_code == 200, response.get_data(as_text=True)
    return response.get_json()


def _student_page(client, body):
    page = client.get(body['result_url'])
    assert page.status_code == 200
    return page.get_data(as_text=True)


def _teacher_page(client, take, body):
    page = client.get(f"/quiz-bank/{take['bank_id']}/submissions/{body['submission_id']}")
    assert page.status_code == 200
    return page.get_data(as_text=True)


def _text(html):
    """The page text with the tags removed and the white space made one space."""
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html))


def _header(html):
    match = re.search(r'<span class="st[^"]*">(.*?)</span>', html, re.S)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', match.group(1))).strip()


# ---- the question header and 「答對 N 題」 ----

def test_all_passed_is_correct_with_full_points(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, _cases(take, 4))))

    assert _header(html) == '答對 +12'
    assert '1 / 1 題' in _text(html)


def test_some_passed_is_partly_passed_in_yellow_and_not_counted_as_correct(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, _cases(take, 2))))

    assert _header(html) == '部分通過 2/4 +6'
    assert 'qz-rv part' in html
    assert 'data-correct="0"' in html
    assert '0 / 1 題' in _text(html)
    assert '答錯 1' in _text(html)


def test_none_passed_is_wrong(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, _cases(take, 0))))

    assert _header(html) == '答錯 +0'
