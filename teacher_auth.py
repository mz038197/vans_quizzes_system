"""Teacher sign-in through vans_coding_router (ADR 0007).

The router is the OAuth authorization server. A Teacher signs in with the
`openid teacher` scope (Google only, teacher or admin role). This module keeps
the router user id, the Display Name and the Router Sign-in id (`sid`) in a signed
cookie that closes with the browser, and keeps no accounts of its own. Teacher
Classes, asked with `sid`, decides how long the sign-in lasts (ADR 0018, router ADR 0114).
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import logging
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from enum import Enum
from functools import wraps
from typing import Callable, Optional, Protocol

import jwt
from flask import (
    Blueprint,
    current_app,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from itsdangerous import BadSignature, URLSafeTimedSerializer

logger = logging.getLogger(__name__)

TEACHER_COOKIE = 'vq_teacher'
LOGIN_COOKIE = 'vq_teacher_login'
LOGIN_COOKIE_PATH = '/auth'
LOGIN_SECONDS = 10 * 60
CALLBACK_PATH = '/auth/callback'
END_SESSION_PATH = '/oauth/logout'
SCOPE = 'openid teacher'

DEFAULT_ROUTER_URL = 'https://ai.vanscoding.com'
DEFAULT_PUBLIC_URL = 'https://quizzes.vanscoding.com'
DEFAULT_CLIENT_ID = 'quizzes'
DEFAULT_SECRET_KEY = 'your-secret-key-here'
MIN_SECRET_KEY_LENGTH = 32

ROUTER_UNAVAILABLE_NOTICE = '驗證服務暫時無法使用，請稍後再試'
LOGIN_FAILED_NOTICE = '登入失敗，請再試一次'
LOGIN_REQUIRED_NOTICE = '請先登入教師後台'
BAD_ORIGIN_NOTICE = '請求來源不符，已拒絕'
NON_TEACHER_HINT = '只有教師帳號可以登入後台。'
TEACHER_REVOKED_NOTICE = '這個帳號已不是教師或管理員，已登出教師後台'
SIGNED_OUT_NOTICE = 'router 的登入已結束，請重新登入教師後台'
# `?notice=` codes on the home page: a teacher page was opened without signing in,
# the router said that the signed-in Teacher is no longer a Teacher,
# or the Router Sign-in behind the Teacher cookie has ended (signed out or expired).
LOGIN_REQUIRED = 'login_required'
TEACHER_REVOKED = 'teacher_revoked'
SIGNED_OUT = 'signed_out'

# Salts keep each signed value to its own purpose, so one cannot stand in for another.
TEACHER_COOKIE_SALT = 'quizzes-teacher-cookie'
LOGIN_COOKIE_SALT = 'quizzes-login-cookie'
FAKE_CODE_SALT = 'quizzes-fake-router-code'

ID_TOKEN_ALGORITHMS = ['RS256', 'ES256']
CLOCK_LEEWAY_SECONDS = 60
DISCOVERY_CACHE_SECONDS = 5 * 60
SAFE_METHODS = frozenset({'GET', 'HEAD', 'OPTIONS'})
TEACHER_CLASSES_PATH = '/internal/teacher-classes'
TEACHER_CHECK_KEEP_SECONDS = 60
TEACHER_CHECK_TIMEOUT_SECONDS = 3.0
SIGNED_OUT_REASON = 'signed_out'


def default_display_name(user_id: int) -> str:
    return f'教師 {user_id}'


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class Teacher:
    user_id: int
    display_name: str
    sid: int  # the id of the Router Sign-in that signed this Teacher in (router ADR 0114)

    def to_claims(self) -> dict:
        """What the Teacher cookie and the fake router's code carry."""
        return {'uid': self.user_id, 'name': self.display_name, 'sid': self.sid}

    @classmethod
    def from_claims(cls, claims) -> Optional['Teacher']:
        """The Teacher in `to_claims` output, or None when the value is not that shape.
        A value with no `sid`, such as a cookie from before router ADR 0114, counts as signed out."""
        if not isinstance(claims, dict):
            return None
        user_id, name, sid = claims.get('uid'), claims.get('name'), claims.get('sid')
        if not _is_int(user_id) or not isinstance(name, str) or not _is_int(sid):
            return None
        return cls(user_id=user_id, display_name=name, sid=sid)


class LoginError(str, Enum):
    """Why a sign-in did not finish. The value is the `?error=` code on the home page."""

    ROUTER_UNAVAILABLE = 'router_unavailable'
    LOGIN_FAILED = 'login_failed'

    @property
    def notice(self) -> str:
        return ROUTER_UNAVAILABLE_NOTICE if self is LoginError.ROUTER_UNAVAILABLE else LOGIN_FAILED_NOTICE

    @classmethod
    def notice_for(cls, code: Optional[str]) -> Optional[str]:
        """The notice for a `?error=` code, or None for a missing or unknown code."""
        try:
            return cls(code).notice
        except ValueError:
            return None


class LoginRefused(Exception):
    """The router did not sign the Teacher in."""

    def __init__(self, error: LoginError, detail: str):
        super().__init__(f'{error.value}: {detail}')
        self.error = error


def _b64url_sha256(value: str) -> str:
    digest = hashlib.sha256(value.encode('ascii')).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b'=').decode('ascii')


def teacher_from_id_token(claims: dict) -> Teacher:
    sub = claims.get('sub')
    if not isinstance(sub, str) or not sub.isdigit():
        raise LoginRefused(LoginError.LOGIN_FAILED, 'ID token sub')
    user_id = int(sub)
    sid = claims.get('sid')
    if not _is_int(sid):
        # The Teacher cookie needs the Router Sign-in id for Teacher Classes (router ADR 0114).
        raise LoginRefused(LoginError.LOGIN_FAILED, 'ID token sid')
    name = claims.get('name')
    display_name = name.strip() if isinstance(name, str) and name.strip() else default_display_name(user_id)
    return Teacher(user_id=user_id, display_name=display_name, sid=sid)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """The token request carries the client secret, and the Teacher Classes request carries the
    Service Credential, so neither may follow a redirect."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class RouterGateway:
    """Talks to the real router: discovery, token exchange, and ID token check."""

    def __init__(self, base_url: str, client_id: str, client_secret: Optional[str], timeout: float = 10.0):
        self.base_url = base_url.rstrip('/')
        self.client_id = client_id
        self.client_secret = client_secret
        self.timeout = timeout
        self._opener = urllib.request.build_opener(_NoRedirect)
        self._discovery: Optional[dict] = None
        self._discovery_until = 0.0

    def _discover(self, fresh: bool = False) -> dict:
        """The router's OpenID configuration. `fresh` asks the router now; otherwise an answer
        up to 5 minutes old is reused. Raises LoginRefused when unreachable or not this router."""
        if not fresh and self._discovery is not None and time.monotonic() < self._discovery_until:
            return self._discovery
        discovery = self._get_json(f'{self.base_url}/.well-known/openid-configuration')
        endpoints = ('issuer', 'authorization_endpoint', 'token_endpoint', 'jwks_uri')
        if not all(isinstance(discovery.get(name), str) for name in endpoints):
            raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, 'discovery: unreadable answer')
        if discovery['issuer'] != self.base_url:
            raise LoginRefused(LoginError.LOGIN_FAILED, f'discovery issuer {discovery["issuer"]!r} is not {self.base_url}')
        self._discovery = discovery
        self._discovery_until = time.monotonic() + DISCOVERY_CACHE_SECONDS
        return discovery

    def authorize_url(self, redirect_uri: str, state: str, code_challenge: str, nonce: str) -> str:
        """Asks the router first, so an unreachable router shows the notice instead of a browser error."""
        authorization_endpoint = self._discover(fresh=True)['authorization_endpoint']
        query = urllib.parse.urlencode({
            'response_type': 'code',
            'client_id': self.client_id,
            'redirect_uri': redirect_uri,
            'scope': SCOPE,
            'state': state,
            'nonce': nonce,
            'code_challenge': code_challenge,
            'code_challenge_method': 'S256',
        })
        return f'{authorization_endpoint}?{query}'

    def end_session_url(self, post_logout_redirect_uri: str) -> str:
        """The router's end-session endpoint (router ADR 0114), from discovery. When discovery does
        not answer, the router's own `/oauth/logout`, so 登出 still ends the Router Sign-in."""
        try:
            endpoint = self._discover().get('end_session_endpoint')
        except LoginRefused as refused:
            logger.warning('discovery failed at logout: %s', refused)
            endpoint = None
        if not isinstance(endpoint, str):
            endpoint = self.base_url + END_SESSION_PATH
        query = urllib.parse.urlencode({
            'client_id': self.client_id,
            'post_logout_redirect_uri': post_logout_redirect_uri,
        })
        return f'{endpoint}?{query}'

    def _request(self, url: str, data: Optional[bytes] = None) -> tuple[int, bytes]:
        headers = {'Accept': 'application/json'}
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        req = urllib.request.Request(url, data=data, headers=headers, method='POST' if data is not None else 'GET')
        try:
            with self._opener.open(req, timeout=self.timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read() or b''
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as error:
            raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, f'{url}: {error}') from None

    def _get_json(self, url: str) -> dict:
        status, body = self._request(url)
        if status != 200:
            raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, f'{url}: HTTP {status}')
        try:
            value = json.loads(body)
        except ValueError:
            raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, f'{url}: unreadable answer') from None
        if not isinstance(value, dict):
            raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, f'{url}: unreadable answer')
        return value

    def complete_login(self, code: str, code_verifier: str, redirect_uri: str, nonce: str) -> Teacher:
        discovery = self._discover()
        token_endpoint = discovery['token_endpoint']
        jwks_uri = discovery['jwks_uri']

        form = {
            'grant_type': 'authorization_code',
            'code': code,
            'redirect_uri': redirect_uri,
            'client_id': self.client_id,
            'code_verifier': code_verifier,
        }
        if self.client_secret:
            form['client_secret'] = self.client_secret
        status, body = self._request(token_endpoint, urllib.parse.urlencode(form).encode('ascii'))
        if status in (400, 401):
            raise LoginRefused(LoginError.LOGIN_FAILED, f'token: HTTP {status}')
        if status != 200:
            raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, f'token: HTTP {status}')
        try:
            id_token = json.loads(body).get('id_token')
        except (ValueError, AttributeError):
            id_token = None
        if not isinstance(id_token, str):
            raise LoginRefused(LoginError.LOGIN_FAILED, 'token: no id_token')

        jwks = self._get_json(jwks_uri)
        claims = verify_id_token(id_token, jwks, issuer=self.base_url, audience=self.client_id)
        if claims.get('nonce') != nonce:
            raise LoginRefused(LoginError.LOGIN_FAILED, 'ID token nonce')
        return teacher_from_id_token(claims)


def verify_id_token(id_token: str, jwks: dict, issuer: str, audience: str) -> dict:
    """Checks the signature with the JWKS key that the header `kid` names, and `iss`, `aud`, `sub`,
    `iat`, `exp` (router docs/contracts/id-token, router ADR 0110)."""
    try:
        header = jwt.get_unverified_header(id_token)
    except jwt.PyJWTError:
        raise LoginRefused(LoginError.LOGIN_FAILED, 'ID token header') from None
    alg = header.get('alg')
    if alg not in ID_TOKEN_ALGORITHMS:
        raise LoginRefused(LoginError.LOGIN_FAILED, f'ID token alg {alg!r}')
    keys = jwks.get('keys')
    if not isinstance(keys, list):
        raise LoginRefused(LoginError.ROUTER_UNAVAILABLE, 'jwks: unreadable answer')
    kid = header.get('kid')
    if not isinstance(kid, str) or not kid:
        raise LoginRefused(LoginError.LOGIN_FAILED, 'ID token has no kid')
    for jwk in keys:
        if not isinstance(jwk, dict):
            continue
        if jwk.get('kid') != kid:
            continue
        if jwk.get('alg') != alg:
            continue
        try:
            key = jwt.PyJWK(jwk, algorithm=alg)
            return jwt.decode(
                id_token,
                key=key.key,
                algorithms=[alg],
                audience=audience,
                issuer=issuer,
                leeway=CLOCK_LEEWAY_SECONDS,
                options={'require': ['iss', 'aud', 'sub', 'iat', 'exp']},
            )
        except jwt.PyJWTError:
            continue
    raise LoginRefused(LoginError.LOGIN_FAILED, 'ID token signature or claims')


class FakeRouterGateway:
    """Development only: a local page stands in for the router's Authorization Page."""

    def __init__(self, secret_key: str):
        self._codes = URLSafeTimedSerializer(secret_key, salt=FAKE_CODE_SALT)

    def authorize_url(self, redirect_uri: str, state: str, code_challenge: str, nonce: str) -> str:
        return url_for(
            'teacher_auth.fake_authorize',
            redirect_uri=redirect_uri,
            state=state,
            code_challenge=code_challenge,
            nonce=nonce,
        )

    def end_session_url(self, post_logout_redirect_uri: str) -> str:
        """The fake router keeps no Router Sign-in, so 登出 goes straight back to this site."""
        return post_logout_redirect_uri

    def issue_code(self, teacher: Teacher, code_challenge: str, nonce: str) -> str:
        return self._codes.dumps({**teacher.to_claims(), 'cc': code_challenge, 'nonce': nonce})

    def complete_login(self, code: str, code_verifier: str, redirect_uri: str, nonce: str) -> Teacher:
        try:
            grant = self._codes.loads(code, max_age=300)
        except BadSignature:
            raise LoginRefused(LoginError.LOGIN_FAILED, 'fake code') from None
        teacher = Teacher.from_claims(grant)
        if teacher is None or grant.get('cc') != _b64url_sha256(code_verifier) or grant.get('nonce') != nonce:
            raise LoginRefused(LoginError.LOGIN_FAILED, 'fake code PKCE or nonce')
        return teacher


class Gateway(Protocol):
    """What the sign-in routes need from the router: RouterGateway, or FakeRouterGateway in development."""

    def authorize_url(self, redirect_uri: str, state: str, code_challenge: str, nonce: str) -> str: ...

    def complete_login(self, code: str, code_verifier: str, redirect_uri: str, nonce: str) -> Teacher: ...

    def end_session_url(self, post_logout_redirect_uri: str) -> str: ...


class TeacherStatus(Enum):
    """The router's answer about a signed-in Teacher."""

    ACTIVE = 'active'            # teacher or admin role, and the account is active
    REVOKED = 'revoked'          # unknown, disabled, or no longer a teacher or admin
    SIGNED_OUT = 'signed_out'    # the Router Sign-in that `sid` names has ended (router ADR 0114)
    UNAVAILABLE = 'unavailable'  # the router did not answer, or answered outside the contract


class TeacherCheck(Protocol):
    """What `teacher_required` needs from the router: RouterTeacherCheck, or AcceptAllTeacherCheck in development."""

    def check(self, user_id: int, sid: int) -> TeacherStatus: ...


class AcceptAllTeacherCheck:
    """Development only: the fake router, or a real router with no Service Credential."""

    def check(self, user_id: int, sid: int) -> TeacherStatus:
        return TeacherStatus.ACTIVE


# (url, JSON body, headers, timeout) -> (HTTP status, body bytes). Raises OSError when unreachable.
PostJson = Callable[[str, bytes, dict, float], tuple[int, bytes]]


def _urllib_post(url: str, body: bytes, headers: dict, timeout: float) -> tuple[int, bytes]:
    req = urllib.request.Request(url, data=body, headers=headers, method='POST')
    opener = urllib.request.build_opener(_NoRedirect)  # the request carries the Service Credential
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read() or b''


class RouterTeacherCheck:
    """Asks the router's Teacher Classes (router docs/contracts/teacher-classes) with the Service
    Credential and the Router Sign-in id `sid` (router ADR 0114). Keeps an ACTIVE answer for 60
    seconds per user id and `sid`. A refusal or an outage is never kept, and an outage does not make
    an old ACTIVE answer last longer."""

    def __init__(self, base_url: str, credential: str, *, post: PostJson = _urllib_post,
                 clock: Callable[[], float] = time.monotonic, timeout: float = TEACHER_CHECK_TIMEOUT_SECONDS):
        self.url = base_url.rstrip('/') + TEACHER_CLASSES_PATH
        self._credential = credential
        self._post = post
        self._clock = clock
        self._timeout = timeout
        self._active_until: dict[tuple[int, int], float] = {}
        self._lock = threading.Lock()

    def check(self, user_id: int, sid: int) -> TeacherStatus:
        key = (user_id, sid)
        now = self._clock()
        with self._lock:
            if self._active_until.get(key, 0.0) > now:
                return TeacherStatus.ACTIVE
        status = self._ask(user_id, sid)
        with self._lock:
            self._active_until = {k: until for k, until in self._active_until.items() if until > now}
            if status is TeacherStatus.ACTIVE:
                self._active_until[key] = now + TEACHER_CHECK_KEEP_SECONDS
            else:
                self._active_until.pop(key, None)
        return status

    def _ask(self, user_id: int, sid: int) -> TeacherStatus:
        headers = {
            'Authorization': f'Bearer {self._credential}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }
        body = json.dumps({'user_id': user_id, 'sid': sid}).encode('utf-8')
        try:
            status, answer = self._post(self.url, body, headers, self._timeout)
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as error:
            logger.error('teacher-classes failed (%s): %s', self.url, type(error).__name__)
            return TeacherStatus.UNAVAILABLE
        if status != 200:  # 401 means that the Service Credential is wrong
            logger.error('teacher-classes failed (%s): HTTP %s', self.url, status)
            return TeacherStatus.UNAVAILABLE
        try:
            value = json.loads(answer)
            accepted, reason = value.get('accepted'), value.get('reason')
        except (ValueError, AttributeError):
            accepted = reason = None
        if accepted is True:
            return TeacherStatus.ACTIVE
        if accepted is False:
            return TeacherStatus.SIGNED_OUT if reason == SIGNED_OUT_REASON else TeacherStatus.REVOKED
        logger.error('teacher-classes answer does not match the contract (%s)', self.url)
        return TeacherStatus.UNAVAILABLE


@dataclass
class TeacherAuthSettings:
    gateway: Gateway
    public_url: Optional[str]
    secure_cookies: bool
    teacher_check: TeacherCheck


def check_secret_key(secret_key: Optional[str], environment: str) -> None:
    """The secret key signs the Teacher cookie, so production refuses a weak one."""
    if environment != 'production':
        return
    if not secret_key or secret_key == DEFAULT_SECRET_KEY or len(secret_key) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            f'SECRET_KEY must be set to a random value of at least {MIN_SECRET_KEY_LENGTH} characters in production.'
        )


KNOWN_ENVIRONMENTS = ('development', 'production')


def check_environment(environment: Optional[str]) -> str:
    """FLASK_ENV must be named exactly. A missing or misspelled value would otherwise
    fall back to development and open the fake router in production."""
    if environment not in KNOWN_ENVIRONMENTS:
        raise RuntimeError(f'FLASK_ENV must be one of {", ".join(KNOWN_ENVIRONMENTS)}; got {environment!r}.')
    return environment


def configure_teacher_auth(app, environment: Optional[str], env=os.environ) -> TeacherAuthSettings:
    environment = check_environment(environment)
    check_secret_key(app.config.get('SECRET_KEY'), environment)
    is_production = environment == 'production'
    router_url = env.get('ROUTER_URL') or ''
    client_id = env.get('QUIZZES_OAUTH_CLIENT_ID') or DEFAULT_CLIENT_ID
    client_secret = env.get('QUIZZES_OAUTH_CLIENT_SECRET') or None
    service_credential = (env.get('ROUTER_SERVICE_CREDENTIAL') or '').strip() or None

    teacher_check: TeacherCheck
    if is_production:
        if not client_secret:
            raise RuntimeError('QUIZZES_OAUTH_CLIENT_SECRET must be set in production.')
        if not service_credential:
            raise RuntimeError('ROUTER_SERVICE_CREDENTIAL must be set in production.')
        router_url = router_url or DEFAULT_ROUTER_URL
        gateway = RouterGateway(router_url, client_id, client_secret)
        teacher_check = RouterTeacherCheck(router_url, service_credential)
        public_url = env.get('PUBLIC_URL') or DEFAULT_PUBLIC_URL
    elif router_url:
        gateway = RouterGateway(router_url, client_id, client_secret)
        if service_credential:
            teacher_check = RouterTeacherCheck(router_url, service_credential)
        else:
            logger.warning('ROUTER_SERVICE_CREDENTIAL is not set: Teacher requests skip the Teacher Classes check.')
            teacher_check = AcceptAllTeacherCheck()
        public_url = env.get('PUBLIC_URL') or None
    else:
        gateway = FakeRouterGateway(app.config['SECRET_KEY'])
        teacher_check = AcceptAllTeacherCheck()
        public_url = env.get('PUBLIC_URL') or None

    settings = TeacherAuthSettings(
        gateway=gateway,
        public_url=public_url.rstrip('/') if public_url else None,
        secure_cookies=is_production,
        teacher_check=teacher_check,
    )
    app.extensions['teacher_auth'] = settings
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=is_production,
    )
    app.register_blueprint(teacher_auth)

    @app.context_processor
    def _inject_teacher():
        return {'current_teacher': current_teacher()}

    return settings


def _settings() -> TeacherAuthSettings:
    return current_app.extensions['teacher_auth']


def _serializer(salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt=salt)


def own_origin() -> str:
    public_url = _settings().public_url
    if public_url:
        parts = urllib.parse.urlsplit(public_url)
        return f'{parts.scheme}://{parts.netloc}'
    return request.host_url.rstrip('/')


def callback_url() -> str:
    """The redirect URI registered on the router for this site."""
    return own_origin() + CALLBACK_PATH


def origin_is_own() -> bool:
    return (request.headers.get('Origin') or '').rstrip('/') == own_origin()


def refuse_bad_origin():
    """A write from another origin, even another *.vanscoding.com site, is refused (ADR 0007)."""
    return jsonify({'error': BAD_ORIGIN_NOTICE}), 403


def sign_teacher_cookie(teacher: Teacher) -> str:
    return _serializer(TEACHER_COOKIE_SALT).dumps(teacher.to_claims())


def current_teacher() -> Optional[Teacher]:
    """The signed-in Teacher, or None when the cookie is missing, forged, or has no `sid`.
    The cookie has no age limit of its own: Teacher Classes ends it with the Router Sign-in."""
    if 'teacher' in g:
        return g.teacher
    teacher = None
    ended = False
    value = request.cookies.get(TEACHER_COOKIE)
    if value:
        try:
            claims = _serializer(TEACHER_COOKIE_SALT).loads(value)
        except BadSignature:
            claims = None
        else:
            teacher = Teacher.from_claims(claims)
            # A cookie that this site signed but that has no `sid` counts as signed out (router ADR 0114).
            ended = teacher is None
    g.teacher = teacher
    g.teacher_cookie_ended = ended
    return teacher


def sign_out(response):
    """Clears the Teacher cookie on `response`, and forgets the Teacher for the rest of this request."""
    response.delete_cookie(TEACHER_COOKIE, path='/')
    g.teacher = None
    g.teacher_cookie_ended = False
    return response


# A router answer that signs the Teacher out -> (`?notice=` code, notice, API HTTP status).
_SIGN_OUT_ANSWERS = {
    TeacherStatus.SIGNED_OUT: (SIGNED_OUT, SIGNED_OUT_NOTICE, 401),
    TeacherStatus.REVOKED: (TEACHER_REVOKED, TEACHER_REVOKED_NOTICE, 403),
}


def _sign_out_for(status: TeacherStatus, is_api: bool):
    """Clears the Teacher cookie, and tells why: a JSON error on an API, a home page notice on a page."""
    notice_code, notice, http_status = _SIGN_OUT_ANSWERS[status]
    if is_api:
        response = jsonify({'error': notice})
        response.status_code = http_status
    else:
        response = redirect(url_for('index', notice=notice_code))
    return sign_out(response)


def teacher_required(view):
    """Pages and APIs for a signed-in Teacher. A write must come from this site's own origin.
    The router must still say that the Teacher is active and that the Router Sign-in behind the
    cookie has not ended: a refusal signs the Teacher out, and
    an outage refuses the request but keeps the Teacher cookie."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if request.method not in SAFE_METHODS and not origin_is_own():
            return refuse_bad_origin()
        is_api = request.path.startswith('/api/')
        next_path = request.full_path.rstrip('?')
        teacher = current_teacher()
        if teacher is None and g.get('teacher_cookie_ended'):
            return _sign_out_for(TeacherStatus.SIGNED_OUT, is_api)
        if teacher is None:
            if is_api:
                return jsonify({'error': LOGIN_REQUIRED_NOTICE}), 401
            return redirect(url_for('index', notice=LOGIN_REQUIRED, next=next_path))
        status = _settings().teacher_check.check(teacher.user_id, teacher.sid)
        if status in _SIGN_OUT_ANSWERS:
            return _sign_out_for(status, is_api)
        if status is TeacherStatus.UNAVAILABLE:
            if is_api:
                return jsonify({'error': ROUTER_UNAVAILABLE_NOTICE}), 503
            return redirect(url_for('index', error=LoginError.ROUTER_UNAVAILABLE.value, next=next_path))
        return view(*args, **kwargs)

    return wrapper


def safe_next(value: Optional[str]) -> str:
    """Only a path on this site; never another host (no open redirect)."""
    if value and value.startswith('/') and not value.startswith('//') and '\\' not in value:
        return value
    return '/teacher-dashboard'


def login_url(next_value: Optional[str] = None) -> str:
    """The sign-in start address; keeps `next` only when it is a safe path on this site."""
    if next_value and safe_next(next_value) == next_value:
        return url_for('teacher_auth.login', next=next_value)
    return url_for('teacher_auth.login')


def _cookie_kwargs(max_age: Optional[int], path: str = '/') -> dict:
    """`max_age` None makes a cookie that closes with the browser."""
    return {
        'max_age': max_age,
        'path': path,
        'httponly': True,
        'secure': _settings().secure_cookies,
        'samesite': 'Lax',
    }


teacher_auth = Blueprint('teacher_auth', __name__)


@teacher_auth.route('/auth/login')
def login():
    next_path = safe_next(request.args.get('next'))
    if current_teacher() is not None:
        response = redirect(next_path)
        response.delete_cookie(LOGIN_COOKIE, path=LOGIN_COOKIE_PATH)
        return response
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(48)
    nonce = secrets.token_urlsafe(24)
    pending = _serializer(LOGIN_COOKIE_SALT).dumps(
        {
            'state': state,
            'verifier': verifier,
            'nonce': nonce,
            'next': next_path,
            'retried': request.args.get('retry') == '1',
        }
    )
    try:
        authorize_url = _settings().gateway.authorize_url(
            redirect_uri=callback_url(),
            state=state,
            code_challenge=_b64url_sha256(verifier),
            nonce=nonce,
        )
    except LoginRefused as refused:
        logger.warning('Teacher login could not start: %s', refused)
        return redirect(url_for('index', error=refused.error.value))
    response = redirect(authorize_url)
    response.set_cookie(LOGIN_COOKIE, pending, **_cookie_kwargs(LOGIN_SECONDS, LOGIN_COOKIE_PATH))
    return response


@teacher_auth.route(CALLBACK_PATH)
def callback():
    try:
        pending = _serializer(LOGIN_COOKIE_SALT).loads(request.cookies.get(LOGIN_COOKIE, ''), max_age=LOGIN_SECONDS)
    except BadSignature:
        pending = None
    pending_dict = pending if isinstance(pending, dict) else None
    next_path = safe_next(pending_dict.get('next') if pending_dict else None)
    cancelled = bool(request.args.get('error'))
    retried = bool(pending_dict and pending_dict.get('retried') is True)

    def fail(error: LoginError):
        # A duplicate callback can arrive after the first one already signed the Teacher in.
        if not cancelled and current_teacher() is not None:
            response = redirect(next_path)
            response.delete_cookie(LOGIN_COOKIE, path=LOGIN_COOKIE_PATH)
            return response
        # One automatic retry. A cancel, or a second failure, shows the notice.
        if not cancelled and pending_dict is not None and not retried:
            return redirect(url_for('teacher_auth.login', next=next_path, retry='1'))
        response = redirect(url_for('index', error=error.value))
        response.delete_cookie(LOGIN_COOKIE, path=LOGIN_COOKIE_PATH)
        return response

    code = request.args.get('code')
    state = request.args.get('state')
    if (
        cancelled
        or pending_dict is None
        or not code
        or not state
        or not secrets.compare_digest(state, str(pending_dict.get('state', '')))
        or not isinstance(pending_dict.get('verifier'), str)
        or not isinstance(pending_dict.get('nonce'), str)
    ):
        return fail(LoginError.LOGIN_FAILED)

    try:
        teacher = _settings().gateway.complete_login(
            code=code,
            code_verifier=pending_dict['verifier'],
            redirect_uri=callback_url(),
            nonce=pending_dict['nonce'],
        )
    except LoginRefused as refused:
        logger.warning('Teacher login refused: %s', refused)
        return fail(refused.error)

    response = redirect(next_path)
    response.set_cookie(TEACHER_COOKIE, sign_teacher_cookie(teacher), **_cookie_kwargs(None))
    # Keep `next` so a duplicate callback can still return to the original page.
    response.set_cookie(
        LOGIN_COOKIE,
        _serializer(LOGIN_COOKIE_SALT).dumps({'next': next_path}),
        **_cookie_kwargs(LOGIN_SECONDS, LOGIN_COOKIE_PATH),
    )
    return response


@teacher_auth.route('/auth/logout', methods=['POST'])
def logout():
    """Clears this site's cookie, then sends the browser to the router's end-session endpoint,
    which ends the Router Sign-in, so every other website follows (router ADR 0114)."""
    if not origin_is_own():
        return refuse_bad_origin()
    end_session_url = _settings().gateway.end_session_url(post_logout_redirect_uri=own_origin() + '/')
    return sign_out(redirect(end_session_url, code=303))


@teacher_auth.route('/dev/fake-router/authorize', methods=['GET', 'POST'])
def fake_authorize():
    """Development only. Production never builds a FakeRouterGateway, so this answers 404 there."""
    gateway = _settings().gateway
    if not isinstance(gateway, FakeRouterGateway):
        return 'Not Found', 404
    params = request.values
    redirect_uri = params.get('redirect_uri', '')
    if redirect_uri != callback_url():
        return 'redirect_uri does not match this site', 400
    if request.method == 'GET':
        return render_template('fake_router_authorize.html', params=params)
    try:
        user_id = int(params.get('user_id', ''))
    except ValueError:
        return 'user_id must be a number', 400
    display_name = (params.get('display_name') or '').strip() or default_display_name(user_id)
    # The fake router keeps no Router Sign-in, so each sign-in gets a new made-up sid.
    teacher = Teacher(user_id=user_id, display_name=display_name, sid=secrets.randbelow(2**31) + 1)
    code = gateway.issue_code(teacher, params.get('code_challenge', ''), params.get('nonce', ''))
    query = urllib.parse.urlencode({'code': code, 'state': params.get('state', '')})
    return redirect(f'{redirect_uri}?{query}')
