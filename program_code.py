"""Program-code questions (program_code): output normalization and digests.

The rules follow ADR 0016 and ADR 0017. static/js/runner/digest.mjs has the same
rules in JS; static/js/runner/digest_vectors.json keeps the two equal.
"""
import hashlib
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
    free_ids = {test.get('id') for test in stored_data.get('tests') or [] if isinstance(test, dict)}
    free_ids.discard(None)
    tests = []
    for test in new_data['tests']:
        test_id = test.get('id')
        if test_id in free_ids:
            free_ids.discard(test_id)
        else:
            test_id = _new_test_id({t['id'] for t in tests} | free_ids)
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


# ---- runtime files (served by this app, not by a CDN; spec VC-178) ----

PYODIDE_VERSION = '314.0.8'
# Only these files of the Pyodide npm package are in vendor/pyodide/<version>/ (the standard library only).
PYODIDE_FILES = frozenset({'pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip',
                           'pyodide-lock.json'})
# The URL has the version, so a browser can keep a file for one year without a check.
RUNTIME_CACHE_CONTROL = 'public, max-age=31536000, immutable'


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
