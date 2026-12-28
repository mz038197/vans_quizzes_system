"""Teacher sign-in through the router (ADR 0007)."""
import http.client
import json
import time
import urllib.error
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from flask import Flask

import app as app_module
import teacher_auth
from conftest import OWN_ORIGIN, ROUTER_CONTRACTS, TEACHER_ROUTER_ID, sign_in, teacher_cookie_cleared


def _location(response):
    return response.headers['Location']


def _query(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


# --- access control -------------------------------------------------------

def test_teacher_page_without_sign_in_redirects_to_login(client):
    response = client.get('/teacher-dashboard')
    assert response.status_code == 302
    assert _location(response).startswith("/?notice=login_required&next=")


def test_teacher_api_without_sign_in_is_401(client):
    response = client.get(f"/api/quiz-bank/{client._ids['quiz_bank_id']}/submissions")
    assert response.status_code == 401
    assert response.get_json()['error'] == teacher_auth.LOGIN_REQUIRED_NOTICE


def test_signed_in_teacher_sees_own_dashboard(auth_client):
    response = auth_client.get('/teacher-dashboard')
    assert response.status_code == 200
    assert 'Timed Bank' in response.get_data(as_text=True)
    assert '測試老師' in response.get_data(as_text=True)


def test_other_teacher_cannot_touch_the_bank(client):
    sign_in(client, TEACHER_ROUTER_ID + 1)
    client.environ_base['HTTP_ORIGIN'] = OWN_ORIGIN
    quiz_bank_id = client._ids['quiz_bank_id']
    assert client.get(f'/api/quiz-bank/{quiz_bank_id}/submissions').status_code == 404
    assert client.delete(f'/api/quiz-bank/{quiz_bank_id}').status_code == 404
    assert 'Timed Bank' not in client.get('/teacher-dashboard').get_data(as_text=True)


@pytest.mark.parametrize('origin', [None, 'https://club.vanscoding.com', 'http://localhost.evil.test'])
def test_teacher_write_from_another_origin_is_refused(client, origin):
    sign_in(client, TEACHER_ROUTER_ID)
    headers = {'Origin': origin} if origin else {}
    response = client.delete(f"/api/quiz-bank/{client._ids['quiz_bank_id']}", headers=headers)
    assert response.status_code == 403
    with app_module.app.app_context():
        assert app_module.db.session.get(app_module.QuizBank, client._ids['quiz_bank_id']) is not None


def test_forged_cookie_is_not_a_teacher(client):
    client.set_cookie(teacher_auth.TEACHER_COOKIE, 'eyJ1aWQiOjQyLCJuYW1lIjoieCJ9.forged')
    assert client.get('/teacher-dashboard').status_code == 302


def test_cookie_has_no_age_limit_of_its_own(client, monkeypatch):
    """The Router Sign-in sets the limit, through Teacher Classes (router ADR 0114), so a cookie
    from 13 hours ago is still a Teacher while the router says so."""
    real_time = time.time
    monkeypatch.setattr(time, 'time', lambda: real_time() - 13 * 60 * 60)
    sign_in(client, TEACHER_ROUTER_ID)
    monkeypatch.setattr(time, 'time', real_time)
    assert client.get('/teacher-dashboard').status_code == 200


# --- sign-in flow (development fake router) -------------------------------

def _approve_fake_login(client, next_path=None, user_id='42', display_name='王老師'):
    """Starts sign-in, accepts it on the fake router, and returns the callback URL."""
    start = '/auth/login' if not next_path else f'/auth/login?next={next_path}'
    params = _query(_location(client.get(start)))
    approved = client.post(
        '/dev/fake-router/authorize',
        data={**params, 'user_id': user_id, 'display_name': display_name},
    )
    return _location(approved)


def _use_code_once(monkeypatch):
    """The fake router accepts a code more than once. The real router does not."""
    settings = app_module.app.extensions['teacher_auth']
    real = settings.gateway.complete_login
    used = set()

    def complete_login(**kwargs):
        code = kwargs['code']
        if code in used:
            raise teacher_auth.LoginRefused(teacher_auth.LoginError.LOGIN_FAILED, 'token: HTTP 400')
        used.add(code)
        return real(**kwargs)

    monkeypatch.setattr(settings.gateway, 'complete_login', complete_login)


def _local_path(url):
    if url.startswith(OWN_ORIGIN):
        return url[len(OWN_ORIGIN):]
    return url


def test_full_sign_in_with_the_fake_router(client):
    start = client.get('/auth/login?next=/quiz-bank/1')
    assert start.status_code == 302
    fake_page = _location(start)
    assert fake_page.startswith('/dev/fake-router/authorize?')
    params = _query(fake_page)
    assert params['redirect_uri'] == OWN_ORIGIN + '/auth/callback'

    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42', 'display_name': '王老師'})
    callback = _location(approved)
    assert callback.startswith(OWN_ORIGIN + '/auth/callback?')

    finished = client.get(callback[len(OWN_ORIGIN):])
    assert finished.status_code == 302
    assert _location(finished) == '/quiz-bank/1'
    teacher_cookie = next(h for h in finished.headers.getlist('Set-Cookie')
                          if h.startswith(teacher_auth.TEACHER_COOKIE + '='))
    # The cookie closes with the browser (router ADR 0114).
    assert 'Max-Age' not in teacher_cookie and 'Expires' not in teacher_cookie
    page = client.get('/teacher-dashboard')
    assert page.status_code == 200
    assert '王老師' in page.get_data(as_text=True)


def test_callback_sent_twice_still_signs_the_teacher_in(client, monkeypatch):
    """The same callback URL twice: the Teacher is signed in and does not see 登入失敗."""
    _use_code_once(monkeypatch)
    callback = _local_path(_approve_fake_login(client, next_path='/quiz-bank/1'))

    first = client.get(callback)
    assert first.status_code == 302
    assert _location(first) == '/quiz-bank/1'

    second = client.get(callback)
    assert second.status_code == 302
    assert _location(second) == '/quiz-bank/1'
    home = client.get('/').get_data(as_text=True)
    assert teacher_auth.LOGIN_FAILED_NOTICE not in home
    page = client.get('/quiz-bank/1')
    assert page.status_code == 200


def test_callback_sent_twice_before_the_first_cookie_still_signs_in(client, monkeypatch):
    """A replay that still has the login cookie uses the code once, then signs in again."""
    _use_code_once(monkeypatch)
    callback = _local_path(_approve_fake_login(client, next_path='/quiz-bank/1'))
    login_cookie = client.get_cookie(teacher_auth.LOGIN_COOKIE, path=teacher_auth.LOGIN_COOKIE_PATH)

    first = client.get(callback)
    assert _location(first) == '/quiz-bank/1'

    client.set_cookie(teacher_auth.LOGIN_COOKIE, login_cookie.value, path=teacher_auth.LOGIN_COOKIE_PATH)
    client.delete_cookie(teacher_auth.TEACHER_COOKIE)
    replay = client.get(callback)
    assert replay.status_code == 302
    retry = _location(replay)
    assert retry.startswith('/auth/login')
    assert 'retry=1' in retry
    assert 'next=/quiz-bank/1' in retry
    assert 'error=login_failed' not in retry

    start = client.get(retry)
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42', 'display_name': '王老師'})
    finished = client.get(_local_path(_location(approved)))
    assert _location(finished) == '/quiz-bank/1'
    assert client.get('/quiz-bank/1').status_code == 200
    home = client.get('/').get_data(as_text=True)
    assert teacher_auth.LOGIN_FAILED_NOTICE not in home


def test_a_real_callback_failure_retries_once_then_shows_the_error(client, monkeypatch):
    settings = app_module.app.extensions['teacher_auth']

    def refuse(**kwargs):
        raise teacher_auth.LoginRefused(teacher_auth.LoginError.LOGIN_FAILED, 'token: HTTP 400')

    monkeypatch.setattr(settings.gateway, 'complete_login', refuse)
    callback = _local_path(_approve_fake_login(client, next_path='/quiz-bank/1'))

    first = client.get(callback)
    retry = _location(first)
    assert retry.startswith('/auth/login')
    assert 'retry=1' in retry

    start = client.get(retry)
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    second = client.get(_local_path(_location(approved)))
    assert _location(second) == '/?error=login_failed'
    home = client.get('/?error=login_failed').get_data(as_text=True)
    assert teacher_auth.LOGIN_FAILED_NOTICE in home
    assert client.get('/teacher-dashboard').status_code == 302


def test_cancelled_sign_in_does_not_retry(client):
    start = client.get('/auth/login?next=/quiz-bank/1')
    params = _query(_location(start))
    response = client.get('/auth/callback', query_string={
        'error': 'access_denied',
        'state': params['state'],
    })
    assert _location(response) == '/?error=login_failed'
    assert client.get('/teacher-dashboard').status_code == 302


def test_callback_with_wrong_state_fails(client):
    start = client.get('/auth/login')
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    callback = _query(_location(approved))
    response = client.get('/auth/callback', query_string={'code': callback['code'], 'state': 'not-the-state'})
    retry = _location(response)
    assert retry.startswith('/auth/login')
    assert 'retry=1' in retry
    start = client.get(retry)
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    again = client.get('/auth/callback', query_string={
        'code': _query(_location(approved))['code'],
        'state': 'not-the-state',
    })
    assert _location(again) == '/?error=login_failed'
    assert client.get('/teacher-dashboard').status_code == 302


def test_callback_without_login_cookie_fails(client):
    response = client.get('/auth/callback?code=x&state=y')
    assert _location(response) == '/?error=login_failed'


def test_callback_with_a_pending_login_without_nonce_fails(client):
    start = client.get('/auth/login')
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    cookie = client.get_cookie(teacher_auth.LOGIN_COOKIE, path=teacher_auth.LOGIN_COOKIE_PATH)
    with app_module.app.app_context():
        serializer = teacher_auth._serializer(teacher_auth.LOGIN_COOKIE_SALT)
        pending = serializer.loads(cookie.value)
        del pending['nonce']  # a login cookie from before the nonce change
        old_cookie = serializer.dumps(pending)
    client.set_cookie(teacher_auth.LOGIN_COOKIE, old_cookie, path=teacher_auth.LOGIN_COOKIE_PATH)

    response = client.get(_location(approved)[len(OWN_ORIGIN):])

    assert response.status_code == 302
    retry = _location(response)
    assert retry.startswith('/auth/login')
    assert 'retry=1' in retry
    start = client.get(retry)
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    cookie = client.get_cookie(teacher_auth.LOGIN_COOKIE, path=teacher_auth.LOGIN_COOKIE_PATH)
    with app_module.app.app_context():
        serializer = teacher_auth._serializer(teacher_auth.LOGIN_COOKIE_SALT)
        pending = serializer.loads(cookie.value)
        del pending['nonce']
        client.set_cookie(
            teacher_auth.LOGIN_COOKIE,
            serializer.dumps(pending),
            path=teacher_auth.LOGIN_COOKIE_PATH,
        )
    again = client.get(_location(approved)[len(OWN_ORIGIN):])
    assert _location(again) == '/?error=login_failed'
    assert client.get('/teacher-dashboard').status_code == 302


def test_router_unreachable_shows_the_notice(client, monkeypatch):
    settings = app_module.app.extensions['teacher_auth']

    def unavailable(**kwargs):
        raise teacher_auth.LoginRefused(teacher_auth.LoginError.ROUTER_UNAVAILABLE, 'test')

    start = client.get('/auth/login')
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    monkeypatch.setattr(settings.gateway, 'complete_login', unavailable)
    response = client.get(_location(approved)[len(OWN_ORIGIN):])
    retry = _location(response)
    assert retry.startswith('/auth/login')
    assert 'retry=1' in retry
    start = client.get(retry)
    params = _query(_location(start))
    approved = client.post('/dev/fake-router/authorize', data={**params, 'user_id': '42'})
    again = client.get(_location(approved)[len(OWN_ORIGIN):])
    assert _location(again) == '/?error=router_unavailable'
    home = client.get('/?error=router_unavailable').get_data(as_text=True)
    assert teacher_auth.ROUTER_UNAVAILABLE_NOTICE in home


def test_logout_is_post_from_own_origin(auth_client):
    assert auth_client.get('/auth/logout').status_code == 405
    refused = auth_client.post('/auth/logout', headers={'Origin': 'https://evil.test'})
    assert refused.status_code == 403
    response = auth_client.post('/auth/logout')
    assert response.status_code == 303
    assert auth_client.get('/teacher-dashboard').status_code == 302


def _use_router(monkeypatch, gateway):
    monkeypatch.setattr(app_module.app.extensions['teacher_auth'], 'gateway', gateway)


def test_logout_ends_the_router_sign_in_at_the_end_session_endpoint(auth_client, monkeypatch, signing_key):
    """登出 clears this site's cookie, then the router ends the Router Sign-in (router ADR 0114)."""
    _use_router(monkeypatch, _FakeRouter(signing_key[1]))
    response = auth_client.post('/auth/logout')
    assert response.status_code == 303
    assert teacher_cookie_cleared(response)
    location = _location(response)
    assert location.split('?')[0] == DISCOVERY['end_session_endpoint']
    assert _query(location) == {'client_id': CLIENT_ID, 'post_logout_redirect_uri': OWN_ORIGIN + '/'}


def test_logout_with_discovery_down_still_goes_to_the_router(auth_client, monkeypatch, signing_key):
    _use_router(monkeypatch, _FakeRouter(signing_key[1], discovery_status=503))
    response = auth_client.post('/auth/logout')
    assert response.status_code == 303
    assert teacher_cookie_cleared(response)
    assert _location(response).split('?')[0] == ISSUER + '/oauth/logout'


class _UnreachableOpener:
    """Stands in for the HTTP opener of a router that cannot be reached."""

    def __init__(self, error):
        self.error = error

    def open(self, req, timeout=None):
        raise self.error


@pytest.mark.parametrize('error', [
    TimeoutError('timed out'),
    urllib.error.URLError('connection refused'),
    http.client.IncompleteRead(b''),
])
def test_logout_with_discovery_unreachable_still_goes_to_the_router(auth_client, monkeypatch, error):
    gateway = teacher_auth.RouterGateway(ISSUER, CLIENT_ID, 'client-secret')
    gateway._opener = _UnreachableOpener(error)
    _use_router(monkeypatch, gateway)
    response = auth_client.post('/auth/logout')
    assert response.status_code == 303
    assert teacher_cookie_cleared(response)
    assert _location(response).split('?')[0] == ISSUER + '/oauth/logout'


def test_logout_from_another_origin_keeps_the_teacher_signed_in(auth_client, monkeypatch, signing_key):
    _use_router(monkeypatch, _FakeRouter(signing_key[1]))
    response = auth_client.post('/auth/logout', headers={'Origin': 'https://club.vanscoding.com'})
    assert response.status_code == 403
    assert not teacher_cookie_cleared(response)


@pytest.mark.parametrize('value', ['//evil.test/x', 'https://evil.test', '/\\evil.test', '', None])
def test_next_never_leaves_the_site(value):
    assert teacher_auth.safe_next(value) == '/teacher-dashboard'


def test_next_keeps_a_local_path():
    assert teacher_auth.safe_next('/quiz-bank/3?tab=1') == '/quiz-bank/3?tab=1'


def test_old_password_routes_are_gone(client):
    assert client.get('/login').status_code == 404
    assert client.post('/register', json={}).status_code == 404


# --- production settings ---------------------------------------------------

@pytest.mark.parametrize('secret', [None, '', teacher_auth.DEFAULT_SECRET_KEY, 'short'])
def test_production_refuses_a_weak_secret_key(secret):
    with pytest.raises(RuntimeError):
        teacher_auth.check_secret_key(secret, 'production')


def test_development_allows_the_default_secret_key():
    teacher_auth.check_secret_key(teacher_auth.DEFAULT_SECRET_KEY, 'development')


def test_production_needs_the_client_secret():
    fresh = Flask('production-check')
    fresh.config['SECRET_KEY'] = 'x' * 40
    with pytest.raises(RuntimeError):
        teacher_auth.configure_teacher_auth(fresh, 'production', env={})


def test_production_never_uses_the_fake_router():
    fresh = Flask('production-gateway')
    fresh.config['SECRET_KEY'] = 'x' * 40
    settings = teacher_auth.configure_teacher_auth(
        fresh, 'production', env={'QUIZZES_OAUTH_CLIENT_SECRET': 's', 'ROUTER_SERVICE_CREDENTIAL': 'c'}
    )
    assert isinstance(settings.gateway, teacher_auth.RouterGateway)
    assert settings.gateway.base_url == teacher_auth.DEFAULT_ROUTER_URL
    assert settings.public_url == teacher_auth.DEFAULT_PUBLIC_URL
    assert settings.secure_cookies
    assert fresh.config['SESSION_COOKIE_SECURE'] is True
    with fresh.test_client() as c:
        assert c.get('/dev/fake-router/authorize').status_code == 404


# --- real router gateway ---------------------------------------------------

ISSUER = 'https://router.test'
CLIENT_ID = 'quizzes'


@pytest.fixture(scope='module')
def signing_key():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk.update({'kid': 'k1', 'alg': 'RS256', 'use': 'sig'})
    return private_key, {'keys': [jwk]}


# Copies of the router's docs/contracts examples (router ADR 0110, ADR 0114).
TEACHER_CLAIMS = json.loads((ROUTER_CONTRACTS / 'id-token' / 'teacher-claims.json').read_text(encoding='utf-8'))
DISCOVERY = json.loads((ROUTER_CONTRACTS / 'discovery' / 'openid-configuration.json').read_text(encoding='utf-8'))


def _id_token(private_key, kid='k1', **overrides):
    """A router ID token like the contract example, for this client, signed with `private_key`.
    A claim or `kid` that is None is left out."""
    now = int(time.time())
    claims = {**TEACHER_CLAIMS, 'aud': CLIENT_ID, 'iat': now, 'exp': now + 300, 'nonce': 'n1'}
    claims.update(overrides)
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(claims, private_key, algorithm='RS256', headers={} if kid is None else {'kid': kid})


class _FakeRouter(teacher_auth.RouterGateway):
    """RouterGateway with the HTTP layer replaced by canned answers."""

    def __init__(self, jwks, token_status=200, token_body=None, issuer=ISSUER, discovery_status=200):
        super().__init__(ISSUER, CLIENT_ID, 'client-secret')
        self.issuer = issuer  # the discovery issuer
        self.discovery_status = discovery_status
        self.jwks = jwks
        self.token_status = token_status
        self.token_body = token_body
        self.token_form = None

    def _request(self, url, data=None):
        if url.endswith('/.well-known/openid-configuration'):
            return self.discovery_status, json.dumps({**DISCOVERY, 'issuer': self.issuer}).encode()
        if url.endswith('/oauth/jwks'):
            return 200, json.dumps(self.jwks).encode()
        self.token_form = parse_qs(data.decode())
        return self.token_status, json.dumps(self.token_body or {}).encode()


def test_router_login_returns_the_teacher(signing_key):
    private_key, jwks = signing_key
    gateway = _FakeRouter(jwks, token_body={'id_token': _id_token(private_key)})
    teacher = gateway.complete_login(code='c', code_verifier='v', redirect_uri='https://q/auth/callback', nonce='n1')
    assert teacher == teacher_auth.Teacher(user_id=42, display_name='林老師', sid=9001)
    assert gateway.token_form['client_secret'] == ['client-secret']
    assert gateway.token_form['code_verifier'] == ['v']


@pytest.mark.parametrize('overrides', [
    {'aud': 'someone-else'},
    {'iss': 'https://evil.test'},
    {'exp': int(time.time()) - 3600},
    {'nonce': 'other'},
    {'sub': 'not-a-number'},
    # Every website sign-in hangs from one Router Sign-in (router ADR 0114).
    pytest.param({'sid': None}, id='no-sid'),
    pytest.param({'sid': '9001'}, id='sid-not-an-integer'),
    pytest.param({'sid': True}, id='sid-a-boolean'),
    {'exp': None},
    {'iat': None},
    # The configured router URL, without a trailing /, is the expected iss (router ADR 0110).
    pytest.param({'iss': ISSUER + '/'}, id='iss-with-trailing-slash'),
    # The key is the one that the header kid names. The JWKS key would verify this token,
    # but the token does not name it (router ADR 0110).
    pytest.param({'kid': None}, id='no-kid'),
])
def test_router_login_refuses_a_bad_id_token(signing_key, overrides):
    private_key, jwks = signing_key
    gateway = _FakeRouter(jwks, token_body={'id_token': _id_token(private_key, **overrides)})
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')
    assert refused.value.error is teacher_auth.LoginError.LOGIN_FAILED


@pytest.mark.parametrize('alg', [None, 'RS512'], ids=['no-alg', 'another-alg'])
def test_router_login_refuses_when_the_jwks_key_alg_is_not_the_header_alg(signing_key, alg):
    """The JWKS key that the kid names must have an alg, equal to the header alg (router ADR 0110)."""
    private_key, jwks = signing_key
    key = {k: v for k, v in jwks['keys'][0].items() if k != 'alg'}
    if alg is not None:
        key['alg'] = alg
    gateway = _FakeRouter({'keys': [key]}, token_body={'id_token': _id_token(private_key)})
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')
    assert refused.value.error is teacher_auth.LoginError.LOGIN_FAILED


def test_router_login_refuses_a_discovery_issuer_with_a_trailing_slash(signing_key):
    """The discovery issuer must equal the configured router URL exactly (router ADR 0110),
    even when the token names the same issuer as discovery."""
    private_key, jwks = signing_key
    gateway = _FakeRouter(jwks, token_body={'id_token': _id_token(private_key, iss=ISSUER + '/')},
                          issuer=ISSUER + '/')
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')
    assert refused.value.error is teacher_auth.LoginError.LOGIN_FAILED


def test_router_login_refuses_a_token_signed_by_another_key(signing_key):
    _, jwks = signing_key
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    gateway = _FakeRouter(jwks, token_body={'id_token': _id_token(other_key)})
    with pytest.raises(teacher_auth.LoginRefused):
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')


def test_router_login_refuses_an_unsigned_token(signing_key):
    _, jwks = signing_key
    unsigned = jwt.encode({'iss': ISSUER, 'aud': CLIENT_ID, 'sub': '42', 'exp': int(time.time()) + 60,
                           'nonce': 'n1'}, None, algorithm='none')
    gateway = _FakeRouter(jwks, token_body={'id_token': unsigned})
    with pytest.raises(teacher_auth.LoginRefused):
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')


@pytest.mark.parametrize('status,error', [
    (400, teacher_auth.LoginError.LOGIN_FAILED),
    (401, teacher_auth.LoginError.LOGIN_FAILED),
    (500, teacher_auth.LoginError.ROUTER_UNAVAILABLE),
])
def test_router_token_errors(signing_key, status, error):
    _, jwks = signing_key
    gateway = _FakeRouter(jwks, token_status=status)
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')
    assert refused.value.error is error


def test_authorize_url_asks_for_openid_teacher_with_pkce(signing_key):
    gateway = _FakeRouter(signing_key[1])
    url = gateway.authorize_url(redirect_uri='https://q/auth/callback', state='s', code_challenge='cc', nonce='n')
    params = _query(url)
    assert url.startswith(ISSUER + '/oauth/authorize?')
    assert params['scope'] == 'openid teacher'
    assert params['code_challenge_method'] == 'S256'
    assert params['nonce'] == 'n'
    assert 'client_secret' not in params
    assert 'client-secret' not in url


# --- FLASK_ENV gate (code review: the fake router must need FLASK_ENV=development exactly) ---

@pytest.mark.parametrize('environment', [None, '', 'prod', 'Development', 'staging'])
def test_unknown_flask_env_refuses_to_start(environment):
    fresh = Flask('env-check')
    fresh.config['SECRET_KEY'] = 'x' * 40
    with pytest.raises(RuntimeError):
        teacher_auth.configure_teacher_auth(fresh, environment, env={})


def test_only_development_uses_the_fake_router():
    fresh = Flask('env-dev')
    fresh.config['SECRET_KEY'] = 'dev'
    settings = teacher_auth.configure_teacher_auth(fresh, 'development', env={})
    assert isinstance(settings.gateway, teacher_auth.FakeRouterGateway)


def test_login_start_with_router_unreachable_shows_the_notice(client, monkeypatch):
    settings = app_module.app.extensions['teacher_auth']

    def unreachable(**kwargs):
        raise teacher_auth.LoginRefused(teacher_auth.LoginError.ROUTER_UNAVAILABLE, 'router down')

    monkeypatch.setattr(settings.gateway, 'authorize_url', unreachable)
    response = client.get('/auth/login')
    assert response.status_code == 302
    assert _location(response) == '/?error=router_unavailable'


def test_real_gateway_reads_the_authorize_endpoint_from_discovery(signing_key):
    _, jwks = signing_key
    gateway = _FakeRouter(jwks)
    url = gateway.authorize_url(redirect_uri='r', state='s', code_challenge='c', nonce='n')
    assert url.startswith(ISSUER + '/oauth/authorize?')


def test_real_gateway_authorize_url_fails_when_router_is_down():
    gateway = teacher_auth.RouterGateway('http://127.0.0.1:9', CLIENT_ID, None, timeout=1)
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.authorize_url(redirect_uri='r', state='s', code_challenge='c', nonce='n')
    assert refused.value.error is teacher_auth.LoginError.ROUTER_UNAVAILABLE


# --- second review ---------------------------------------------------------

def test_login_start_asks_the_router_every_time(signing_key):
    """A cached discovery answer would hide a router that went down since (F3)."""
    calls = []

    class Counting(_FakeRouter):
        def _request(self, url, data=None):
            calls.append(url)
            return super()._request(url, data)

    gateway = Counting(signing_key[1])
    for _ in range(2):
        gateway.authorize_url(redirect_uri='r', state='s', code_challenge='c', nonce='n')
    assert sum(url.endswith('/.well-known/openid-configuration') for url in calls) == 2


def test_router_naming_another_issuer_is_refused(signing_key):
    private_key, jwks = signing_key

    class OtherIssuer(_FakeRouter):
        def _request(self, url, data=None):
            status, body = super()._request(url, data)
            if url.endswith('/.well-known/openid-configuration'):
                body = body.replace(ISSUER.encode(), b'https://evil.test')
            return status, body

    gateway = OtherIssuer(jwks, token_body={'id_token': _id_token(private_key, iss='https://evil.test')})
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')
    assert refused.value.error is teacher_auth.LoginError.LOGIN_FAILED


def test_token_answer_without_id_token_is_a_failed_login(signing_key):
    gateway = _FakeRouter(signing_key[1], token_body={'access_token': 'x'})
    with pytest.raises(teacher_auth.LoginRefused) as refused:
        gateway.complete_login(code='c', code_verifier='v', redirect_uri='r', nonce='n1')
    assert refused.value.error is teacher_auth.LoginError.LOGIN_FAILED


def test_not_yours_is_404_on_pages_and_json_404_on_apis(client):
    """Review fix 15: one rule, no redirect and no 403 for another Teacher's data."""
    quiz_bank_id = client._ids['quiz_bank_id']
    sign_in(client, TEACHER_ROUTER_ID + 1)
    client.environ_base['HTTP_ORIGIN'] = OWN_ORIGIN
    for page in (f'/quiz-bank/{quiz_bank_id}', f'/quiz-bank/{quiz_bank_id}/submissions',
                 f'/quiz-bank/{quiz_bank_id}/export-pdf', f'/quiz-bank/{quiz_bank_id}/submissions.csv'):
        assert client.get(page).status_code == 404, page
    response = client.put(f'/api/quiz-bank/{quiz_bank_id}/practice-config', json={})
    assert response.status_code == 404
    assert response.get_json() == {'error': '找不到資料'}
    # a missing one looks the same
    assert client.delete('/api/quiz-bank/999999').get_json() == {'error': '找不到資料'}
