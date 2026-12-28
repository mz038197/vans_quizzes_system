"""HTTP seam: the VCQuiz wordmark, favicon and tab titles on the teacher, student and sign-in pages.

The wordmark follows the VCRouter one: a pixel glyph in place of the letter V, then "CQuiz".
The VCQuiz glyph is a tick with a blue node at the corner. The "i" is drawn, with a round blue dot.
Only the big wordmark on the sign-in page draws itself; the top bar wordmark is still.
"""

import re
import xml.dom.minidom

from conftest import live_code

# A screen reader gets the name as one word; the drawn and typed pieces are hidden from it.
WORDMARK = re.compile(r'<span class="sr-only">VCQuiz</span><span aria-hidden="true"><svg class="wm-v"[^>]*>.*?</svg>'
                      r'CQu<svg class="wm-i"[^>]*>.*?</svg>z</span>', re.S)


def _html(response):
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def _top_logo(html):
    start = html.index('class="top-logo"')
    return html[start:html.index('</header>', start)]


def _title(html):
    return re.search(r'<title>(.*?)</title>', html, re.S).group(1).strip()


def test_teacher_top_bar_shows_the_still_vcquiz_wordmark(auth_client):
    html = _html(auth_client.get('/teacher-dashboard'))

    logo = _top_logo(html)
    assert WORDMARK.search(logo)
    assert '<animate' not in logo
    assert '智慧題庫' not in html


def test_tick_reaches_above_the_letters_and_sits_on_the_baseline(auth_client):
    """The long arm goes 2 rows over the 14-row cap height, as the tail of the Q goes under the baseline.
    The bottom of the glyph box is row 14: the baseline."""
    logo = _top_logo(_html(auth_client.get('/teacher-dashboard')))

    svg = re.search(r'<svg class="wm-v" viewBox="0 (-?\d+) (\d+) (\d+)"[^>]*>(.*?)</svg>', logo, re.S)
    top, height = int(svg.group(1)), int(svg.group(3))
    rows = [int(y) for y in re.findall(r'<rect [^>]*y="(-?\d+)"', svg.group(4))]
    assert top == -2 and min(rows) == top
    assert top + height == 14


def test_the_i_has_a_round_blue_dot_level_with_the_top_of_the_tick(client):
    """The dot is as wide as the tick node (4 cells). A cell is 1/14 of the 0.72em cap height, so in the
    2048-units-per-em box of the i the diameter is 421 units and the top is 16 cells (1685) up."""
    logo = _top_logo(_html(client.get(f'/quiz/{live_code(client)}')))

    letter = re.search(r'<svg class="wm-i"[^>]*>(.*?)</svg>', logo, re.S).group(1)
    dot = re.search(r'<circle class="wm-dot" cx="(\d+)" cy="-(\d+)" r="(\d+)"', letter)
    cx, cy, r = map(int, dot.groups())
    cell = 2048 * 0.72 / 14
    assert abs(2 * r - 4 * cell) <= 1
    assert abs(cy + r - 16 * cell) <= 1
    stem_x, stem_width = map(int, re.search(r'<rect x="(\d+)" y="-\d+" width="(\d+)"', letter).groups())
    assert cx == stem_x + stem_width // 2
    css = _html(client.get('/static/css/app.css'))
    assert re.search(r'\.wm-node, \.wm-dot \{ fill: var\(--primary\); \}', css)


def test_student_top_bar_shows_the_still_vcquiz_wordmark(client):
    html = _html(client.get(f'/quiz/{live_code(client)}'))

    logo = _top_logo(html)
    assert WORDMARK.search(logo)
    assert '<animate' not in logo
    assert '智慧題庫' not in html


def test_sign_in_page_wordmark_draws_the_tick_with_no_name_under_it(client):
    html = _html(client.get('/'))

    brand = html[html.index('class="lp-brand"'):]
    brand = brand[:brand.index('</div>')]
    assert WORDMARK.search(brand)
    assert '<animate' in brand
    assert 'class="tick-still"' in brand  # the finished tick, for reduced motion
    assert '智慧題庫' not in html


def test_reduced_motion_shows_the_finished_tick_without_drawing(client):
    css = _html(client.get('/static/css/app.css')).replace('\r\n', '\n')

    blocks = re.findall(r'@media \(prefers-reduced-motion: reduce\) \{(.*?)\n\}', css, re.S)
    assert any(re.search(r'\.tick-pen \{ display: none; \}', b) and re.search(r'\.tick-still \{ display: inline; \}', b)
               for b in blocks)


def test_every_page_has_the_vcquiz_favicon(auth_client, client):
    link = '<link rel="icon" type="image/svg+xml" href="/static/img/favicon.svg">'
    assert link in _html(auth_client.get('/teacher-dashboard'))
    assert link in _html(client.get(f'/quiz/{live_code(client)}'))

    icon = client.get('/static/img/favicon.svg')
    assert icon.status_code == 200
    assert icon.mimetype == 'image/svg+xml'
    xml.dom.minidom.parseString(icon.data)  # a browser shows no icon for an SVG that is not well-formed XML


def test_favicon_node_has_the_primary_blue(client):
    """A favicon cannot read CSS variables, so its blue is a copy of the --primary token."""
    primary = re.search(r'--primary:\s*(#[0-9a-fA-F]{6})', _html(client.get('/static/css/tokens.css'))).group(1)
    node = re.search(r'<path [^>]*fill="(#[0-9a-fA-F]{6})"', _html(client.get('/static/img/favicon.svg'))).group(1)
    assert node.upper() == primary.upper()


def test_tab_title_is_the_page_name_then_vcquiz(auth_client):
    assert _title(_html(auth_client.get('/teacher-dashboard'))) == '教學儀表板 · VCQuiz'
    assert _title(_html(auth_client.get('/quiz-banks'))) == '題庫 · VCQuiz'
    assert _title(_html(auth_client.get('/class-sessions'))) == '課堂 · VCQuiz'


def test_sign_in_and_student_tab_titles_end_with_vcquiz(client):
    assert _title(_html(client.get('/'))) == '教師登入 · VCQuiz'
    assert _title(_html(client.get(f'/quiz/{live_code(client)}'))).endswith(' · VCQuiz')
