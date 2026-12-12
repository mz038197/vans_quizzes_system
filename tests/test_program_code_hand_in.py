"""HTTP seam: the hand-in of a 程式題 (VC-186, ADR 0017).

The browser sends { language, judged: { source, compile, cases: [{ id, outcome, digest, time_ms }] } | null,
draft_source }. The server decides each Verdict from the digests, scores the question, and stores
{ language, judged: { judged_by, source, compile, cases: [{ id, verdict, time_ms }] } | null, draft_source? }.
"""

import json

import pytest

import app as app_module
import program_code
from conftest import make_bank, make_class_session

SOURCE = 'n = int(input())\nprint(n * 2)\n'
DATA = {
    'language': 'python',
    'starter': '',
    'reference_solution': SOURCE,
    'tests': [
        {'input': '1\n', 'output': '2\n', 'hidden': False},
        {'input': '2\n', 'output': '4\n', 'hidden': True},
        {'input': '3\n', 'output': '6\n', 'hidden': True},
        {'input': '4\n', 'output': '8\n', 'hidden': False},
    ],
}
POINTS = 12


def _take(data=DATA):
    bank_id = make_bank('Program Bank')
    with app_module.app.app_context():
        question = app_module.Question(
            title='PC', question_text='把 n 乘以 2', question_type='program_code', points=POINTS,
            order_index=0, quiz_bank_id=bank_id,
            question_data=json.dumps(program_code.prepare_for_save(data, None)))
        app_module.db.session.add(question)
        app_module.db.session.commit()
        question_id, stored = question.id, question.stored_data()
    code = make_class_session({'quiz_bank_id': bank_id})
    return {'code': code, 'bank_id': bank_id, 'question_id': question_id, 'stored': stored}


def _ok(stored, test_index, stdout, time_ms=10):
    """A case that the browser ran with outcome ok and the digest of stdout."""
    test = stored['tests'][test_index]
    return {'id': test['id'], 'outcome': 'ok', 'digest': program_code.digest(stored['salt'], stdout),
            'time_ms': time_ms}


def _right_cases(stored):
    return [_ok(stored, i, test['output'], time_ms=i + 1) for i, test in enumerate(stored['tests'])]


def _judged(cases, source=SOURCE, compile_result=None):
    return {'source': source, 'compile': compile_result or {'ok': True}, 'cases': cases}


def _post(client, take, answer):
    return client.post(f"/api/quiz/{take['code']}/submit", json={
        'student_name': '學生甲', 'quiz_bank_id': take['bank_id'],
        'answers': {str(take['question_id']): answer},
    })


def _hand_in(client, take, answer):
    response = _post(client, take, answer)
    assert response.status_code == 200, response.get_data(as_text=True)
    return _last_submission()


def _last_submission():
    with app_module.app.app_context():
        submission = app_module.Submission.query.order_by(app_module.Submission.id.desc()).first()
        if submission is None:
            return None
        return {'score': submission.score, 'total': submission.total_points,
                'answers': json.loads(submission.answers)}


def _stored_answer(submission, take):
    return submission['answers'][str(take['question_id'])]


def _verdicts(submission, take):
    return [c['verdict'] for c in _stored_answer(submission, take)['judged']['cases']]


# ---- the server decides the Verdict from the digests ----

def test_matching_digests_are_correct_and_score_full_points(client):
    take = _take()

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(_right_cases(take['stored'])),
                                         'draft_source': SOURCE})

    assert _verdicts(submission, take) == ['correct'] * 4
    assert submission['score'] == POINTS
    assert submission['total'] == POINTS


def test_ok_with_a_wrong_digest_is_wrong_answer(client):
    take = _take()
    stored = take['stored']
    cases = _right_cases(stored)
    cases[1] = _ok(stored, 1, '5\n')     # the browser says ok, but the output is wrong
    cases[2] = dict(cases[2], digest='0' * 64)

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(cases)})

    assert _verdicts(submission, take) == ['correct', 'wrong-answer', 'wrong-answer', 'correct']
    assert submission['score'] == POINTS * 2 / 4


def test_run_failures_stay_and_aborted_or_unknown_outcomes_are_null(client):
    take = _take()
    stored = take['stored']
    ids = [test['id'] for test in stored['tests']]
    cases = [
        {'id': ids[0], 'outcome': 'timelimit', 'digest': '', 'time_ms': 5000},
        {'id': ids[1], 'outcome': 'run-error', 'digest': '', 'time_ms': 3},
        {'id': ids[2], 'outcome': 'aborted', 'digest': '', 'time_ms': None},
        {'id': ids[3], 'outcome': 'correct', 'digest': stored['tests'][3]['digest'], 'time_ms': 4},
    ]

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(cases)})

    stored_cases = _stored_answer(submission, take)['judged']['cases']
    assert [(c['verdict'], c['time_ms']) for c in stored_cases] == [
        ('timelimit', 5000), ('run-error', 3), (None, None), (None, None)]
    assert submission['score'] == 0


def test_output_limit_stays(client):
    take = _take()
    cases = _right_cases(take['stored'])
    cases[0] = dict(cases[0], outcome='output-limit')

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(cases)})

    assert _verdicts(submission, take)[0] == 'output-limit'


def test_a_compile_error_scores_zero_with_compiler_error_cases_and_a_cut_stderr(client):
    take = _take()
    stderr = 'SyntaxError ' + 'é' * 40000   # 80 KiB of UTF-8

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(
        _right_cases(take['stored']), compile_result={'ok': False, 'stderr': stderr})})

    judged = _stored_answer(submission, take)['judged']
    assert judged['compile']['ok'] is False
    kept = judged['compile']['stderr']
    assert kept.startswith('SyntaxError ')
    assert len(kept.encode('utf-8')) <= 64 * 1024
    assert len(kept.encode('utf-8')) > 64 * 1024 - 4
    assert [c['verdict'] for c in judged['cases']] == ['compiler-error'] * 4
    assert [c['time_ms'] for c in judged['cases']] == [None] * 4
    assert submission['score'] == 0


def test_cases_follow_the_question_missing_are_null_and_unknown_are_dropped(client):
    take = _take()
    stored = take['stored']
    ids = [test['id'] for test in stored['tests']]
    cases = [
        _ok(stored, 3, '8\n', time_ms=7),
        {'id': 'not-a-test', 'outcome': 'ok', 'digest': '', 'time_ms': 1},
        _ok(stored, 0, '2\n', time_ms=5),
    ]

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(cases)})

    assert _stored_answer(submission, take)['judged']['cases'] == [
        {'id': ids[0], 'verdict': 'correct', 'time_ms': 5},
        {'id': ids[1], 'verdict': None, 'time_ms': None},
        {'id': ids[2], 'verdict': None, 'time_ms': None},
        {'id': ids[3], 'verdict': 'correct', 'time_ms': 7},
    ]
    assert submission['score'] == POINTS * 2 / 4


def test_no_judging_scores_zero(client):
    take = _take()

    submission = _hand_in(client, take, {'language': 'python', 'judged': None, 'draft_source': 'print(1)\n'})

    assert _stored_answer(submission, take) == {'language': 'python', 'judged': None, 'draft_source': 'print(1)\n'}
    assert submission['score'] == 0


def test_a_question_with_no_answer_is_stored_with_no_judging(client):
    take = _take()

    response = client.post(f"/api/quiz/{take['code']}/submit", json={
        'student_name': '學生甲', 'quiz_bank_id': take['bank_id'], 'answers': {}})

    assert response.status_code == 200
    submission = _last_submission()
    assert _stored_answer(submission, take) == {'language': 'python', 'judged': None}
    assert submission['score'] == 0


def test_the_score_is_the_share_of_passed_cases(client):
    take = _take()
    cases = _right_cases(take['stored'])
    cases[2] = dict(cases[2], outcome='timelimit')

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(cases)})

    assert submission['score'] == 9


# ---- a bad hand-in is refused and nothing is stored ----

def test_another_language_is_refused(client):
    take = _take()

    response = _post(client, take, {'language': 'c', 'judged': _judged(_right_cases(take['stored']))})

    assert response.status_code == 400
    assert '語言' in response.get_json()['error']
    assert _last_submission() is None


@pytest.mark.parametrize('time_ms', [float('nan'), float('inf'), float('-inf')])
def test_a_time_that_is_not_a_finite_number_is_refused(client, time_ms):
    take = _take()
    cases = _right_cases(take['stored'])
    cases[0] = dict(cases[0], time_ms=time_ms)

    response = _post(client, take, {'language': 'python', 'judged': _judged(cases)})

    assert response.status_code == 400
    assert '格式不正確' in response.get_json()['error']
    assert _last_submission() is None


def test_a_judged_source_over_64_kib_is_refused(client):
    take = _take()
    long_source = 'x' * (64 * 1024 + 1)

    response = _post(client, take, {'language': 'python', 'judged': _judged(
        _right_cases(take['stored']), source=long_source)})

    assert response.status_code == 400
    assert '64 KiB' in response.get_json()['error']
    assert _last_submission() is None


def test_a_draft_source_over_64_kib_is_stored_cut_and_the_judging_still_counts(client):
    # A Time-up Hand-in sends the editor as it is: an over-size draft must not refuse the whole Take.
    take = _take()
    long_source = 'a' + '中' * (22 * 1024)   # 66 KiB of UTF-8; the cut falls inside a character

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(_right_cases(take['stored'])),
                                         'draft_source': long_source})

    answer = _stored_answer(submission, take)
    kept = answer['draft_source']
    assert long_source.startswith(kept)
    assert 64 * 1024 - 3 < len(kept.encode('utf-8')) <= 64 * 1024
    assert answer['judged']['source'] == SOURCE
    assert _verdicts(submission, take) == ['correct'] * 4
    assert submission['score'] == submission['total']


def test_a_source_of_exactly_64_kib_is_stored(client):
    take = _take()

    _hand_in(client, take, {'language': 'python', 'judged': None, 'draft_source': 'x' * (64 * 1024)})


# ---- what the Submission stores ----

def test_the_stored_answer_has_no_digest_and_no_stdout(client):
    take = _take()
    cases = [dict(case, stdout='2\n', stderr='') for case in _right_cases(take['stored'])]

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(cases), 'draft_source': SOURCE})

    answer = _stored_answer(submission, take)
    assert answer == {
        'language': 'python',
        'judged': {'judged_by': 'browser', 'source': SOURCE, 'compile': {'ok': True},
                   'cases': [{'id': t['id'], 'verdict': 'correct', 'time_ms': i + 1}
                             for i, t in enumerate(take['stored']['tests'])]},
    }
    text = json.dumps(submission['answers'])
    assert 'digest' not in text
    assert 'stdout' not in text
    assert take['stored']['tests'][0]['digest'] not in text


def test_a_draft_source_that_differs_from_the_judged_source_is_stored(client):
    take = _take()

    submission = _hand_in(client, take, {'language': 'python', 'judged': _judged(_right_cases(take['stored'])),
                                         'draft_source': SOURCE + '# later\n'})

    assert _stored_answer(submission, take)['draft_source'] == SOURCE + '# later\n'


def test_the_take_page_loads_the_judging_module(client):
    take = _take()

    page = client.get(f"/quiz/{take['code']}?bank={take['bank_id']}").get_data(as_text=True)

    assert 'data-judging-url="/static/js/runner/judging.mjs"' in page
