"""HTTP seam: copy a 程式題 (program_code), with an optional new language (VC-182, ADR 0017)."""

import app as app_module
import program_code

GOOD = {
    'language': 'python',
    'starter': 'n = int(input())\n',
    'reference_solution': 'n = int(input())\nprint(n * 2)\n',
    'time_limit_ms': 2000,
    'explanation': '乘以 2',
    'tests': [
        {'input': '3\n', 'output': '6\n', 'hidden': False},
        {'input': '50\n', 'output': '100\n', 'hidden': True},
    ],
}


def _created_id(client):
    response = client.post(f"/api/quiz-bank/{client._ids['quiz_bank_id']}/questions", json={
        'title': 'PC', 'question_text': '把 n 乘以 2', 'question_type': 'program_code', 'points': 10,
        'category': '迴圈', 'question_data': GOOD})
    assert response.status_code == 200, response.get_json()
    return response.get_json()['question_id']


def _stored(question_id):
    with app_module.app.app_context():
        return app_module.db.session.get(app_module.Question, question_id).stored_data()


def _copy(client, question_id, **body):
    return client.post(f'/api/question/{question_id}/copy', json=body) if body \
        else client.post(f'/api/question/{question_id}/copy')


def _copied_id(client, question_id, **body):
    response = _copy(client, question_id, **body)
    assert response.status_code == 200, response.get_json()
    return response.get_json()['question_id']


def _editor_view(client, question_id):
    response = client.get(f"/api/quiz-bank/{client._ids['quiz_bank_id']}/questions")
    assert response.status_code == 200
    return {q['id']: q for q in response.get_json()}[question_id]['program_code']


def test_copy_without_language_keeps_the_language_with_a_new_salt_ids_and_digests(auth_client):
    source_id = _created_id(auth_client)
    source = _stored(source_id)

    copy = _stored(_copied_id(auth_client, source_id))

    assert copy['language'] == 'python'
    assert copy['starter'] == GOOD['starter']
    assert copy['reference_solution'] == GOOD['reference_solution']
    assert copy['time_limit_ms'] == 2000
    assert copy['explanation'] == '乘以 2'
    assert copy['salt'] and copy['salt'] != source['salt']
    assert [(t['input'], t['output'], t['hidden']) for t in copy['tests']] == [
        ('3\n', '6\n', False), ('50\n', '100\n', True)]
    assert not {t['id'] for t in copy['tests']} & {t['id'] for t in source['tests']}
    assert all(t['id'] for t in copy['tests'])
    assert [t['digest'] for t in copy['tests']] == [
        program_code.digest(copy['salt'], '6\n'), program_code.digest(copy['salt'], '100\n')]


def test_copy_to_another_language_clears_the_code_and_keeps_the_tests(auth_client):
    source_id = _created_id(auth_client)

    copy_id = _copied_id(auth_client, source_id, language='c')
    copy = _stored(copy_id)

    assert copy['language'] == 'c'
    assert copy['starter'] == ''
    assert copy['reference_solution'] == ''
    assert copy['time_limit_ms'] == 2000
    assert [(t['input'], t['output'], t['hidden']) for t in copy['tests']] == [
        ('3\n', '6\n', False), ('50\n', '100\n', True)]
    assert [t['digest'] for t in copy['tests']] == [
        program_code.digest(copy['salt'], '6\n'), program_code.digest(copy['salt'], '100\n')]
    assert _stored(source_id)['language'] == 'python'


def test_the_editor_asks_to_make_the_outputs_again_only_after_a_language_change(auth_client):
    source_id = _created_id(auth_client)
    same_id = _copied_id(auth_client, source_id, language='python')
    other_id = _copied_id(auth_client, source_id, language='c')

    assert _editor_view(auth_client, source_id)['outputs_stale'] is False
    assert _editor_view(auth_client, same_id)['outputs_stale'] is False
    assert _editor_view(auth_client, other_id)['outputs_stale'] is True


def test_saving_the_copy_removes_the_mark(auth_client):
    copy_id = _copied_id(auth_client, _created_id(auth_client), language='c')
    data = dict(GOOD, language='c', reference_solution='int main(){return 0;}\n', tests=[
        dict(test, id=view_test['id'])
        for test, view_test in zip(GOOD['tests'], _editor_view(auth_client, copy_id)['tests'])])

    response = auth_client.put(f'/api/question/{copy_id}', json={'question_type': 'program_code', 'question_data': data})

    assert response.status_code == 200, response.get_json()
    assert _editor_view(auth_client, copy_id)['outputs_stale'] is False


def test_copy_refuses_an_unknown_language(auth_client):
    source_id = _created_id(auth_client)

    response = _copy(auth_client, source_id, language='java')

    assert response.status_code == 400
    assert '語言' in response.get_json()['error']


def test_the_copy_button_of_a_program_code_question_lets_the_teacher_choose_the_language(auth_client):
    source_id = _created_id(auth_client)

    page = auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}").get_data(as_text=True)

    assert f"copyQuestion({source_id}, 'python')" in page
    assert f"copyQuestion({auth_client._ids['question_id']})" in page
