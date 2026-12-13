"""VC-201: each Teacher request asks the router's Teacher Classes whether the Teacher is still active."""
import pytest

import app as app_module
import teacher_auth
from conftest import TEACHER_ROUTER_ID, sign_in
from teacher_auth import TeacherStatus


class StubCheck:
    """Stands in for the router: answers one TeacherStatus and counts the questions."""

    def __init__(self, status):
        self.status = status
        self.asked = []

    def check(self, user_id):
        self.asked.append(user_id)
        return self.status


@pytest.fixture
def router_says(monkeypatch):
    def install(status):
        stub = StubCheck(status)
        monkeypatch.setattr(app_module.app.extensions['teacher_auth'], 'teacher_check', stub)
        return stub
    return install


def _teacher_cookie_cleared(response):
    return any(
        header.startswith(f'{teacher_auth.TEACHER_COOKIE}=;') and 'Max-Age=0' in header
        for header in response.headers.getlist('Set-Cookie')
    )


# --- the Teacher pages and APIs ---------------------------------------------

def test_disabled_teacher_on_a_page_is_signed_out(auth_client, router_says):
    stub = router_says(TeacherStatus.REVOKED)
    response = auth_client.get('/teacher-dashboard')
    assert response.status_code == 302
    assert response.headers['Location'].startswith(f'/?notice={teacher_auth.TEACHER_REVOKED}')
    assert _teacher_cookie_cleared(response)
    assert stub.asked == [TEACHER_ROUTER_ID]


def test_disabled_teacher_on_an_api_is_403_and_signed_out(auth_client, router_says):
    router_says(TeacherStatus.REVOKED)
    response = auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/submissions")
    assert response.status_code == 403
    assert response.get_json()['error'] == teacher_auth.TEACHER_REVOKED_NOTICE
    assert _teacher_cookie_cleared(response)


def test_disabled_teacher_cannot_write(auth_client, router_says):
    router_says(TeacherStatus.REVOKED)
    quiz_bank_id = auth_client._ids['quiz_bank_id']
    assert auth_client.delete(f'/api/quiz-bank/{quiz_bank_id}').status_code == 403
    with app_module.app.app_context():
        assert app_module.db.session.get(app_module.QuizBank, quiz_bank_id) is not None


def test_home_page_shows_the_signed_out_notice(client):
    html = client.get(f'/?notice={teacher_auth.TEACHER_REVOKED}').get_data(as_text=True)
    assert teacher_auth.TEACHER_REVOKED_NOTICE in html


def test_active_teacher_goes_on(auth_client, router_says):
    stub = router_says(TeacherStatus.ACTIVE)
    response = auth_client.get('/teacher-dashboard')
    assert response.status_code == 200
    assert not _teacher_cookie_cleared(response)
    assert stub.asked == [TEACHER_ROUTER_ID]


def test_router_down_keeps_the_teacher_signed_in(auth_client, router_says):
    router_says(TeacherStatus.UNAVAILABLE)
    page = auth_client.get('/teacher-dashboard')
    assert page.status_code == 302
    assert page.headers['Location'].startswith('/?error=router_unavailable')
    assert not _teacher_cookie_cleared(page)
    api = auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/submissions")
    assert api.status_code == 503
    assert api.get_json()['error'] == teacher_auth.ROUTER_UNAVAILABLE_NOTICE
    assert not _teacher_cookie_cleared(api)


def test_no_cookie_never_asks_the_router(client, router_says):
    stub = router_says(TeacherStatus.ACTIVE)
    assert client.get('/teacher-dashboard').status_code == 302
    assert stub.asked == []


def test_write_from_another_origin_never_asks_the_router(client, router_says):
    stub = router_says(TeacherStatus.ACTIVE)
    sign_in(client, TEACHER_ROUTER_ID)
    response = client.delete(f"/api/quiz-bank/{client._ids['quiz_bank_id']}",
                             headers={'Origin': 'https://club.vanscoding.com'})
    assert response.status_code == 403
    assert stub.asked == []


# --- RouterTeacherCheck: the router's Teacher Classes contract ----------------

ACCEPTED = b'{"accepted": true, "user_id": 42, "is_admin": false, "classes": []}'
REFUSED = '{"accepted": false, "reason": "not_a_teacher", "message": "此帳號不是教師或管理員"}'.encode()


class FakeRouter:
    """The router side of RouterTeacherCheck's `post`: plays back answers and records requests."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.requests = []

    def __call__(self, url, body, headers, timeout):
        self.requests.append({'url': url, 'body': body, 'headers': headers, 'timeout': timeout})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _router_check(router, clock=None):
    return teacher_auth.RouterTeacherCheck('https://ai.example/', 'service-secret', post=router,
                                           clock=clock or Clock())


def test_router_check_sends_the_user_id_with_the_service_credential():
    router = FakeRouter((200, ACCEPTED))
    assert _router_check(router).check(42) is TeacherStatus.ACTIVE
    sent = router.requests[0]
    assert sent['url'] == 'https://ai.example/internal/teacher-classes'
    assert sent['headers']['Authorization'] == 'Bearer service-secret'
    assert sent['body'] == b'{"user_id": 42}'
    assert sent['timeout'] == 3.0


def test_router_check_reads_a_refusal_as_revoked():
    assert _router_check(FakeRouter((200, REFUSED))).check(42) is TeacherStatus.REVOKED


@pytest.mark.parametrize('answer', [
    (401, b'{"error": {"code": "invalid_service_credential"}}'),
    (400, b'{}'),
    (500, b''),
    (429, b''),
    (200, b'not json'),
    (200, b'[]'),
    (200, b'{"accepted": "yes"}'),
    OSError('connection refused'),
    TimeoutError(),
])
def test_router_check_reads_anything_else_as_unavailable(answer):
    assert _router_check(FakeRouter(answer)).check(42) is TeacherStatus.UNAVAILABLE


def test_router_check_keeps_an_active_answer_for_sixty_seconds():
    router, clock = FakeRouter((200, ACCEPTED), (200, REFUSED)), Clock()
    check = _router_check(router, clock)
    assert check.check(42) is TeacherStatus.ACTIVE
    clock.now += 59
    assert check.check(42) is TeacherStatus.ACTIVE
    assert len(router.requests) == 1
    clock.now += 2
    assert check.check(42) is TeacherStatus.REVOKED
    assert len(router.requests) == 2


def test_router_check_keeps_each_teacher_apart():
    router = FakeRouter((200, ACCEPTED), (200, REFUSED))
    check = _router_check(router)
    assert check.check(42) is TeacherStatus.ACTIVE
    assert check.check(43) is TeacherStatus.REVOKED


def test_router_check_never_keeps_a_refusal_or_an_outage():
    router = FakeRouter((200, REFUSED), OSError('down'), (200, ACCEPTED))
    check = _router_check(router)
    assert check.check(42) is TeacherStatus.REVOKED
    assert check.check(42) is TeacherStatus.UNAVAILABLE
    assert check.check(42) is TeacherStatus.ACTIVE
    assert len(router.requests) == 3


def test_router_outage_does_not_stretch_an_old_active_answer():
    router, clock = FakeRouter((200, ACCEPTED), OSError('down'), (200, ACCEPTED)), Clock()
    check = _router_check(router, clock)
    assert check.check(42) is TeacherStatus.ACTIVE
    clock.now += 61
    assert check.check(42) is TeacherStatus.UNAVAILABLE
    assert check.check(42) is TeacherStatus.ACTIVE
    assert len(router.requests) == 3


# --- configuration ----------------------------------------------------------

def _fresh_app():
    from flask import Flask
    fresh = Flask(__name__)
    fresh.config['SECRET_KEY'] = 'x' * 40
    return fresh


def test_production_needs_the_service_credential():
    with pytest.raises(RuntimeError, match='ROUTER_SERVICE_CREDENTIAL'):
        teacher_auth.configure_teacher_auth(
            _fresh_app(), 'production', env={'QUIZZES_OAUTH_CLIENT_SECRET': 's'})


def test_production_asks_the_router_with_the_service_credential():
    settings = teacher_auth.configure_teacher_auth(
        _fresh_app(), 'production',
        env={'QUIZZES_OAUTH_CLIENT_SECRET': 's', 'ROUTER_SERVICE_CREDENTIAL': 'c'})
    assert isinstance(settings.teacher_check, teacher_auth.RouterTeacherCheck)
    assert settings.teacher_check.url == 'https://ai.vanscoding.com/internal/teacher-classes'


def test_development_with_the_fake_router_accepts_every_teacher():
    settings = teacher_auth.configure_teacher_auth(_fresh_app(), 'development', env={})
    assert settings.teacher_check.check(42) is TeacherStatus.ACTIVE


def test_development_with_a_real_router_asks_it_when_a_credential_is_set():
    settings = teacher_auth.configure_teacher_auth(
        _fresh_app(), 'development',
        env={'ROUTER_URL': 'http://localhost:8000', 'ROUTER_SERVICE_CREDENTIAL': 'c'})
    assert settings.teacher_check.url == 'http://localhost:8000/internal/teacher-classes'


def test_development_with_a_real_router_and_no_credential_skips_the_check():
    settings = teacher_auth.configure_teacher_auth(
        _fresh_app(), 'development', env={'ROUTER_URL': 'http://localhost:8000'})
    assert isinstance(settings.teacher_check, teacher_auth.AcceptAllTeacherCheck)


def test_router_check_reads_a_broken_answer_as_unavailable():
    import http.client
    assert _router_check(FakeRouter(http.client.IncompleteRead(b''))).check(42) is TeacherStatus.UNAVAILABLE
