# Intake: getting the idea or the specification

## When nothing was provided
Stop and ask (client question tool if available, else plain text), in the user's language:

> Describe the backend you want to vibe-code: the idea, the main features, who will use it, and any constraints.
> You can also paste or point me to your specification (cahier des charges). Rough notes are fine - I will turn them into a precise, testable plan.

Do not start Step 1 until there is something to decompose. Never invent a product from the project's name.

## Accepted inputs
Free text; bullet lists; user stories; a spec file or folder; a README; a PDF/Word export (read it with the relevant tool);
screens/mockups described in words; "like <existing product> but ..."; an existing codebase to extend (brownfield).

## Optional prompts (offer, never demand)
- **Users and roles:** who uses it (visitors, customers, staff, admins, partners)? What may each do?
- **Core flows:** the 3-5 journeys that must work (e.g. register -> book -> pay -> receive confirmation).
- **Data:** what is stored? Any personal data, payments, health/children data, files/media?
- **Integrations:** payment provider, email/SMS, storage, identity provider, webhooks, third-party APIs?
- **Scale and deployment:** expected users/requests, hosting (VPS, PaaS, containers), HTTPS/proxy, multi-tenant?
- **Frontend:** who consumes the API (web SPA, mobile, partners)? Auth style (cookie vs bearer)?
- **Constraints:** languages (i18n), legal (GDPR), deadlines, existing stack or DB, things to avoid.

## Blocking questions (ask once, only if unanswered AND architecture-changing)
1. Does it handle payments, regulated or highly sensitive data? (changes threat model, logging, retention)
2. Single organisation or multi-tenant? (changes every queryset and permission)
3. Who authenticates and how? (public registration, invitation only, SSO; cookie vs bearer)
4. Which external services are mandatory? (affects SSRF/webhook/secrets design)
5. Where will it run? (proxy/TLS/IP trust, storage, scaling)
Everything else: choose the safe, conventional default and record it under **Assumptions** in the plan.

## Default assumptions (record them, let the user override)
| Topic | Default |
|-------|---------|
| Python/Django/DRF | latest supported releases; versions pinned; `pip-audit` clean |
| Database | PostgreSQL; SQLite only for the throwaway test settings |
| Auth | custom user model; email login; JWT in HttpOnly cookies with CSRF enforcement (browser clients) or short bearer tokens (mobile/partners); rotation + blacklist |
| Roles | Django groups + explicit permission classes; deny by default |
| API style | REST/JSON, `/api/v1/`, OpenAPI via drf-spectacular, cursor/page pagination with caps, consistent error body with `code` and request id |
| Files | validated, random names, private storage, signed URLs |
| Async | none until needed; if needed Celery/RQ with idempotent tasks |
| Observability | stdout JSON logs with request id, health/ready endpoints, Sentry optional with PII off |
| Tests | Django test runner + factories; security suite from `drf-pentest/assets` |
| Config | env vars, `.env.example`, fail-fast on missing required settings |
| i18n/time | UTC storage, ISO-8601, translatable messages only if the spec asks |

## Brownfield discovery (read before planning)
1. `manage.py`, settings, `INSTALLED_APPS`, `urls.py` tree, `requirements*`, CI files, README, existing tests and how they run.
2. Run the existing test suite and `audit.py` to establish the **baseline** (record failing tests as pre-existing, do not blame the new work).
3. Map auth, roles, tenancy, public endpoints, background jobs, secrets sources.
4. Decide integration strategy: extend in place following the project's conventions; introduce `drf-clean-architecture` layering only for new/touched code.
5. Create `.drf-build/` with the plan describing **only the delta** plus the baseline findings to be handled.
