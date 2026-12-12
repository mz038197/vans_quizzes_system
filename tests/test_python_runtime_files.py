"""VC-183: the app serves the Pyodide files itself, at a URL with the version, with long cache headers."""
import app as app_module
import program_code

PYODIDE = '/runtime/pyodide/314.0.8/'


def test_pyodide_version_is_in_the_url():
    assert program_code.PYODIDE_VERSION == '314.0.8'
    assert program_code.pyodide_index_url() == PYODIDE


def test_pyodide_files_have_long_cache_headers(client):
    for name in ('pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip', 'pyodide-lock.json'):
        response = client.get(PYODIDE + name)
        assert response.status_code == 200, name
        cache = response.headers['Cache-Control']
        assert 'max-age=31536000' in cache, name
        assert 'immutable' in cache, name
        assert 'public' in cache, name
        response.close()


def test_wasm_has_the_wasm_content_type(client):
    response = client.get(PYODIDE + 'pyodide.asm.wasm')
    assert response.headers['Content-Type'] == 'application/wasm'
    response.close()


def test_module_files_have_a_javascript_content_type(client):
    response = client.get(PYODIDE + 'pyodide.mjs')
    assert response.headers['Content-Type'].startswith('text/javascript')
    response.close()


def test_other_version_is_not_found(client):
    assert client.get('/runtime/pyodide/0.0.1/pyodide.mjs').status_code == 404


def test_unknown_file_is_not_found(client):
    assert client.get(PYODIDE + 'nothing.js').status_code == 404
    assert client.get(PYODIDE + '../../app.py').status_code == 404


def test_runner_worker_files_are_served():
    # The worker and the engine are plain static files next to run.mjs.
    with app_module.app.test_client() as c:
        for name in ('python_engine.mjs', 'python_worker.mjs', 'python_case.mjs'):
            response = c.get('/static/js/runner/' + name)
            assert response.status_code == 200, name
            response.close()


def test_the_editor_page_tells_the_editor_where_the_runner_and_pyodide_are(auth_client):
    response = auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}")
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'data-pyodide-index-url="/runtime/pyodide/314.0.8/"' in page
    assert 'data-runner-url="/static/js/runner/browser_runner.mjs"' in page
