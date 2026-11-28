# Making a DRF backend easy for a human to debug

## 1. Correlate everything with a request id
- Middleware assigns/accepts an id (validated `[A-Za-z0-9-]{8,64}`), stores it in a `contextvar`, adds it to every log line and the `X-Request-ID` response header
  (drop-in: `drf-security/assets/request_id.py`). A user's screenshot with the id leads straight to the logs.
- Client-supplied ids are labels, never authentication.
- Propagate the id to outbound HTTP calls and background tasks (copy it into task headers/args).
- Alternatives: `django-structlog` (adds request_id/user_id/ip as structured fields) or `asgi-correlation-id` (documented for FastAPI/Starlette; Django wiring is your own). Choose one, not both.

## 2. Logs
- stdout only (Twelve-Factor XI); let the platform ship them. JSON in production (`structlog` or a JSON formatter), human-readable in dev.
- Levels: `INFO` business events (invoice created), `WARNING` denied/throttled/suspicious, `ERROR` unexpected failures with `exc_info`.
- Constant message templates with `%s` args; never concatenate user input; strip CR/LF; cap sizes.
- Log **decisions and identifiers** (user id, object ids, outcome), not payloads. Never log passwords, tokens, Authorization/Cookie headers, session ids, full PII.
- `LOGGING["disable_existing_loggers"] = False` (True silently kills Django's loggers). Do not use `AdminEmailHandler(include_html=True)` in production (emails tracebacks and settings).
- Dev only: `DJANGO_LOG_LEVEL=DEBUG` shows every SQL query (very verbose).

## 3. Errors that explain themselves (to developers, not attackers)
- Central handler (`drf-security/assets/exceptions.py`): clients get a generic message + request id; the server logs the trace with context.
- Domain exceptions carry a stable `code` (`invoice_already_paid`) so frontends and tests branch on codes, not messages.
- Wrap external calls: log target, status, duration (no secrets); set timeouts; raise a domain error.

## 4. Sentry (or equivalent)
- `send_default_pii` off; `data_collection={"user_info": False}` on SDK 3.x unless you explicitly need user info; add `before_send`/event scrubbing for request bodies and sensitive headers (verify the scrubber options in the SDK docs).
- `traces_sample_rate` < 1.0 in production. Tag events with the request id.

## 5. Health and introspection
- `GET /health` -> 200 if the process is up (no DB). `GET /ready` -> checks DB/cache (cheap query), returns only `ok/fail` per component. Unauthenticated, no versions or hostnames, excluded from request-log noise.
- Expose the build/version via a header or log line at startup, not in a public endpoint.

## 6. Query visibility
- Dev: `django-debug-toolbar` (dev dependency only, `DEBUG`-gated) and `django-silk`/`nplusone` if useful.
- Tests: `assertNumQueries` on hot list endpoints; log slow queries via DB settings (`log_min_duration_statement`) in production.
- Set a DB statement timeout so one bad query cannot hang workers.

## 7. Reproducibility
- Factories (`factory_boy`) build realistic fake data; seed command for a local demo DB.
- Every bug gets a failing test before the fix; keep the test name = the bug.
- Management commands for admin/one-off tasks (Twelve-Factor XII); idempotent and logged.

## 8. Debugging playbook
1. Get the request id from the response header/user report. 2. Grep logs for it across web + worker. 3. Reproduce with a test (factory data + the same request).
4. Inspect the query count/SQL (`connection.queries` in a test, `EXPLAIN`). 5. Fix at the cause (selector/service), add the regression test. 6. Confirm no secret/PII landed in logs.
