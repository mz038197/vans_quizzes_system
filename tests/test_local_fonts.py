"""HTTP seam: the fonts and the icons come from this site, not from another one (VC-743).

Pages, stylesheets and font files are read through the Flask test client.
"""

import re
from urllib.parse import quote, urljoin, urlsplit

import pytest

import app as app_module
from conftest import OWN_ORIGIN, live_code, make_bank, make_course, make_sheet_session, page_html

MATHJAX = 'https://cdn.jsdelivr.net/npm/mathjax@3/'  # the one thing that still comes from another site


@pytest.fixture
def pages(auth_client):
    """{path: html} of the pages of the Teacher and of the Student."""
    ids = auth_client._ids
    code = live_code(auth_client)
    result_url = auth_client.post(f'/api/quiz/{code}/submit', json={
        'student_name': '學生甲', 'student_email': '', 'quiz_bank_id': ids['quiz_bank_id'],
        'answers': {str(ids['question_id']): 'A'}}).get_json()['result_url']
    course_id = make_course()
    session_id = make_sheet_session(course_id, '小考', [(ids['quiz_bank_id'], None), (make_bank('第二份'), None)])
    with app_module.app.app_context():
        two_banks_code = app_module.db.session.get(app_module.ClassSession, session_id).code
    qb = ids['quiz_bank_id']
    paths = [
        '/', f'/dev/fake-router/authorize?redirect_uri={quote(OWN_ORIGIN + "/auth/callback")}',
        '/teacher-dashboard', '/quiz-banks', '/create-quiz-bank', f'/quiz-bank/{qb}',
        f'/quiz-bank/{qb}/submissions', f'/quiz-bank/{qb}/export-pdf',
        '/class-sessions', f'/class-sessions/{session_id}', f'/courses/{course_id}',
        f'/quiz/{code}', f'/quiz/{two_banks_code}', urlsplit(result_url).path,
    ]
    return {path: page_html(auth_client.get(path)) for path in paths}


def _loaded_urls(html):
    """What the browser loads for the page: each <link href> and each src."""
    return re.findall(r'<link\b[^>]*?\bhref="([^"]+)"', html) + re.findall(r'<[a-z]+\b[^>]*?\ssrc="([^"]+)"', html)


def _is_outside(url):
    return bool(urlsplit(url).netloc)


def _stylesheets(client, pages):
    """{path: css} of each stylesheet of this site that a page links."""
    links = {url for html in pages.values()
             for url in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html) if not _is_outside(url)}
    return {url: page_html(client.get(url)) for url in links}


def test_no_page_loads_a_font_or_an_icon_from_another_site(client, pages):
    for path, html in pages.items():
        outside = [url for url in _loaded_urls(html) if _is_outside(url) and not url.startswith(MATHJAX)]
        assert outside == [], path
        assert 'fonts.googleapis.com' not in html and 'fonts.gstatic.com' not in html, path
    for path, css in _stylesheets(client, pages).items():
        assert not re.search(r'(url\(|@import)\s*["\']?(https?:)?//', css), path


FONT_SIGNATURES = {  # the first bytes of a real file of each type
    'woff2': b'wOF2', 'woff': b'wOFF', 'ttf': b'\x00\x01\x00\x00', 'svg': b'<?xml',
}
FONT_FACES = {  # what the pages used before the files moved into the project
    'Poppins': {'500', '600', '700'},
    'Roboto': {'400', '500', '700'},
    'Inconsolata': {'400', '600', '700'},
    'Font Awesome 5 Free': {'400', '900'},  # regular and solid
    'Font Awesome 5 Brands': {'400'},
}


def _font_faces(client, pages):
    """[(family, weight, [path of each file], unicode-range)] of each @font-face that the pages load."""
    faces = []
    for sheet, css in _stylesheets(client, pages).items():
        for face in re.findall(r'@font-face\s*\{([^}]*)\}', css):
            family = re.search(r'font-family:\s*["\']?([^"\';]+)', face).group(1)
            weight = re.search(r'font-weight:\s*(\d+)', face).group(1)
            files = [urlsplit(urljoin(sheet, url)).path for url in re.findall(r'url\(["\']?([^"\')]+)', face)]
            characters = re.search(r'unicode-range:\s*([^;]+)', face)
            faces.append((family, weight, files, characters and characters.group(1)))
    return faces


def test_each_font_and_weight_comes_with_files_that_the_browser_can_read(client, pages):
    faces = _font_faces(client, pages)
    weights = {}
    for family, weight, files, _ in faces:
        weights.setdefault(family, set()).add(weight)
        assert files, (family, weight)
    assert weights == FONT_FACES  # also: no Chinese font file

    for path in {path for _, _, files, _ in faces for path in files}:
        response = client.get(path)
        assert response.status_code == 200, path
        data = response.get_data()
        extension = path.rsplit('.', 1)[-1]
        if extension == 'eot':
            assert int.from_bytes(data[:4], 'little') == len(data), path  # an EOT file starts with its own size
        else:
            assert data.startswith(FONT_SIGNATURES[extension]), path


def test_each_letter_has_a_font_file_for_each_weight(client, pages):
    """The files are split by character. A missing part shows as another font in the middle of a word."""
    def covered(family, character):
        for name, weight, _, characters in _font_faces(client, pages):
            for part in (characters or '').replace('U+', '').split(',') if name == family else []:
                first, _, last = part.strip().partition('-')
                if int(first, 16) <= ord(character) <= int(last or first, 16):
                    yield weight

    for family, characters in {'Poppins': 'A9éł', 'Roboto': 'A9éłθπЖạ≤→√', 'Inconsolata': 'A9éłạ'}.items():
        for character in characters:
            assert set(covered(family, character)) == FONT_FACES[family], (family, character)


@pytest.mark.parametrize('path, words', [
    ('poppins/v24/OFL.txt', ['Poppins', 'SIL Open Font License']),
    ('roboto/v51/OFL.txt', ['Roboto', 'SIL Open Font License']),
    ('inconsolata/v37/OFL.txt', ['Inconsolata', 'SIL Open Font License']),
    ('fontawesome-free/5.15.4/LICENSE.txt', ['Font Awesome Free License', 'SIL OFL 1.1']),
])
def test_each_font_has_its_license_next_to_it(client, path, words):
    text = page_html(client.get('/static/vendor/' + path))
    for word in words:
        assert word in text


def _font_list(css, token):
    return [name.strip(' \'"') for name in re.search(re.escape(token) + r':\s*([^;]+);', css).group(1).split(',')]


@pytest.mark.parametrize('token, first', [('--font', 'Roboto'), ('--display', 'Poppins'), ('--mono', 'Inconsolata')])
def test_each_font_list_names_the_chinese_fonts_of_the_computer(client, token, first):
    names = _font_list(page_html(client.get('/static/css/tokens.css')), token)
    assert names[0] == first
    chinese = names.index('Noto Sans TC')
    assert names[chinese + 1] == 'Microsoft JhengHei'
    generic = [names.index(name) for name in ('system-ui', 'sans-serif', 'monospace') if name in names]
    assert chinese + 1 < min(generic)  # a generic font has Chinese too, so it must come later


def test_the_wordmark_keeps_its_own_font_list(client):
    names = _font_list(page_html(client.get('/static/css/tokens.css')), '--wordmark')
    assert names == ['Segoe UI', '-apple-system', 'BlinkMacSystemFont', 'Roboto', 'sans-serif']  # ADR 0012
