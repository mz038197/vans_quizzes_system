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


# ---- the code, the rows and the Reference Solution ----

def test_student_page_shows_the_judged_code_and_rows_but_no_reference_solution(auth_client):
    take = _take()
    cases = _cases(take, 4)
    cases[1] = _case(take, 1, outcome='timelimit', time_ms=2000)
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, cases)))
    text = _text(html)

    assert '評分時的程式碼' in text
    assert '語言：Python' in text
    assert '<span class="pc-line">print(n * 2)</span>' in html
    assert '逾時（超過 2000 ms）' in text
    assert text.count('通過') >= 3
    assert '結果頁不保存程式的輸出。' in text
    assert '參考解答' not in text and '# reference' not in html


def test_public_rows_open_to_input_and_expected_output_and_hidden_rows_do_not(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, _cases(take, 4))))

    assert '11\n' in html and '22\n' in html      # public Test Case 1
    assert '14\n' in html and '28\n' in html      # public Test Case 4
    assert '24\n' not in html and '26\n' not in html  # hidden outputs
    assert html.count('<details class="pc-case">') == 2


def test_teacher_view_shows_the_reference_solution_closed(auth_client):
    take = _take()
    html = _teacher_page(auth_client, take, _hand_in(auth_client, take, _answer(take, _cases(take, 4))))

    match = re.search(r'<details class="pc-result-reference">(.*?)</details>', html, re.S)
    assert match and '參考解答' in match.group(1) and '# reference' in match.group(1)


# ---- Test Cases changed after the hand-in ----

def _save_tests(client, take, tests):
    """The Teacher saves the question with these tests (each {id?, input, output, hidden})."""
    data = dict(DATA, tests=tests)
    response = client.put(f"/api/question/{take['question_id']}", json={
        'title': 'PC', 'question_text': '把 n 乘以 2', 'question_type': 'program_code', 'points': POINTS,
        'question_data': data})
    assert response.status_code == 200, response.get_data(as_text=True)


def _editor_tests(take):
    with app_module.app.app_context():
        stored = app_module.db.session.get(app_module.Question, take['question_id']).stored_data()
    return program_code.editor_view(stored)['tests']


def test_a_deleted_test_case_keeps_its_verdict_and_score(auth_client):
    take = _take()
    cases = _cases(take, 4)
    cases[3] = _case(take, 3, right=False)       # 3/4 passed: 9 points
    body = _hand_in(auth_client, take, _answer(take, cases))
    tests = _editor_tests(take)
    _save_tests(auth_client, take, tests[:3])    # delete the public Test Case 4 (答案錯誤)

    html = _student_page(auth_client, body)
    assert _header(html) == '部分通過 3/4 +9'
    rows = re.findall(r'<div class="pc-case">(.*?)</div>', html, re.S)
    deleted = [row for row in rows if '此測資已刪除' in row]
    assert len(deleted) == 1
    assert '#4' in deleted[0] and '答案錯誤' in deleted[0]
    assert '28\n' not in html                     # cannot open a deleted row
    assert '9 / 12 分' in _text(html)


def test_an_added_test_case_is_not_listed_and_only_the_teacher_gets_a_note(auth_client):
    take = _take()
    body = _hand_in(auth_client, take, _answer(take, _cases(take, 4)))
    _save_tests(auth_client, take, _editor_tests(take) + [{'input': '99\n', 'output': '198\n', 'hidden': False}])

    student = _student_page(auth_client, body)
    teacher = _teacher_page(auth_client, take, body)

    assert '198' not in student and '#5' not in student
    assert '交卷後新增了' not in _text(student)
    assert _header(student) == '答對 +12'
    assert '交卷後新增了 1 筆測資，這份答卷沒有評這些測資。' in _text(teacher)
    assert '#5' not in teacher


# ---- 未執行, no Judging, draft_source and compile errors ----

def test_a_case_that_was_not_run_shows_not_run_with_no_score(auth_client):
    take = _take()
    cases = _cases(take, 4)
    cases[2] = dict(_case(take, 2), outcome='aborted', time_ms=None)
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, cases)))

    assert '未執行' in _text(html)
    assert _header(html) == '部分通過 3/4 +9'


def test_no_judging_with_a_draft_shows_the_draft_open(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take,
                                               _answer(take, judged=False, draft_source='print("draft")\n')))
    text = _text(html)

    assert '這一題沒有送出評分，0 分。' in text
    assert '<span class="pc-line">print(&#34;draft&#34;)</span>' in html
    assert 'pc-result-draft' not in html          # not closed in a <details>
    assert _header(html) == '答錯 +0'


def test_no_judging_and_no_draft_says_no_code(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(take, judged=False)))

    assert '這一題沒有送出評分，0 分。' in _text(html)
    assert '沒有寫程式' in _text(html)


def test_a_different_draft_shows_under_the_judged_code_closed(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take,
                                               _answer(take, _cases(take, 4), draft_source='print("later")\n')))

    match = re.search(r'<details class="pc-result-draft">(.*?)</details>', html, re.S)
    assert match
    assert '交卷時編輯器中的程式碼（和評分時不同，不計分）' in match.group(1)
    assert 'later' in match.group(1)


def test_a_compile_error_shows_stderr_once_closed_and_no_rows(auth_client):
    take = _take()
    html = _student_page(auth_client, _hand_in(auth_client, take, _answer(
        take, compile_result={'ok': False, 'stderr': 'SyntaxError: bad line'})))

    assert html.count('SyntaxError: bad line') == 1
    assert re.search(r'<details class="pc-case-stderr">\s*<summary>[^<]*</summary>\s*<pre[^>]*>SyntaxError', html)
    assert 'class="pc-case"' not in html
    assert '編譯錯誤' in _text(html)
    assert _header(html) == '答錯 +0'


# ---- the 成績 page ----

def test_partly_passed_counts_in_most_missed_and_full_pass_does_not(auth_client):
    take = _take()
    _hand_in(auth_client, take, _answer(take, _cases(take, 4)), name='甲')
    _hand_in(auth_client, take, _answer(take, _cases(take, 3)), name='乙')

    response = auth_client.get(f"/api/quiz-bank/{take['bank_id']}/grades")
    missed = response.get_json()['most_missed']

    assert [(m['question_id'], m['wrong'], m['seen']) for m in missed] == [(take['question_id'], 1, 2)]
    assert missed[0]['question_type'] == 'program_code'
