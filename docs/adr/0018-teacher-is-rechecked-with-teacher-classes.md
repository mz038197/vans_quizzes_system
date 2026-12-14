# Each Teacher request asks the router's Teacher Classes

Status: accepted. It replaces the "no Service Credential" part of ADR 0007. Amended in December 2026 for router ADR 0114: a sign-out anywhere signs out everywhere within 60 seconds. The request now carries `sid`, and the answer `signed_out` signs the Teacher out. The Teacher cookie closes with the browser, and 登出 goes to the router.

ADR 0007 kept the Teacher in a signed cookie for 12 hours and did not ask the router again. A Teacher who was disabled or lost the teacher role kept the Teacher pages and APIs for up to 12 hours. road-test and club-booking-board already ask the router on each Teacher request, so this system now does the same (VC-201).

Each request through `teacher_required` asks `POST {ROUTER_URL}/internal/teacher-classes` with this system's Service Credential (router `docs/contracts/teacher-classes`). The body has the router user id and `sid`. The check runs after the `Origin` check and after the cookie check, so a request with no Teacher cookie never reaches the router. This system reads only `accepted` and `reason`, and it ignores the Classes.

- `accepted: true`: the request goes on. The answer is kept for 60 seconds for each router user id and `sid`.
- `accepted: false` with `reason: signed_out`: the Router Sign-in that `sid` names has ended. The Teacher is signed out, and the Teacher cookie is cleared. A page goes to the home page with `?notice=signed_out`. An API answers 401.
- `accepted: false` with any other `reason`: the Teacher is signed out. The Teacher cookie is cleared. A page goes to the home page with `?notice=teacher_revoked`. An API answers 403.
- Any other answer (no connection, a timeout after 3 seconds, a status other than 200, or a body outside the contract): the request is refused, and the cookie stays. A page goes to the home page with `?error=router_unavailable`. An API answers 503. A refusal or an outage is never kept, and an outage does not extend a kept answer.

## The Teacher cookie and 登出 (router ADR 0114)

- `sid` is the `sid` claim of the teacher ID token: the id of the Router Sign-in that made the token. The signed Teacher cookie keeps `sid` next to the router user id. A sign-in whose ID token has no integer `sid` fails with `?error=login_failed`.
- A Teacher cookie with no `sid`, such as a cookie from before VC-237, counts as signed out. This system clears it as for `signed_out` and does not ask the router. Each Teacher signs in once more after the deploy.
- The Teacher cookie has no `Max-Age`, and this system does not check its age. It closes with the browser. The Router Sign-in sets the real limit, two hours, through `signed_out`.
- 登出 (`POST /auth/logout`) keeps the `Origin` check. It clears the Teacher cookie. Then it sends the browser with a 303 to the router's `end_session_endpoint` from discovery. The URL has `client_id` and `post_logout_redirect_uri`, which is this site's home page. When discovery does not answer, it uses `{ROUTER_URL}/oauth/logout`. The router ends the Router Sign-in. Then the router sends the browser to Google's sign-out, not back to this site.
- In development, the fake router makes a new `sid` for each sign-in, and 登出 goes back to the home page.

## Considered Options

- **Keep ADR 0007 (no check during the 12 hours)**: rejected. The 12-hour gap was acceptable for one Teacher, but other people now get the teacher role, and removing a Teacher must take effect quickly.
- **Make the Teacher cookie shorter instead**: rejected. The Teacher would sign in again many times a day, and a disabled Teacher would still keep access until the cookie ends.
- **Sign the Teacher out when the router is down**: rejected. An outage is not the Teacher's fault. road-test also keeps the Teacher signed in during an outage.
- **Keep the 12-hour Teacher cookie next to `sid`**: rejected. The Router Sign-in already ends after two hours, and router ADR 0114 asks every website cookie to close with the browser.
- **Clear only this site's cookie on 登出**: rejected. The Router Sign-in would stay, so the next 登入 would sign the same Teacher in again at once, and other websites would stay signed in (router ADR 0114).

## Consequences

- Production needs `ROUTER_SERVICE_CREDENTIAL`, or the app does not start. Its SHA-256 must be in the router's `VCR_SERVICE_TOKENS` before the deploy.
- In development, the fake router accepts every Teacher. A real router with no `ROUTER_SERVICE_CREDENTIAL` skips the check and logs a warning.
- A disabled Teacher keeps access for at most 60 seconds. Each gunicorn worker keeps its own answers.
- After a sign-out anywhere, or when the Router Sign-in reaches its two-hour limit, the Teacher keeps access here for at most 60 seconds.
- 登出 ends on Google's sign-out page, not on this site.
- The page header on a page without `teacher_required`, such as the home page, can still show the Teacher until the next Teacher request.
