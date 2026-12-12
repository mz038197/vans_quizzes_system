"""Program-code questions (program_code): output normalization and digests.

The rules follow ADR 0016 and ADR 0017. static/js/runner/digest.mjs has the same
rules in JS; static/js/runner/digest_vectors.json keeps the two equal.
"""
import hashlib
import math
import re
import secrets

# Only the 6 ASCII white-space characters split tokens. U+3000 and other
# Unicode spaces are part of a token.
_ASCII_WHITESPACE = re.compile('[ \t\n\r\v\f]+')
_ASCII_UPPER_TO_LOWER = str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')


def normalize(text):
    """Return the tokens of text, A-Z lower-cased, joined by one space."""
    tokens = [t for t in _ASCII_WHITESPACE.split(text) if t]
    # Do not use str.lower(): it changes non-ASCII letters, and JS must give the same result.
    return ' '.join(tokens).translate(_ASCII_UPPER_TO_LOWER)


def digest(salt, text):
    """Return SHA-256(salt + "\\n" + normalize(text)) as lower-case hex."""
    return hashlib.sha256((salt + '\n' + normalize(text)).encode('utf-8')).hexdigest()


# ---- question_data (only this module reads the stored shape of a 程式題) ----
#
#     {"language": "python" | "c", "starter": "...", "reference_solution": "...", "time_limit_ms": 5000,
#      "salt": "<hex>", "tests": [{"id": "<hex>", "input": "...", "output": "...", "hidden": false,
#                                   "digest": "<hex>"}],
#      "explanation": "...", "image": {...},
#      "outputs_stale": true}   (only on a copy to another language, until the Teacher saves it)

LANGUAGES = {'python': 'Python', 'c': 'C'}
DEFAULT_TIME_LIMIT_MS = 5000
MIN_TIME_LIMIT_MS = 1000
MAX_TIME_LIMIT_MS = 30000


def data_error(data):
    """A message (in Chinese) when the data is not a usable 程式題, else None."""
    if not isinstance(data, dict) or data.get('language') not in LANGUAGES:
        return '請選擇語言：C 或 Python'
    solution = data.get('reference_solution')
    if not isinstance(solution, str) or not solution.strip():
        return '請填寫參考解答'
    if not isinstance(data.get('starter', ''), str):
        return '起始程式碼的格式不正確'
    limit = data.get('time_limit_ms', DEFAULT_TIME_LIMIT_MS)
    if isinstance(limit, bool) or not isinstance(limit, int) or not MIN_TIME_LIMIT_MS <= limit <= MAX_TIME_LIMIT_MS:
        return f'Case Time Limit 要是 {MIN_TIME_LIMIT_MS:,} 到 {MAX_TIME_LIMIT_MS:,} 的整數（ms）'
    tests = data.get('tests')
    if not isinstance(tests, list) or not tests:
        return '請加入至少一筆測資'
    for number, test in enumerate(tests, 1):
        if not isinstance(test, dict) or not isinstance(test.get('input'), str) \
                or not isinstance(test.get('output'), str) or not isinstance(test.get('hidden', False), bool):
            return f'第 {number} 筆測資的格式不正確'
    if all(test.get('hidden', False) for test in tests):
        return '至少要有一筆公開測資'
    return None


LANGUAGE_FIXED = '程式題存檔後不能改語言。請複製這一題，再選另一種語言'


def update_error(new_data, stored_data):
    """A message when new_data cannot replace the saved 程式題 stored_data, else None. The language stays."""
    stored_language = stored_data.get('language') if isinstance(stored_data, dict) else None
    if stored_language in LANGUAGES and new_data.get('language') != stored_language:
        return LANGUAGE_FIXED
    return None


def prepare_for_save(new_data, stored_data):
    """The data to store for checked new_data (see data_error).

    The server makes the salt, the test ids and the digests; it never uses the values that the browser sends.
    The salt of stored_data stays. A test keeps its id when the id is in stored_data (once); another test gets
    a new id. Each test gets digest(salt, output), for public and hidden tests the same.
    """
    stored_data = stored_data if isinstance(stored_data, dict) else {}
    salt = stored_data.get('salt') if isinstance(stored_data.get('salt'), str) and stored_data.get('salt') else None
    salt = salt or secrets.token_hex(16)
    unclaimed_stored_ids = {test.get('id') for test in stored_data.get('tests') or [] if isinstance(test, dict)}
    unclaimed_stored_ids.discard(None)
    tests = []
    for test in new_data['tests']:
        test_id = test.get('id')
        if test_id in unclaimed_stored_ids:
            unclaimed_stored_ids.discard(test_id)
        else:
            test_id = _new_test_id({t['id'] for t in tests} | unclaimed_stored_ids)
        tests.append({'id': test_id, 'input': test['input'], 'output': test['output'],
                      'hidden': bool(test.get('hidden', False)), 'digest': digest(salt, test['output'])})
    data = {
        'language': new_data['language'],
        'starter': new_data.get('starter') or '',
        'reference_solution': new_data['reference_solution'],
        'time_limit_ms': new_data.get('time_limit_ms', DEFAULT_TIME_LIMIT_MS),
        'salt': salt,
        'tests': tests,
    }
    for key in ('explanation', 'image'):
        if key in new_data:
            data[key] = new_data[key]
    return data


def copy_data(data, language=None):
    """The data for a copy of the 程式題 data: a new salt, new test ids and new digests.

    With a language that is not the language of data, the copy has that language, no starter code and no
    Reference Solution; it keeps the tests and marks the outputs as stale (the Teacher must make them again).
    """
    same_language = language is None or language == data.get('language')
    tests = [{'input': test.get('input', ''), 'output': test.get('output', ''), 'hidden': bool(test.get('hidden'))}
             for test in data.get('tests') or []]
    new_data = dict(data, tests=tests)
    if not same_language:
        new_data.update(language=language, starter='', reference_solution='')
    copy = prepare_for_save(new_data, None)
    if not same_language or data.get('outputs_stale'):
        copy['outputs_stale'] = True
    return copy


def _new_test_id(taken):
    while True:
        test_id = secrets.token_hex(6)
        if test_id not in taken:
            return test_id


def summary(data):
    """For the Quiz Bank page: {language: 'Python' | 'C', public: n, hidden: n, time_limit_ms: n}."""
    tests = data.get('tests') or []
    hidden = sum(1 for test in tests if test.get('hidden'))
    return {'language': LANGUAGES.get(data.get('language'), data.get('language')),
            'public': len(tests) - hidden, 'hidden': hidden,
            'time_limit_ms': data.get('time_limit_ms', DEFAULT_TIME_LIMIT_MS)}


def public_tests(data):
    """The public tests as [{input, output}], for print. Hidden tests are never in it."""
    return [{'input': test['input'], 'output': test['output']}
            for test in data.get('tests') or [] if not test.get('hidden')]


def editor_view(data):
    """What the question editor loads: the Teacher's fields and each test with its id (no salt, no digest).

    outputs_stale is True when the editor must ask the Teacher to make the expected outputs again.
    """
    return {
        'language': data.get('language'),
        'starter': data.get('starter') or '',
        'reference_solution': data.get('reference_solution') or '',
        'time_limit_ms': data.get('time_limit_ms', DEFAULT_TIME_LIMIT_MS),
        'outputs_stale': bool(data.get('outputs_stale')),
        'tests': [{'id': test.get('id'), 'input': test.get('input', ''), 'output': test.get('output', ''),
                   'hidden': bool(test.get('hidden'))} for test in data.get('tests') or []],
    }


def take_fields(data):
    """What the take page gets of a 程式題 (ADR 0017): no Reference Solution, no Test Case, no explanation."""
    return {
        'language': data.get('language'),
        'starter': data.get('starter') or '',
        'time_limit_ms': data.get('time_limit_ms', DEFAULT_TIME_LIMIT_MS),
        'salt': data.get('salt') or '',
    }


def take_tests(data):
    """The Test Cases for the take page (ADR 0017), in order.

    A public Test Case gives {id, hidden: False, input, output}; a hidden one gives {id, hidden: True, input,
    digest}. The output of a hidden Test Case never leaves the server.
    """
    result = []
    for test in data.get('tests') or []:
        if test.get('hidden'):
            result.append({'id': test.get('id'), 'hidden': True, 'input': test.get('input', ''),
                           'digest': test.get('digest', '')})
        else:
            result.append({'id': test.get('id'), 'hidden': False, 'input': test.get('input', ''),
                           'output': test.get('output', '')})
    return result


# ---- hand-in and score (ADR 0017) ----
#
# The browser sends {"language": "...", "judged": {"source": "...", "compile": {"ok": true} | {"ok": false,
# "stderr": "..."}, "cases": [{"id": "...", "outcome": "ok", "digest": "<hex>", "time_ms": 12}]} | null,
# "draft_source": "..."}. The Submission stores {"language": "...", "judged": {"judged_by": "browser",
# "source": "...", "compile": {...}, "cases": [{"id": "...", "verdict": "correct" | "compiler-error" | ... | null,
# "time_ms": 12 | null}]} | null, "draft_source": "..."}. It stores no digest and no stdout.

SOURCE_LIMIT_BYTES = 64 * 1024
STDERR_LIMIT_BYTES = 64 * 1024
# The browser says these, and the server takes them as sent: they can only make the score lower.
RUN_FAILURES = frozenset({'timelimit', 'output-limit', 'run-error'})
CORRECT = 'correct'
WRONG_ANSWER = 'wrong-answer'
COMPILER_ERROR = 'compiler-error'


class HandInError(ValueError):
    """The hand-in of a 程式題 cannot be stored. The message is for the student (Chinese)."""


def hand_in(data, raw_answer):
    """The answer to store for the hand-in raw_answer of the 程式題 data, or raise HandInError.

    The server decides each Verdict: outcome ok is correct only when the digest is the digest of the question.
    timelimit, output-limit and run-error stay; aborted and unknown values become null. On a compile failure
    every Test Case is compiler-error (GLOSSARY: a compile error is the Verdict of each Test Case). The cases follow the Test Cases of data, in order: a missing one is null, an
    unknown one is dropped. draft_source is stored only when it is not judged.source. A draft_source over
    SOURCE_LIMIT_BYTES is stored cut, not refused: it does not score, and a Time-up Hand-in must not fail.
    """
    language = data.get('language')
    if raw_answer is None:
        return {'language': language, 'judged': None}
    if not isinstance(raw_answer, dict):
        raise HandInError('程式題的答案格式不正確')
    if raw_answer.get('language') != language:
        raise HandInError('程式題的語言和題目不同')
    draft = raw_answer.get('draft_source')
    if draft is not None and not isinstance(draft, str):
        raise HandInError('程式題的答案格式不正確')
    if draft is not None:
        draft = _cut_to_bytes(draft, SOURCE_LIMIT_BYTES)
    judged = _judged(data, raw_answer.get('judged'))
    answer = {'language': language, 'judged': judged}
    if draft is not None and (judged is None or draft != judged['source']):
        answer['draft_source'] = draft
    return answer


def _check_source_size(text):
    if text is not None and len(text.encode('utf-8')) > SOURCE_LIMIT_BYTES:
        raise HandInError('程式碼超過 64 KiB，請縮短後再交卷')


def _judged(data, raw):
    if raw is None:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get('source'), str) \
            or not isinstance(raw.get('compile'), dict) or not isinstance(raw.get('cases', []), list):
        raise HandInError('程式題的評分結果格式不正確')
    _check_source_size(raw['source'])
    tests = [test for test in data.get('tests') or [] if isinstance(test, dict)]
    if raw['compile'].get('ok') is not True:
        stderr = raw['compile'].get('stderr')
        compile_result = {'ok': False, 'stderr': _cut_to_bytes(stderr if isinstance(stderr, str) else '',
                                                                STDERR_LIMIT_BYTES)}
        cases = [{'id': test.get('id'), 'verdict': COMPILER_ERROR, 'time_ms': None} for test in tests]
    else:
        compile_result = {'ok': True}
        sent = {}
        for case in raw.get('cases', []):
            if isinstance(case, dict) and isinstance(case.get('id'), str):
                sent.setdefault(case['id'], case)
        cases = [_stored_case(test, sent.get(test.get('id'))) for test in tests]
    return {'judged_by': 'browser', 'source': raw['source'], 'compile': compile_result, 'cases': cases}


def _stored_case(test, case):
    verdict = None
    if case is not None:
        outcome = case.get('outcome')
        if outcome == 'ok':
            verdict = CORRECT if case.get('digest') == test.get('digest') else WRONG_ANSWER
        elif outcome in RUN_FAILURES:
            verdict = outcome
    time_ms = case.get('time_ms') if case is not None and verdict is not None else None
    if isinstance(time_ms, float) and not math.isfinite(time_ms):
        # JSON NaN or Infinity: round() cannot take it.
        raise HandInError('程式題的評分結果格式不正確')
    if isinstance(time_ms, bool) or not isinstance(time_ms, (int, float)) or time_ms < 0:
        time_ms = None
    elif isinstance(time_ms, float):
        time_ms = round(time_ms)
    return {'id': test.get('id'), 'verdict': verdict, 'time_ms': time_ms}


def _cut_to_bytes(text, limit):
    data = text.encode('utf-8')
    if len(data) <= limit:
        return text
    return data[:limit].decode('utf-8', errors='ignore')


def _stored_cases(stored_answer):
    judged = stored_answer.get('judged') if isinstance(stored_answer, dict) else None
    cases = judged.get('cases') if isinstance(judged, dict) else None
    return cases if isinstance(cases, list) else []


def score(stored_answer, points):
    """points x the passed cases / the stored cases. Only the stored cases count (ADR 0017)."""
    cases = _stored_cases(stored_answer)
    if not cases:
        return 0
    passed = sum(1 for case in cases if isinstance(case, dict) and case.get('verdict') == CORRECT)
    return points * passed / len(cases)


def is_fully_correct(stored_answer):
    """True when every stored case is correct."""
    cases = _stored_cases(stored_answer)
    return bool(cases) and all(isinstance(case, dict) and case.get('verdict') == CORRECT for case in cases)


NOT_RUN_LABEL = '未執行'
VERDICT_LABELS = {
    'compiler-error': '編譯錯誤',
    'correct': '通過',
    'wrong-answer': '答案錯誤',
    'timelimit': '逾時',
    'output-limit': '輸出超過上限',
    'run-error': '執行錯誤',
}


def _row_time(verdict, time_ms):
    if time_ms is None:
        return '—'
    if verdict == 'timelimit':
        return f'超過 {time_ms} ms'
    return f'{time_ms} ms'


def result_view(data, stored_answer, points):
    """What the result page shows of one 程式題 answer (VC-188, ADR 0017).

    state is 'correct' (all passed), 'partial' (some passed) or 'wrong'. The rows follow the stored cases.
    A row of a public Test Case that still exists has its current input and expected output; a hidden or
    deleted one has none. added counts the Test Cases that the Submission did not judge (added later).
    """
    data = data if isinstance(data, dict) else {}
    answer = stored_answer if isinstance(stored_answer, dict) else {}
    judged = answer.get('judged') if isinstance(answer.get('judged'), dict) else None
    language = answer.get('language') or data.get('language')
    tests = {test.get('id'): test for test in data.get('tests') or [] if isinstance(test, dict)}
    cases = [case for case in _stored_cases(answer) if isinstance(case, dict)]
    passed = sum(1 for case in cases if case.get('verdict') == CORRECT)
    total = len(cases)
    state = 'correct' if is_fully_correct(answer) else ('partial' if passed else 'wrong')
    compile_result = judged.get('compile') if judged and isinstance(judged.get('compile'), dict) else {'ok': True}
    compile_error = None if compile_result.get('ok') is True else (compile_result.get('stderr') or '')
    rows = []
    if judged and compile_error is None:
        for number, case in enumerate(cases, 1):
            test = tests.get(case.get('id'))
            verdict = case.get('verdict')
            show_io = test is not None and not test.get('hidden')
            rows.append({
                'number': number,
                'hidden': bool(test.get('hidden')) if test is not None else False,
                'deleted': test is None,
                'verdict': verdict or 'none',
                'label': VERDICT_LABELS.get(verdict, NOT_RUN_LABEL),
                'time': _row_time(verdict, case.get('time_ms')),
                'input': test.get('input', '') if show_io else None,
                'output': test.get('output', '') if show_io else None,
            })
    judged_ids = {case.get('id') for case in cases}
    return {
        'state': state,
        'passed': passed,
        'total': total,
        'score': score(answer, points),
        'language': LANGUAGES.get(language, language or ''),
        'judged': judged is not None,
        'source': judged.get('source', '') if judged else '',
        'draft_source': answer.get('draft_source'),
        'compile_error': compile_error,
        'rows': rows,
        'added': sum(1 for test_id in tests if test_id not in judged_ids) if judged else 0,
        'reference_solution': data.get('reference_solution') or '',
    }


def hand_in_answers(questions, answers):
    """The hand-in {question id: answer} with each 程式題 answer as the Submission stores it.

    Every 程式題 of questions gets an answer (judged null when the browser sent none). Raise HandInError when
    one of them cannot be stored. Answers of other types stay.
    """
    result = dict(answers) if isinstance(answers, dict) else {}
    for question in questions:
        if question.question_type == 'program_code':
            name = str(question.id)
            result[name] = hand_in(question.stored_data(), result.get(name))
    return result


# ---- runtime files (served by this app, not by a CDN; spec VC-178) ----

PYODIDE_VERSION = '314.0.8'
# Only these files of the Pyodide npm package are in vendor/pyodide/<version>/ (the standard library only).
PYODIDE_FILES = frozenset({'pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip',
                           'pyodide-lock.json'})
# The URL has the version, so a browser can keep a file for one year without a check.
RUNTIME_MAX_AGE_SECONDS = 365 * 24 * 60 * 60
RUNTIME_CACHE_CONTROL = f'public, max-age={RUNTIME_MAX_AGE_SECONDS}, immutable'


# The CodeMirror 6 bundle of the take page (tools/codemirror/build.mjs writes static/js/vendor/codemirror/<version>/).
CODEMIRROR_VERSION = '6.44.3-1'
CODEMIRROR_FILE = 'codemirror.mjs'


def codemirror_url():
    """The URL of the CodeMirror 6 bundle, with the version."""
    return f'/runtime/codemirror/{CODEMIRROR_VERSION}/{CODEMIRROR_FILE}'


def pyodide_index_url():
    """The URL of the Pyodide folder (the indexURL of loadPyodide), with the version."""
    return f'/runtime/pyodide/{PYODIDE_VERSION}/'


# C (VC-184): unkernel (npm unkernel, only the browser module and its kernel) and the tcc image.
UNKERNEL_VERSION = '0.3.0-261211-8c60aa6'
# The files of vendor/unkernel/<version>/ that the browser loads. unkernel.wasm is stored as unkernel.wasm.gz.
UNKERNEL_FILES = frozenset({'web.mjs', '_chunks/core.mjs', '_chunks/client.mjs', 'unkernel.wasm'})
# The id of the image that tools/c_image/build.sh made: a hash of the image tree. It is the version in the URL.
C_IMAGE_ID = 'alpinetcc-3.24.4-21578b577e079118'
C_IMAGE_FILE = 'alpine-tcc.erofs'


def unkernel_module_url():
    """The URL of the browser module of unkernel, with the version. The module finds the other files next to it."""
    return f'/runtime/unkernel/{UNKERNEL_VERSION}/web.mjs'


def c_image_url():
    """The URL of the tcc image, with the image id."""
    return f'/runtime/c-image/{C_IMAGE_ID}/{C_IMAGE_FILE}'


# ---- C on the take page (VC-189) ----

# The C runtime needs JSPI (Chrome and Edge 137+). Without it, a C question shows this text and its 「執行」 and
# 「送出評分」 are off; the start page of a Quiz Bank with a C question shows it too (spec VC-178 story 36 and 39).
# static/js/runner/c_engine.mjs NO_JSPI_MESSAGE is the error of prepare('c'), also for the Teacher, so it has no 作答.
NO_JSPI_TAKE_MESSAGE = '這個瀏覽器不能執行 C 程式。請用新版 Chrome 或 Edge（137 版以上）作答'


def has_c_question(questions):
    """True when one of the questions (app.Question objects) is a 程式題 in C."""
    return any(question.question_type == 'program_code' and question.stored_data().get('language') == 'c'
               for question in questions)
