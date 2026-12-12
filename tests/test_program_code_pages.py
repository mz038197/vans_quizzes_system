"""HTTP seam: 程式題 (program_code) on create and update, the Quiz Bank page and the PDF (VC-180, ADR 0017)."""

import copy
import json

import app as app_module
import program_code

GOOD = {
    'language': 'python',
    'starter': 'n = int(input())\n',
    'reference_solution': 'n = int(input())\nprint(n * 2)\n',
    'tests': [
        {'input': '3\n', 'output': '6\n', 'hidden': False},
        {'input': '50\n', 'output': '100\n', 'hidden': True},
    ],
}


def _good(**changes):
    data = copy.deepcopy(GOOD)
    data.update(changes)
    return data


def _payload(data):
    return {'title': 'PC', 'question_text': '把 n 乘以 2', 'question_type': 'program_code', 'points': 10,
            'category': '迴圈', 'question_data': data}


def _create(client, data):
    return client.post(f"/api/quiz-bank/{client._ids['quiz_bank_id']}/questions", json=_payload(data))


def _stored(question_id):
    with app_module.app.app_context():
        return app_module.db.session.get(app_module.Question, question_id).stored_data()


def _created_id(client, data=GOOD):
    response = _create(client, data)
    assert response.status_code == 200, response.get_json()
    return response.get_json()['question_id']


def _html(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


# ---- create ----

def test_create_saves_good_data_with_the_default_time_limit(auth_client):
    stored = _stored(_created_id(auth_client))

    assert stored['language'] == 'python'
    assert stored['reference_solution'] == GOOD['reference_solution']
    assert stored['starter'] == GOOD['starter']
    assert stored['time_limit_ms'] == 5000
    assert [(t['input'], t['output'], t['hidden']) for t in stored['tests']] == [
        ('3\n', '6\n', False), ('50\n', '100\n', True)]


BAD = {
    'no reference solution': _good(reference_solution='  \n'),
    'reference solution missing': {k: v for k, v in GOOD.items() if k != 'reference_solution'},
    'no tests': _good(tests=[]),
    'no public test': _good(tests=[dict(test, hidden=True) for test in GOOD['tests']]),
    'time limit too short': _good(time_limit_ms=999),
    'time limit too long': _good(time_limit_ms=30001),
    'time limit not a whole number': _good(time_limit_ms=1500.5),
    'time limit as text': _good(time_limit_ms='5000'),
    'unknown language': _good(language='java'),
    'output not text': _good(tests=[{'input': '1\n', 'output': 2, 'hidden': False}]),
}


def test_create_refuses_bad_data_with_a_chinese_message(auth_client):
    for name, data in BAD.items():
        response = _create(auth_client, data)
        assert response.status_code == 400, name
        message = response.get_json()['error']
        assert any('\u4e00' <= ch <= '\u9fff' for ch in message), (name, message)


def test_create_accepts_the_time_limit_bounds_and_empty_text(auth_client):
    low = _stored(_created_id(auth_client, _good(time_limit_ms=1000)))
    high = _stored(_created_id(auth_client, _good(time_limit_ms=30000, language='c', starter='',
                                                  tests=[{'input': '', 'output': '', 'hidden': False}])))

    assert (low['time_limit_ms'], high['time_limit_ms']) == (1000, 30000)
    assert high['tests'][0]['input'] == '' and high['starter'] == ''


# ---- salt, test ids and digests (ADR 0017) ----

def _update(client, question_id, data):
    return client.put(f'/api/question/{question_id}', json=_payload(data))


def test_the_server_makes_a_salt_once_and_keeps_it_on_a_later_save(auth_client):
    question_id = _created_id(auth_client, _good(salt='from-the-browser'))
    first = _stored(question_id)['salt']

    response = _update(auth_client, question_id, _good(salt='other', reference_solution='print(int(input()) * 2)'))

    assert response.status_code == 200, response.get_json()
    assert first and first != 'from-the-browser'
    assert _stored(question_id)['salt'] == first


def test_each_test_gets_an_id_that_stays_when_its_content_changes(auth_client):
    question_id = _created_id(auth_client)
    ids = [test['id'] for test in _stored(question_id)['tests']]
    assert len(set(ids)) == 2 and all(ids)

    changed = _good(tests=[
        {'id': ids[1], 'input': '7\n', 'output': '14\n', 'hidden': True},
        {'id': ids[0], 'input': '4\n', 'output': '8\n', 'hidden': False},
        {'input': '0\n', 'output': '0\n', 'hidden': False},
        {'id': 'not-a-stored-id', 'input': '1\n', 'output': '2\n', 'hidden': False},
        {'id': ids[0], 'input': '2\n', 'output': '4\n', 'hidden': False},
    ])
    assert _update(auth_client, question_id, changed).status_code == 200

    new_ids = [test['id'] for test in _stored(question_id)['tests']]
    assert new_ids[:2] == [ids[1], ids[0]]
    assert len(set(new_ids)) == 5
    assert 'not-a-stored-id' not in new_ids


def test_the_server_computes_each_digest_and_ignores_the_browser_digest(auth_client):
    question_id = _created_id(auth_client, _good(tests=[
        {'input': '3\n', 'output': '6\n', 'hidden': False, 'digest': 'f' * 64},
        {'input': '50\n', 'output': ' 100 \r\n', 'hidden': True, 'digest': 'f' * 64},
    ]))

    stored = _stored(question_id)
    # Known digests: SHA-256(salt + "\n" + normalized output), computed by hand for the stored salt.
    import hashlib
    expect = [hashlib.sha256((stored['salt'] + '\n' + text).encode()).hexdigest() for text in ('6', '100')]
    assert [test['digest'] for test in stored['tests']] == expect


def test_update_refuses_a_new_language_and_keeps_the_question(auth_client):
    question_id = _created_id(auth_client)

    response = _update(auth_client, question_id, _good(language='c', reference_solution='int main(){}'))

    assert response.status_code == 400
    assert '語言' in response.get_json()['error']
    stored = _stored(question_id)
    assert stored['language'] == 'python' and stored['reference_solution'] == GOOD['reference_solution']


# ---- request size: 16 MiB for 程式題, 4 MiB for the rest ----

MIB = 1024 * 1024


def _big_tests(total_bytes):
    return [{'input': 'x' * (total_bytes // 2), 'output': 'y' * (total_bytes // 2), 'hidden': False}]


def test_a_program_question_over_4_mib_can_be_created_and_updated(auth_client):
    question_id = _created_id(auth_client, _good(tests=_big_tests(5 * MIB)))

    response = _update(auth_client, question_id, _good(tests=_big_tests(15 * MIB)))

    assert response.status_code == 200, response.status_code
    assert len(_stored(question_id)['tests'][0]['input']) == 15 * MIB // 2


def test_a_program_question_over_16_mib_is_refused(auth_client):
    response = _create(auth_client, _good(tests=_big_tests(17 * MIB)))

    assert response.status_code == 413
    assert '16 MB' in response.get_json()['error']


def test_other_question_types_and_paths_stay_at_4_mib(auth_client):
    bank = auth_client._ids['quiz_bank_id']
    big = 'x' * (5 * MIB)
    other = {'title': 'T', 'question_text': big, 'question_type': 'fill_blank', 'points': 1,
             'question_data': {'correct_answer': 'a'}}

    created = auth_client.post(f'/api/quiz-bank/{bank}/questions', json=other)
    updated = auth_client.put(f"/api/question/{auth_client._ids['question_id']}", json=other)
    settings = auth_client.put(f'/api/quiz-bank/{bank}/practice-config', json={'padding': big})

    assert (created.status_code, updated.status_code, settings.status_code) == (413, 413, 413)
    assert created.get_json()['error'] == '檔案太大，最多 4 MB'


# ---- Quiz Bank page and PDF ----

PRINTED = _good(
    starter='STARTER_MARK = 1\n',
    reference_solution='REFERENCE_MARK = 2\n',
    time_limit_ms=7000,
    tests=[
        {'input': 'PUBLIC_IN_1\n', 'output': 'PUBLIC_OUT_1\n', 'hidden': False},
        {'input': 'HIDDEN_IN\n', 'output': 'HIDDEN_OUT\n', 'hidden': True},
        {'input': 'PUBLIC_IN_2 < 3\n', 'output': 'PUBLIC_OUT_2\n', 'hidden': False},
        {'input': 'HIDDEN_IN_B\n', 'output': 'HIDDEN_OUT_B\n', 'hidden': True},
        {'input': 'HIDDEN_IN_C\n', 'output': 'HIDDEN_OUT_C\n', 'hidden': True},
    ])


def test_the_quiz_bank_page_shows_the_language_the_test_counts_and_the_time_limit(auth_client):
    _created_id(auth_client, PRINTED)

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}"))

    summary = page[page.index('pc-summary'):][:600]
    assert 'Python' in summary
    assert '公開測資 2 筆' in summary and '隱藏測資 3 筆' in summary
    assert '7,000 ms' in summary
    assert '程式題' in page


def test_the_pdf_prints_the_statement_language_and_public_tests_only(auth_client):
    _created_id(auth_client, PRINTED)

    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}/export-pdf"))

    assert '把 n 乘以 2' in page and 'Python' in page
    assert 'PUBLIC_IN_1' in page and 'PUBLIC_OUT_1' in page and 'PUBLIC_IN_2 &lt; 3' in page
    assert '公開測資 1' in page and '公開測資 2' in page
    assert '範例' not in page   # GLOSSARY: Test Case, not 範例
    for secret in ('HIDDEN_IN', 'HIDDEN_OUT', 'REFERENCE_MARK', 'STARTER_MARK'):
        assert secret not in page, secret


# ---- the question editor ----

def test_the_question_api_gives_the_editor_the_fields_and_test_ids(auth_client):
    question_id = _created_id(auth_client)
    stored = _stored(question_id)

    listed = {q['id']: q for q in auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/questions").get_json()}

    assert listed[question_id]['program_code'] == {
        'language': 'python', 'starter': GOOD['starter'], 'reference_solution': GOOD['reference_solution'],
        'time_limit_ms': 5000, 'outputs_stale': False,
        'tests': [{'id': stored['tests'][0]['id'], 'input': '3\n', 'output': '6\n', 'hidden': False},
                  {'id': stored['tests'][1]['id'], 'input': '50\n', 'output': '100\n', 'hidden': True}],
    }


def test_the_editor_page_has_the_program_code_editor(auth_client):
    page = _html(auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}"))

    assert '<option value="program_code">程式題</option>' in page
    assert 'js/program_code_editor.js' in page
