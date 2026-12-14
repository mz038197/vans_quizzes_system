"""VC-201: each Teacher request asks the router's Teacher Classes whether the Teacher is still active."""
import json

import pytest

import app as app_module
import teacher_auth
from conftest import ROUTER_CONTRACTS, ROUTER_SIGN_IN_ID, TEACHER_ROUTER_ID, sign_in, teacher_cookie_cleared
from teacher_auth import TeacherStatus


class StubCheck:
    """Stands in for the router: answers one TeacherStatus and counts the questions."""

    def __init__(self, status):
        self.status = status
        self.asked = []

    def check(self, user_id, sid):
        self.asked.append((user_id, sid))
        return self.status


@pytest.fixture
def router_says(monkeypatch):
    def install(status):
        stub = StubCheck(status)
        monkeypatch.setattr(app_module.app.extensions['teacher_auth'], 'teacher_check', stub)
        return stub
    return install


# --- the Teacher pages and APIs ---------------------------------------------

def test_disabled_teacher_on_a_page_is_signed_out(auth_client, router_says):
    stub = router_says(TeacherStatus.REVOKED)
    response = auth_client.get('/teacher-dashboard')
    assert response.status_code == 302
    assert response.headers['Location'].startswith(f'/?notice={teacher_auth.TEACHER_REVOKED}')
    assert teacher_cookie_cleared(response)
    assert stub.asked == [(TEACHER_ROUTER_ID, ROUTER_SIGN_IN_ID)]


def test_disabled_teacher_on_an_api_is_403_and_signed_out(auth_client, router_says):
    router_says(TeacherStatus.REVOKED)
    response = auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/submissions")
    assert response.status_code == 403
    assert response.get_json()['error'] == teacher_auth.TEACHER_REVOKED_NOTICE
    assert teacher_cookie_cleared(response)


def test_disabled_teacher_cannot_write(auth_client, router_says):
    router_says(TeacherStatus.REVOKED)
    quiz_bank_id = auth_client._ids['quiz_bank_id']
    assert auth_client.delete(f'/api/quiz-bank/{quiz_bank_id}').status_code == 403
    with app_module.app.app_context():
        assert app_module.db.session.get(app_module.QuizBank, quiz_bank_id) is not None


def test_ended_router_sign_in_on_a_page_signs_the_teacher_out(auth_client, router_says):
    """A sign-out anywhere ends the Router Sign-in; the next check signs this site out too (router ADR 0114)."""
    router_says(TeacherStatus.SIGNED_OUT)
    response = auth_client.get('/teacher-dashboard')
    assert response.status_code == 302
    assert response.headers['Location'].startswith(f'/?notice={teacher_auth.SIGNED_OUT}')
    assert teacher_cookie_cleared(response)


def test_ended_router_sign_in_on_an_api_is_401_and_signed_out(auth_client, router_says):
    router_says(TeacherStatus.SIGNED_OUT)
    response = auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/submissions")
    assert response.status_code == 401
    assert response.get_json()['error'] == teacher_auth.SIGNED_OUT_NOTICE
    assert teacher_cookie_cleared(response)


def test_home_page_shows_the_router_sign_in_ended_notice(client):
    html = client.get(f'/?notice={teacher_auth.SIGNED_OUT}').get_data(as_text=True)
    assert teacher_auth.SIGNED_OUT_NOTICE in html


def _cookie_without_sid():
    with app_module.app.test_request_context():
        return teacher_auth._serializer(teacher_auth.TEACHER_COOKIE_SALT).dumps(
            {'uid': TEACHER_ROUTER_ID, 'name': '測試老師'})


def test_cookie_without_sid_on_a_page_is_signed_out_and_cleared(client, router_says):
    """A Teacher cookie from before router ADR 0114 has no sid, so it counts as signed out."""
    stub = router_says(TeacherStatus.ACTIVE)
    client.set_cookie(teacher_auth.TEACHER_COOKIE, _cookie_without_sid())
    response = client.get('/teacher-dashboard')
    assert response.status_code == 302
    assert response.headers['Location'].startswith(f'/?notice={teacher_auth.SIGNED_OUT}')
    assert teacher_cookie_cleared(response)
    assert stub.asked == []


def test_cookie_without_sid_on_an_api_is_401_and_cleared(client, router_says):
    stub = router_says(TeacherStatus.ACTIVE)
    client.set_cookie(teacher_auth.TEACHER_COOKIE, _cookie_without_sid())
    response = client.get(f"/api/quiz-bank/{client._ids['quiz_bank_id']}/submissions")
    assert response.status_code == 401
    assert response.get_json()['error'] == teacher_auth.SIGNED_OUT_NOTICE
    assert teacher_cookie_cleared(response)
    assert stub.asked == []


def test_home_page_shows_the_teacher_revoked_notice(client):
    html = client.get(f'/?notice={teacher_auth.TEACHER_REVOKED}').get_data(as_text=True)
    assert teacher_auth.TEACHER_REVOKED_NOTICE in html


def test_active_teacher_goes_on(auth_client, router_says):
    stub = router_says(TeacherStatus.ACTIVE)
    response = auth_client.get('/teacher-dashboard')
    assert response.status_code == 200
    assert not teacher_cookie_cleared(response)
    assert stub.asked == [(TEACHER_ROUTER_ID, ROUTER_SIGN_IN_ID)]


def test_router_down_keeps_the_teacher_signed_in(auth_client, router_says):
    router_says(TeacherStatus.UNAVAILABLE)
    page = auth_client.get('/teacher-dashboard')
    assert page.status_code == 302
    assert page.headers['Location'].startswith('/?error=router_unavailable')
    assert not teacher_cookie_cleared(page)
    api = auth_client.get(f"/api/quiz-bank/{auth_client._ids['quiz_bank_id']}/submissions")
    assert api.status_code == 503
    assert api.get_json()['error'] == teacher_auth.ROUTER_UNAVAILABLE_NOTICE
    assert not teacher_cookie_cleared(api)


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

# Copies of the router's docs/contracts/teacher-classes examples (router ADR 0094, ADR 0114).
TEACHER_CLASSES_CONTRACTS = ROUTER_CONTRACTS / 'teacher-classes'
ACCEPTED = (TEACHER_CLASSES_CONTRACTS / 'accepted.json').read_bytes()
REFUSED = (TEACHER_CLASSES_CONTRACTS / 'refused.json').read_bytes()
SIGNED_OUT_ANSWER = (TEACHER_CLASSES_CONTRACTS / 'signed-out.json').read_bytes()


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


def test_router_check_sends_the_user_id_and_sid_with_the_service_credential():
    router = FakeRouter((200, ACCEPTED))
    assert _router_check(router).check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    sent = router.requests[0]
    assert sent['url'] == 'https://ai.example/internal/teacher-classes'
    assert sent['headers']['Authorization'] == 'Bearer service-secret'
    assert json.loads(sent['body']) == {'user_id': 42, 'sid': ROUTER_SIGN_IN_ID}
    assert sent['timeout'] == 3.0


def test_router_check_reads_a_refusal_as_revoked():
    assert _router_check(FakeRouter((200, REFUSED))).check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.REVOKED


def test_router_check_reads_signed_out_as_signed_out():
    assert _router_check(FakeRouter((200, SIGNED_OUT_ANSWER))).check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.SIGNED_OUT


def test_router_check_keeps_each_router_sign_in_apart():
    """An active answer for one Router Sign-in does not stand in for another one of the same teacher."""
    router = FakeRouter((200, ACCEPTED), (200, SIGNED_OUT_ANSWER))
    check = _router_check(router)
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    assert check.check(42, ROUTER_SIGN_IN_ID + 1) is TeacherStatus.SIGNED_OUT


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
    assert _router_check(FakeRouter(answer)).check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.UNAVAILABLE


def test_router_check_keeps_an_active_answer_for_sixty_seconds():
    router, clock = FakeRouter((200, ACCEPTED), (200, REFUSED)), Clock()
    check = _router_check(router, clock)
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    clock.now += 59
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    assert len(router.requests) == 1
    clock.now += 2
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.REVOKED
    assert len(router.requests) == 2


def test_router_check_keeps_each_teacher_apart():
    router = FakeRouter((200, ACCEPTED), (200, REFUSED))
    check = _router_check(router)
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    assert check.check(43, ROUTER_SIGN_IN_ID) is TeacherStatus.REVOKED


def test_router_check_never_keeps_a_refusal_or_an_outage():
    router = FakeRouter((200, REFUSED), OSError('down'), (200, ACCEPTED))
    check = _router_check(router)
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.REVOKED
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.UNAVAILABLE
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    assert len(router.requests) == 3


def test_router_outage_does_not_stretch_an_old_active_answer():
    router, clock = FakeRouter((200, ACCEPTED), OSError('down'), (200, ACCEPTED)), Clock()
    check = _router_check(router, clock)
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
    clock.now += 61
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.UNAVAILABLE
    assert check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE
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
    assert settings.teacher_check.check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.ACTIVE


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
    assert _router_check(FakeRouter(http.client.IncompleteRead(b''))).check(42, ROUTER_SIGN_IN_ID) is TeacherStatus.UNAVAILABLE
