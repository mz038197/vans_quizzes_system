"""HTTP seam: a 程式題 on the take page and its Test Case API (VC-185, ADR 0017).

The take page gets language, starter, time_limit_ms and salt. The Test Case API gives the public Test Cases with
their output and the hidden ones with their digest only. Neither ever gives the Reference Solution, the
explanation or the output of a hidden Test Case.
"""

import html
import json
import re

import app as app_module
import program_code
from conftest import make_bank, make_class_session

SOLUTION = 'SECRET_SOLUTION = int(input())\nprint(SECRET_SOLUTION * 2)\n'
HIDDEN_OUTPUT = 'HIDDEN-OUTPUT-4242'
WHY = 'SECRET-WHY-explanation'
DATA = {
    'language': 'python',
    'starter': 'n = int(input())\n',
    'reference_solution': SOLUTION,
    'time_limit_ms': 3000,
    'tests': [
        {'input': '3\n', 'output': '6\n', 'hidden': False},
        {'input': '2121\n', 'output': HIDDEN_OUTPUT + '\n', 'hidden': True},
    ],
    'explanation': WHY,
}


def _add_question(bank_id, data=DATA, title='PC', order_index=0):
    with app_module.app.app_context():
        question = app_module.Question(
            title=title, question_text='把 n 乘以 2', question_type='program_code', points=10,
            order_index=order_index, quiz_bank_id=bank_id, category='基礎',
            question_data=json.dumps(program_code.prepare_for_save(data, None)))
        app_module.db.session.add(question)
        app_module.db.session.commit()
        return question.id, question.stored_data()


def _fixed_take(**session_kwargs):
    bank_id = make_bank('Program Bank')
    question_id, stored = _add_question(bank_id)
    code = make_class_session({'quiz_bank_id': bank_id}, **session_kwargs)
    return code, bank_id, question_id, stored


def _page(client, url):
    response = client.get(url)
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def _program_views(page):
    return [json.loads(html.unescape(raw)) for raw in re.findall(r"data-program-code='([^']*)'", page)]


def _tests_url(code, bank_id, question_id):
    return f'/api/quiz/{code}/questions/{question_id}/tests?bank={bank_id}'


def test_take_page_gets_only_language_starter_time_limit_and_salt(client):
    code, bank_id, question_id, stored = _fixed_take()

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    views = _program_views(page)
    assert len(views) == 1
    view = views[0]
    assert view['language'] == 'python'
    assert view['starter'] == 'n = int(input())\n'
    assert view['time_limit_ms'] == 3000
    assert view['salt'] == stored['salt']
    assert set(view) == {'language', 'starter', 'time_limit_ms', 'salt'}
    assert f'data-tests-url="{_tests_url(code, bank_id, question_id)}"' in html.unescape(page)
    assert 'SECRET_SOLUTION' not in page
    assert HIDDEN_OUTPUT not in page
    assert WHY not in page
    # The page does not carry the Test Cases: the API gives them.
    assert '2121' not in page


def test_tests_api_gives_public_outputs_and_hidden_digests_only(client):
    code, bank_id, question_id, stored = _fixed_take()

    response = client.get(_tests_url(code, bank_id, question_id))

    assert response.status_code == 200, response.get_json()
    body = response.get_data(as_text=True)
    assert 'SECRET_SOLUTION' not in body
    assert HIDDEN_OUTPUT not in body
    assert WHY not in body
    public, hidden = stored['tests']
    assert response.get_json()['tests'] == [
        {'id': public['id'], 'hidden': False, 'input': '3\n', 'output': '6\n'},
        {'id': hidden['id'], 'hidden': True, 'input': '2121\n',
         'digest': program_code.digest(stored['salt'], HIDDEN_OUTPUT)},
    ]


def test_tests_api_refuses_a_question_of_another_quiz_bank(client):
    code, bank_id, _question_id, _stored = _fixed_take()
    other_question_id, _ = _add_question(make_bank('Other Bank'), title='Other')

    assert client.get(_tests_url(code, bank_id, other_question_id)).status_code == 404


def test_tests_api_refuses_a_quiz_bank_that_the_class_session_does_not_offer(client):
    code, _bank_id, _question_id, _stored = _fixed_take()
    other_bank_id = make_bank('Other Bank')
    other_question_id, _ = _add_question(other_bank_id, title='Other')

    assert client.get(_tests_url(code, other_bank_id, other_question_id)).status_code == 404


def test_tests_api_refuses_a_question_that_is_not_a_program_question(client):
    code, bank_id, _question_id, _stored = _fixed_take()
    with app_module.app.app_context():
        choice = app_module.Question(title='C', question_text='?', question_type='single_choice', points=1,
                                     order_index=1, quiz_bank_id=bank_id,
                                     question_data='{"options": ["A", "B"], "correct_answer": "A"}')
        app_module.db.session.add(choice)
        app_module.db.session.commit()
        choice_id = choice.id

    assert client.get(_tests_url(code, bank_id, choice_id)).status_code == 404


def test_tests_api_refuses_before_the_class_session_starts(client):
    code, bank_id, question_id, _stored = _fixed_take(starts_in=600, ends_in=3600)

    assert client.get(_tests_url(code, bank_id, question_id)).status_code == 403


def test_tests_api_refuses_after_the_class_session_ends(client):
    code, bank_id, question_id, _stored = _fixed_take(starts_in=-3600, ends_in=-600)

    response = client.get(_tests_url(code, bank_id, question_id))

    assert response.status_code == 403
    assert HIDDEN_OUTPUT not in response.get_data(as_text=True)


def test_tests_api_refuses_a_practice_question_that_the_draw_did_not_pick(client):
    bank_id = make_bank('Practice Bank')
    with app_module.app.app_context():
        bank = app_module.db.session.get(app_module.QuizBank, bank_id)
        bank.quiz_mode = 'practice'
        bank.session_question_count = 1
        bank.category_ratios = '{"基礎": 100}'
        app_module.db.session.commit()
    first_id, _ = _add_question(bank_id, title='P1')
    second_id, _ = _add_question(bank_id, title='P2', order_index=1)
    code = make_class_session({'quiz_bank_id': bank_id})

    assert client.get(_tests_url(code, bank_id, first_id)).status_code == 404  # no draw yet
    draw = client.post(f'/api/quiz/{code}/draw', json={'student_name': 'Student A'})
    assert draw.status_code == 200, draw.get_json()
    page = _page(client, draw.get_json()['redirect'])
    drawn = int(re.search(r'data-tests-url="/api/quiz/[^/]+/questions/(\d+)/tests', page).group(1))
    not_drawn = second_id if drawn == first_id else first_id

    assert client.get(_tests_url(code, bank_id, drawn)).status_code == 200
    assert client.get(_tests_url(code, bank_id, not_drawn)).status_code == 404


# ---- the editor bundle and the runner URLs on the take page ----

def test_codemirror_bundle_is_served_at_a_url_with_its_version_and_long_cache(client):
    url = program_code.codemirror_url()
    assert url == f'/runtime/codemirror/{program_code.CODEMIRROR_VERSION}/codemirror.mjs'

    response = client.get(url)

    assert response.status_code == 200
    assert response.headers['Content-Type'].startswith('text/javascript')
    assert response.headers['Cache-Control'] == program_code.RUNTIME_CACHE_CONTROL
    assert b'createCodeEditor' in response.data
    response.close()
    assert client.get('/runtime/codemirror/0.0.1/codemirror.mjs').status_code == 404
    assert client.get(f'/runtime/codemirror/{program_code.CODEMIRROR_VERSION}/other.mjs').status_code == 404


def test_take_page_with_a_program_question_says_where_the_editor_and_the_runner_are(client):
    code, bank_id, _question_id, _stored = _fixed_take()

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert f'data-codemirror-url="{program_code.codemirror_url()}"' in page
    assert 'data-runner-url="/static/js/runner/browser_runner.mjs"' in page
    assert f'data-pyodide-index-url="{program_code.pyodide_index_url()}"' in page


def test_take_page_without_a_program_question_loads_no_program_code_script(client):
    bank_id = make_bank('No Program')
    code = make_class_session({'quiz_bank_id': bank_id})

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert 'program_code_take' not in page


# ---- C questions and the browsers without JSPI (VC-189) ----

C_DATA = {
    'language': 'c',
    'starter': '#include <stdio.h>\nint main(void) { return 0; }\n',
    'reference_solution': '#include <stdio.h>\nint main(void) { int n; scanf("%d", &n); printf("%d\\n", n * 2); }\n',
    'time_limit_ms': 3000,
    'tests': [{'input': '3\n', 'output': '6\n', 'hidden': False}],
    'explanation': '',
}
NO_JSPI_WARNING = '這個瀏覽器不能執行 C 程式。請用新版 Chrome 或 Edge（137 版以上）作答'


def _practice_bank(*datas):
    bank_id = make_bank('Practice Bank')
    with app_module.app.app_context():
        bank = app_module.db.session.get(app_module.QuizBank, bank_id)
        bank.quiz_mode = 'practice'
        bank.session_question_count = 1
        bank.category_ratios = '{"基礎": 100}'
        app_module.db.session.commit()
    for index, data in enumerate(datas):
        _add_question(bank_id, data=data, title=f'P{index}', order_index=index)
    return bank_id


def test_take_page_with_a_c_question_says_where_the_c_runtime_is(client):
    bank_id = make_bank('C Bank')
    _add_question(bank_id, data=C_DATA)
    code = make_class_session({'quiz_bank_id': bank_id})

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert f'data-unkernel-url="{program_code.unkernel_module_url()}"' in page
    assert f'data-c-image-url="{program_code.c_image_url()}"' in page
    assert f'data-no-jspi-message="{NO_JSPI_WARNING}"' in page


def test_fixed_take_page_with_a_c_question_has_the_no_jspi_warning(client):
    bank_id = make_bank('C Bank')
    _add_question(bank_id)
    _add_question(bank_id, data=C_DATA, title='C', order_index=1)
    code = make_class_session({'quiz_bank_id': bank_id})

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert 'data-no-jspi-warning' in page
    assert page.count(NO_JSPI_WARNING) >= 1


def test_fixed_take_page_without_a_c_question_has_no_warning(client):
    code, bank_id, _question_id, _stored = _fixed_take()

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert 'data-no-jspi-warning' not in page   # the script tag still carries the text for a C question


def test_practice_start_page_with_a_c_question_has_the_no_jspi_warning(client):
    bank_id = _practice_bank(DATA, C_DATA)
    code = make_class_session({'quiz_bank_id': bank_id})

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert 'data-no-jspi-warning' in page
    assert NO_JSPI_WARNING in page


def test_practice_start_page_without_a_c_question_has_no_warning(client):
    bank_id = _practice_bank(DATA)
    code = make_class_session({'quiz_bank_id': bank_id})

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert 'data-no-jspi-warning' not in page
    assert NO_JSPI_WARNING not in page


def test_take_page_gives_the_program_script_the_take_key_and_the_take_state_module(client):
    # VC-187: the localStorage key program_<takeKey>_<question id> needs the take key of this Take.
    code, bank_id, _question_id, _stored = _fixed_take()

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert f'data-take-key="{code}-{bank_id}"' in page
    assert 'data-take-state-url="/static/js/runner/take_state.mjs"' in page


def test_take_page_gives_the_program_script_the_source_size_limit_of_the_server(client):
    # The take page warns about code over the limit that the server keeps at hand-in (64 KiB of UTF-8).
    code, bank_id, _question_id, _stored = _fixed_take()

    page = _page(client, f'/quiz/{code}?bank={bank_id}')

    assert f'data-source-limit-bytes="{64 * 1024}"' in page
