# Senior engineering standards (the bar for every slice)

Complements `drf-clean-architecture` (structure) and `drf-security` (controls). When in doubt: boring, explicit, tested, observable.

## API design
- Resource-oriented REST under `/api/v1/`; nouns for resources, verbs via HTTP methods; actions that are not CRUD get explicit sub-resources (`POST /invoices/{id}/cancel/`).
- Correct status codes: 201 create, 204 empty success, 400 validation, 401 unauthenticated, 403 forbidden (404 to hide existence), 404, 405, 409 conflict/state, 415, 422 only if used consistently, 429 throttled; 5xx only for real failures.
- One error shape everywhere: `{"detail": "...", "code": "stable_machine_code", "errors": {field: [..]}, "request_id": "..."}`.
- Pagination on every list (capped), whitelisted filters/ordering, stable ordering (tie-break by id), no unbounded `limit`.
- Idempotency: unsafe retried operations (payments, bookings, webhooks) accept an idempotency key or are naturally idempotent; webhooks verify signatures and de-duplicate by event id.
- Versioning and deprecation policy; OpenAPI schema generated, validated and diffed in CI; no undocumented endpoints.
- Input/output serializers separate; no leaking of internal ids/fields; timestamps ISO-8601 UTC; money as decimals with currency, never floats.

## Data and persistence
- Constraints in the database (unique, check, FK `on_delete` chosen deliberately, `PROTECT` for audit/financial records); indexes for every filter/ordering used by endpoints.
- Transactions around multi-step writes; `select_for_update` for contended rows; `transaction.on_commit` for side effects; no network calls inside transactions.
- Migrations: small, reversible when possible, no data loss, backfills in separate steps, tested on an empty DB and on seeded data; never edit applied migrations.
- Soft delete / audit trail only where the spec needs it; retention and personal-data deletion paths for personal data.

## Errors, logging, observability
- Domain exceptions with stable codes; one central handler; no swallowed exceptions; unexpected errors logged with trace, request id, user id.
- Structured stdout logs; decisions and ids, never secrets or full PII; auth failures, denials, throttles and admin actions are audit-logged.
- `/health` (liveness) and `/ready` (dependencies); request id on every response; error monitoring with PII scrubbing; slow-query visibility.

## Testing
- Pyramid: unit (pure logic) -> service/selector (real DB) -> API (permissions, shapes) -> security suite -> few end-to-end flows.
- Every requirement tagged; every bug a regression test; deterministic (freeze time, seed randomness, factories); no sleeps; no network.
- Required per resource: permission matrix cells, isolation A/B, mass assignment, validation boundaries, query budget, error shape.
- Coverage is a signal, not a goal: mutation-style checks (break the code, see tests fail) on critical paths.

## Code quality
- Functions do one thing; small, named, typed; no dead code, commented-out blocks, TODOs or debug prints in delivered code.
- Names state intent; comments explain *why*; docstrings state contracts for services/selectors.
- Dependencies minimal, pinned, verified on PyPI, audited; no vendored secrets; config via env with fail-fast validation.
- Lint/format (`ruff`), types where practical (`mypy`/`pyright`), pre-commit hooks, CI running tests + audit + `check --deploy` + `pip-audit`.

## Security by default (see drf-security)
Deny by default; scope every query; explicit serializer fields; throttles on public endpoints; hardened settings; safe file handling; SSRF-safe fetches; signed webhooks; secrets from env; generic errors; red-team before release.

## Documentation and handoff
README (setup, env vars, run, test, deploy), architecture overview and decisions (ADR-style bullets in the plan), API docs (OpenAPI), runbook (deploy, rollback, backups, secrets rotation, monitoring/alerts, incident contacts), threat model and residual risks.

## Git hygiene (only when asked to commit)
Small cohesive commits (slice/wave), conventional messages, no secrets, no generated artefacts, reproducible build from a clean checkout.
