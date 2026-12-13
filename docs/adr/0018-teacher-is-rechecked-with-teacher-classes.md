# Each Teacher request asks the router's Teacher Classes

Status: accepted. It replaces the "no Service Credential" part of ADR 0007.

ADR 0007 kept the Teacher in a signed cookie for 12 hours and did not ask the router again. A Teacher who was disabled or lost the teacher role kept the Teacher pages and APIs for up to 12 hours. road-test and club-booking-board already ask the router on each Teacher request, so this system now does the same (VC-201).

Each request through `teacher_required` asks `POST {ROUTER_URL}/internal/teacher-classes` with this system's Service Credential (router `docs/contracts/teacher-classes`). The check runs after the `Origin` check and after the cookie check, so a request with no Teacher cookie never reaches the router. This system reads only `accepted` and ignores the Classes.

- `accepted: true`: the request goes on. The answer is kept for 60 seconds for each router user id.
- `accepted: false`: the Teacher is signed out. The Teacher cookie is cleared. A page goes to the home page with `?notice=teacher_revoked`. An API answers 403.
- Any other answer (no connection, a timeout after 3 seconds, a status other than 200, or a body outside the contract): the request is refused, and the cookie stays. A page goes to the home page with `?error=router_unavailable`. An API answers 503. A refusal or an outage is never kept, and an outage does not extend a kept answer.

## Considered Options

- **Keep ADR 0007 (no check during the 12 hours)**: rejected. The 12-hour gap was acceptable for one Teacher, but other people now get the teacher role, and removing a Teacher must take effect quickly.
- **Make the Teacher cookie shorter instead**: rejected. The Teacher would sign in again many times a day, and a disabled Teacher would still keep access until the cookie ends.
- **Sign the Teacher out when the router is down**: rejected. An outage is not the Teacher's fault. road-test also keeps the Teacher signed in during an outage.

## Consequences

- Production needs `ROUTER_SERVICE_CREDENTIAL`, or the app does not start. Its SHA-256 must be in the router's `VCR_SERVICE_TOKENS` before the deploy.
- In development, the fake router accepts every Teacher. A real router with no `ROUTER_SERVICE_CREDENTIAL` skips the check and logs a warning.
- A disabled Teacher keeps access for at most 60 seconds. Each gunicorn worker keeps its own answers.
- The page header on a page without `teacher_required`, such as the home page, can still show the Teacher until the next Teacher request.
