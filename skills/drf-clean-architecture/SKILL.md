---
name: drf-clean-architecture
description: Use when writing, restructuring or reviewing Django REST Framework code to make it modular, readable, testable and easy for a human to debug - thin views, services for writes, selectors for reads, one API per operation, explicit input/output serializers, central permissions/exceptions/logging, request ids, settings layout, typing, test structure, N+1 control. Also the fixing style for drf-security findings (security by structure) and for vibe-coded spaghetti that must be refactored safely.
license: MIT
compatibility: Django 4.2+/DRF 3.14+, Python 3.9+. Conventions follow the HackSoft Django Styleguide and the Twelve-Factor App; adapt to the project's existing style before introducing new patterns.
metadata:
  version: "1.2.2"
  author: BrainCoder3
  standards: "HackSoft Django-Styleguide; Twelve-Factor App; Django logging docs; OWASP Logging/Error Handling cheat sheets"
---

# drf-clean-architecture - code a human can read, audit and debug at 3 a.m.

Security and maintainability are the same discipline: **one obvious place for every rule**. If a permission, a query scope or
a business rule exists in five copy-pasted places, one of them will be wrong. Structure the code so each rule lives once,
is named, is tested, and is logged.

## When to apply
- New feature or endpoint; refactor of a "god view"/fat serializer; fixing a `drf-security` finding; onboarding onto vibe-coded code.
- **Follow the project's existing conventions first.** Introduce this layout incrementally (new code + touched code), never a big-bang rewrite.

## The layering (who may do what)

| Layer | Responsibility | Must NOT |
|-------|----------------|----------|
| **Model** | Data shape, DB constraints (`CheckConstraint`, `UniqueConstraint`), tiny derived `@property`, simple non-relational `clean()` | call external services, hold workflows, query other apps |
| **Selector** (`selectors.py`) | **Reads.** Named queries that scope to the caller (`invoice_list(user=...)`), `select_related/prefetch_related`, filters | write, send email, mutate |
| **Service** (`services.py`) | **Writes + business rules.** Keyword-only args, type hints, `@transaction.atomic`, `full_clean()` before `save()`, raises domain exceptions, `transaction.on_commit` for side effects | touch `request`, return HTTP, know about serializers |
| **API/View** (`apis.py` or `views.py`) | **Thin:** authenticate/permit, validate input with an *input serializer*, call ONE service/selector, shape output with an *output serializer* | contain business logic, query the ORM ad hoc, build SQL |
| **Serializer** | Input validation and output shaping only. Prefer `Serializer` over `ModelSerializer`; explicit fields | contain business rules, do queries per object (N+1) |
| **Permissions/Throttles/Pagination/Exceptions** (`core/`) | Central, reusable, tested, named | be re-implemented per view |
| **Tasks/commands** | Thin wrappers calling services (importing inside the task body avoids cycles) | duplicate logic |

Rule of thumb: *"If I change this business rule, how many files do I touch?"* The answer should be one (the service).

## Conventions that pay off
- **One API per operation:** `InvoiceCreateApi`, `InvoiceListApi`, `InvoiceDetailApi`, `InvoiceCancelApi` (`APIView`/`GenericAPIView`), each with nested `InputSerializer` / `OutputSerializer`. Avoid `ModelViewSet` that exposes every verb by default; if you keep viewsets, restrict `http_method_names` and put the logic in services.
- **Naming:** services `<entity>_<action>` (`invoice_create`), selectors `<entity>_<verb>` (`invoice_list`, `invoice_get_for_user`), tests `test_<thing>.py`, classes `<Thing>Tests`.
- **Scoping lives in selectors/managers:** `Invoice.objects.visible_to(user)` is the *only* way views get invoices. Security reviewers audit one function.
- **Domain exceptions + one handler:** services raise `ApplicationError`-style exceptions; the central handler converts them to `{detail, code}` with the right status and a request id. No `try/except Exception: pass`, no `str(e)` in responses.
- **Typing and linting:** type hints on services/selectors; `ruff` (lint+format) in pre-commit; `mypy`/`pyright` where practical.
- **Settings:** one `base` driven by env vars, feature flags default to the safe state, `.env.example` committed, required variables validated at startup (fail fast). Read env in one place.
- **Transactions:** wrap multi-step writes in `transaction.atomic`; use DB constraints for invariants (uniqueness, state checks), not only Python checks; use `select_for_update` for contended rows; idempotency keys for payment-like flows.
- **Performance by default:** list endpoints paginated; `select_related/prefetch_related` in selectors; `assertNumQueries` tests on hot lists.
- **No signals/`save()` overrides for business logic** (hidden control flow is un-debuggable); explicit service calls instead.

## Debuggability (see [references/debuggability.md](references/debuggability.md))
Request id on every log line and response header; structured stdout logs; domain-specific log messages at decision points
(who, what, which object ids - never secrets); errors carry context; `/health` (liveness) and `/ready` (DB/cache) endpoints;
Sentry with PII scrubbing; query counts visible in dev; reproducible test data via factories; management commands for admin tasks.

## Safe refactoring procedure (when the code is already messy)
1. **Characterise:** write tests that pin the current externally visible behaviour (status codes, payloads, permissions). Include the security tests from `drf-pentest`.
2. **Extract** one rule at a time: view body -> service/selector; keep the API unchanged; run tests after each step.
3. **Centralise** duplicated permission/scoping/filter code into `core/` or selectors; delete the copies.
4. **Tighten:** explicit serializer fields, domain exceptions, constraints.
5. **Re-run** `drf-security` audit and the security tests; compare route inventory (OpenAPI diff) to be sure nothing appeared or vanished.
Do not mix a refactor and a behaviour change in one commit.

## Review checklist (use on every diff)
- [ ] View < ~30 lines: parse -> call -> respond. No ORM chains, no business `if`s.
- [ ] Reads go through a selector that scopes to the caller; writes go through a service.
- [ ] Input and output serializers are separate and explicit (no `__all__`).
- [ ] Permissions explicit and central; throttle scope on public/expensive endpoints.
- [ ] Domain exceptions, not `Exception`; nothing swallowed; logs carry ids but no secrets.
- [ ] Transactions/constraints protect invariants; side effects after commit.
- [ ] N+1 checked; pagination present; no unbounded queries.
- [ ] Tests: service (logic), API (permissions/status/shape), selector (scoping); security regression test for anything auth-related.
- [ ] Names say what things do; comments explain *why*, not *what*; no dead code or commented-out blocks.

## Anti-patterns to remove on sight
God views; business logic in serializers/`save()`/signals; `objects.all()` in views; the same query copied in three views;
`except Exception: pass`; returning `str(e)`; boolean flag arguments that change behaviour; 300-line functions; settings
scattered across modules; `print()` debugging committed; magic strings for statuses/roles (use `TextChoices`); mutable default
arguments; circular imports "fixed" with function-level imports everywhere (design the dependency direction instead).

## References
- [references/layout-and-conventions.md](references/layout-and-conventions.md) - folder layout, naming, settings, tooling
- [references/debuggability.md](references/debuggability.md) - logging, request ids, health, Sentry, query visibility
- [references/testing.md](references/testing.md) - pyramid, factories, what to test where, security tests
- [assets/example_feature.py](assets/example_feature.py) - a complete small feature across all layers
