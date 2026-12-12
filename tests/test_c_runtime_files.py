"""VC-184: the app serves unkernel and the tcc image itself, at URLs with a version, with long cache headers."""
import gzip
import os

import app as app_module
import program_code

UNKERNEL = '/runtime/unkernel/0.3.0-261211-8c60aa6/'


def image_url():
    return f'/runtime/c-image/{program_code.C_IMAGE_ID}/alpine-tcc.erofs'


def assert_long_cache(response):
    cache = response.headers['Cache-Control']
    assert 'max-age=31536000' in cache
    assert 'immutable' in cache
    assert 'public' in cache


def test_the_urls_have_the_versions():
    assert program_code.UNKERNEL_VERSION == '0.3.0-261211-8c60aa6'
    assert program_code.unkernel_module_url() == UNKERNEL + 'web.mjs'
    assert program_code.c_image_url() == image_url()
    assert program_code.C_IMAGE_ID.startswith('alpinetcc-3.24.4-')


def test_unkernel_modules_have_long_cache_headers_and_a_javascript_type(client):
    for name in ('web.mjs', '_chunks/core.mjs', '_chunks/client.mjs'):
        response = client.get(UNKERNEL + name)
        assert response.status_code == 200, name
        assert response.headers['Content-Type'].startswith('text/javascript'), name
        assert_long_cache(response)
        response.close()


def test_the_unkernel_wasm_is_sent_gzipped(client):
    response = client.get(UNKERNEL + 'unkernel.wasm', headers={'Accept-Encoding': 'gzip, deflate, br'})
    assert response.status_code == 200
    assert response.headers['Content-Type'] == 'application/wasm'
    assert response.headers['Content-Encoding'] == 'gzip'
    assert response.headers['Vary'] == 'Accept-Encoding'
    assert_long_cache(response)
    body = gzip.decompress(response.get_data())
    assert body[:4] == b'\0asm'


def test_the_unkernel_wasm_is_sent_plain_to_a_client_without_gzip(client):
    response = client.get(UNKERNEL + 'unkernel.wasm', headers={'Accept-Encoding': 'identity'})
    assert response.status_code == 200
    assert 'Content-Encoding' not in response.headers
    assert response.get_data()[:4] == b'\0asm'


def test_the_image_has_long_cache_headers_and_answers_a_range_request(client):
    response = client.get(image_url())
    assert response.status_code == 200
    assert_long_cache(response)
    response.close()
    part = client.get(image_url(), headers={'Range': 'bytes=0-7'})
    assert part.status_code == 206
    assert part.get_data() == b'KWDISTRO'


def test_the_image_header_has_the_id_of_its_url():
    path = os.path.join(app_module.app.root_path, 'vendor', 'c-image', program_code.C_IMAGE_ID, 'alpine-tcc.erofs')
    with open(path, 'rb') as f:
        header = f.read(128)
    assert header[:8] == b'KWDISTRO'
    assert header[64:128].rstrip(b'\0').decode() == program_code.C_IMAGE_ID


def test_other_versions_and_unknown_files_are_not_found(client):
    assert client.get('/runtime/unkernel/0.0.1/web.mjs').status_code == 404
    assert client.get(UNKERNEL + 'cli.mjs').status_code == 404
    assert client.get(UNKERNEL + '../../app.py').status_code == 404
    assert client.get('/runtime/c-image/alpinetcc-3.24.4-0000000000000000/alpine-tcc.erofs').status_code == 404
    assert client.get(f'/runtime/c-image/{program_code.C_IMAGE_ID}/other.erofs').status_code == 404


def test_the_editor_page_tells_the_editor_where_unkernel_and_the_image_are(auth_client):
    response = auth_client.get(f"/quiz-bank/{auth_client._ids['quiz_bank_id']}")
    page = response.get_data(as_text=True)
    assert f'data-unkernel-url="{UNKERNEL}web.mjs"' in page
    assert f'data-c-image-url="{image_url()}"' in page
