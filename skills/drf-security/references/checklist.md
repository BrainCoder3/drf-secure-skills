# DRF security checklist (IDs are citable in reports)

Answer each item YES / NO / N-A. Every NO is a finding; cite its ID. Sources: OWASP API Security Top 10 2023, OWASP Cheat
Sheet Series (REST, Django, Authorization, Mass Assignment, File Upload, SSRF, CSRF, Password Storage, Logging, Error
Handling, Secrets), Django 5.2 security docs and deployment checklist, DRF docs. Rule hints: `audit.py --explain <RULE>`.

## CFG - Defaults and configuration (API8)
- CFG-01 `DEFAULT_PERMISSION_CLASSES` set and not `AllowAny` (DRF default is AllowAny = everything public). [DRF001]
- CFG-02 `DEFAULT_AUTHENTICATION_CLASSES` set on purpose (DRF default: Session + Basic). [DRF002]
- CFG-03 `DEFAULT_THROTTLE_CLASSES` + `DEFAULT_THROTTLE_RATES` set (default: none). [DRF003]
- CFG-04 `DEFAULT_PAGINATION_CLASS` + `PAGE_SIZE`, paginator `max_page_size` set (default: none). [DRF004]
- CFG-05 Renderers: `JSONRenderer` only in production; `DEFAULT_PARSER_CLASSES` limited to what is used. [DRF005]
- CFG-06 Custom `EXCEPTION_HANDLER`: generic body for unhandled errors, trace logged server-side. [DRF006]
- CFG-07 `DEBUG` defaults to False; `DEBUG_PROPAGATE_EXCEPTIONS` False. [DJ002, DJ018]
- CFG-08 `SECRET_KEY` from env, app refuses to start without it, >= 50 random chars, rotation via `SECRET_KEY_FALLBACKS`. [DJ001]
- CFG-09 `ALLOWED_HOSTS` explicit; never `*`; never read `request.META["HTTP_HOST"]` directly (use `get_host()`). [DJ003]
- CFG-10 API schema/docs (drf-spectacular, swagger, redoc) admin-only or off in production. [DRF007]
- CFG-11 Django admin disabled in production, or behind VPN/2FA on a non-default path. [DJ019]
- CFG-12 `manage.py check --deploy` clean with production env vars. [DEPLOY001]
- CFG-13 Production cache is a shared backend (Redis/Memcached), not per-process `LocMemCache` (throttles depend on it).
- CFG-14 One settings module + env-driven toggles (no forked prod/dev files drifting apart); `.env.example` committed, `.env` ignored. [ENV002]

## AC - Access control (API1 BOLA, API5 BFLA) - the #1 real-world failure
- AC-01 Every non-public view has an explicit, reviewed permission set; each `AllowAny` has a comment saying why. [AUTHZ001, AUTHZ002, AUTHZ008]
- AC-02 `get_queryset()` of every authenticated view is scoped (owner/org/role); no bare `Model.objects.all()`. [AUTHZ005]
- AC-03 Overridden `get_object()` calls `check_object_permissions`; function views call it manually. [AUTHZ004]
- AC-04 Lookups by id go through a scoped queryset, not `Model.objects.get(pk=...)`/`get_object_or_404(Model, ...)`. [AUTHZ011]
- AC-05 Create paths: related objects referenced by id (FK/M2M) belong to the caller (object permissions do NOT run on create). [SER002]
- AC-06 List endpoints filter the queryset (object permissions are not applied per item on list).
- AC-07 Nested routes scope the parent too (`/orgs/<id>/items/` must prove access to org `<id>`).
- AC-08 Custom `@action`s declare their own permissions; unsafe verbs checked separately from reads. [AUTHZ007]
- AC-09 `DjangoModelPermissions` does not check GET: add `view` perms via `perms_map` or scope the queryset.
- AC-10 `http_method_names`/`ReadOnlyModelViewSet` used so unintended PUT/DELETE do not exist; reject others with 405.
- AC-11 Role, tenant, owner, price, status come from the server (token/DB), never from body/query/header. [AUTHZ006]
- AC-12 Objects the caller must not know exist return 404, not 403.
- AC-13 Static/media/files follow the same access policy as the objects they belong to.
- AC-14 State machines enforced server-side (cannot confirm before pay, cannot skip steps, no replay).
- AC-15 Management/health/metrics endpoints are not public (or reveal nothing sensitive).
- AC-16 Role x resource matrix exists and every cell has a test. [TS-02]

## DX - Data exposure and mass assignment (API3)
- DX-01 Serializers use explicit `fields`; no `"__all__"`; no `exclude`. [SER003, SER004]
- DX-02 Privileged fields (`is_staff`, `is_superuser`, `role`, `groups`, `permissions`, `owner`, `user`, `organization`, `status`, `verified`, price/balance) are read-only or absent from write serializers. [SER001]
- DX-03 `read_only_fields` does not apply to explicitly declared fields: set `read_only=True` on the field itself.
- DX-04 Separate read/write and public/admin serializers when shapes differ; public output has no emails, internal ids, notes, tokens, provider ids.
- DX-05 `SerializerMethodField`/nested serializers do not leak related objects the caller cannot see.
- DX-06 No `**request.data` / `setattr` loops into models or `QuerySet.update`. [MASS001]
- DX-07 Filter/ordering/search params whitelisted (`filterset_fields`, `ordering_fields`); no `filter(**request.GET)`. [FILTER001]
- DX-08 Responses never contain password hashes, tokens, API keys, internal URLs. (probe `sensitive-key`)

## AU - Authentication and sessions (API2)
- AU-01 Access token <= 15 min; refresh rotation + blacklist; bounded refresh lifetime. [JWT001, JWT002]
- AU-02 Algorithm pinned; key from env; `alg: none` never accepted; `iss`/`aud`/`exp` validated; `jti` denylist on logout. [JWT003]
- AU-03 Token cookies HttpOnly + Secure + SameSite + narrow Path; **CSRF enforced on unsafe methods when auth is cookie-based**. [DJ015]
- AU-04 No tokens in URLs, localStorage, logs.
- AU-05 Login/refresh/reset/register throttled per IP **and** per account; backoff/lockout (django-axes or custom).
- AU-06 Generic error messages and equal timing: no user enumeration on login/reset/register.
- AU-07 Reset/verification tokens single-use, short expiry, bound to the user and password state.
- AU-08 Argon2 hasher first; all validators enabled; `create_user` paths run validators. [DJ010, DJ011]
- AU-09 Sessions/tokens revoked on logout, password change, deactivation, role change.
- AU-10 MFA available for staff/admin accounts; admin actions logged.
- AU-11 `TokenAuthentication` (no expiry, one token/user) not used for sensitive APIs; `obtain_auth_token` throttled.
- AU-12 `LoginRequiredMiddleware` does not protect DRF views: DRF auth+permissions must.

## IN - Input validation and injection (API8)
- IN-01 No string-built SQL (`raw`, `extra`, `RawSQL`, `cursor.execute`); parameters passed separately. [INJ001, INJ002]
- IN-02 No `eval/exec/pickle/marshal/yaml.load/shell=True/os.system` on any influenced data. [INJ003-005]
- IN-03 Serializer validation: lengths, choices, ranges, regex anchored, URL scheme allowlist, list/nesting caps (`ListField(max_length=)`).
- IN-04 Content-Type enforced (415), oversized body (413), unacceptable Accept (406); unknown JSON fields ignored or rejected deliberately.
- IN-05 Rich text sanitised with an allowlist (`nh3`); no `mark_safe`/`|safe` on user data; `json_script` for template data. [INJ006]
- IN-06 No user-controlled filesystem paths; `os.path.join` with user input resolved and checked against a base dir. [PATH001, PATH002]
- IN-07 Redirect targets validated (`url_has_allowed_host_and_scheme`); no open redirects.

## UP - Uploads (OWASP File Upload)
- UP-01 Extension allowlist after decoding; reject double extensions, null bytes, `:`; never trust `Content-Type`.
- UP-02 Content validated (Pillow decode / magic), re-encode images, strip metadata; size, pixel and decompression limits.
- UP-03 Random server-side filenames; client name never used for paths. [PATH002]
- UP-04 Stored outside the web root or on object storage; never executable/served as HTML; `nosniff`; separate registrable domain for user content.
- UP-05 Private files behind signed, expiring URLs; upload endpoint authenticated, throttled, CSRF-protected.
- UP-06 SVG/PDF/HTML/archives refused or sanitised; AV/CDR where available.

## NET - Outbound requests, webhooks, third parties (API7 SSRF, API10)
- NET-01 Server-side fetch of user URLs: scheme+host allowlist, DNS-resolve and block private/loopback/link-local/metadata IPs (check every A/AAAA, connect to the validated IP), no redirects, timeout, size cap. [SSRF001]
- NET-02 Every `requests/httpx` call has `timeout=`; no `verify=False`. [NET001, NET002]
- NET-03 Webhooks: HMAC verified with constant-time compare, timestamp window, replay protection, payload validated by a serializer; `csrf_exempt` only here. [CSRF001]
- NET-04 Third-party API responses validated before use/storage; secrets for them in env.
- NET-05 Cloud metadata endpoints unreachable from the app (IMDSv2 only / network policy).

## RS - Resource consumption and abuse (API4, API6)
- RS-01 Scoped throttles on login, refresh, register, reset, contact/booking/newsletter, search, upload, export. [AUTHZ003]
- RS-02 Client IP derivation cannot be spoofed: `NUM_PROXIES` / trusted-proxy aware throttle; never believe raw `X-Forwarded-For`.
- RS-03 Limits also enforced at the proxy/WAF (DRF throttles are cache-based and non-atomic; they are not a DoS or brute-force shield).
- RS-04 `max_page_size`, `DATA_UPLOAD_MAX_MEMORY_SIZE`, `DATA_UPLOAD_MAX_NUMBER_FIELDS`, request timeouts, DB statement timeout. [DJ012]
- RS-05 Expensive endpoints (export, report, search, fan-out) authenticated, cached or queued; no N+1 on list endpoints.
- RS-06 Sensitive business flows (signup, booking, purchase, invite, coupon) have anti-automation: verification, quotas, idempotency keys.
- RS-07 Email/SMS-sending endpoints cannot be used to spam a target (throttle per target address too).

## TR - Transport, headers, CORS, CSRF (API8)
- TR-01 `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`; TLS terminated with modern protocols. [DJ006]
- TR-02 HSTS ramped to >= 31536000 once HTTPS-only is certain; subdomains/preload only if intended. [DJ007]
- TR-03 `SECURE_CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS="DENY"`, `SECURE_REFERRER_POLICY="same-origin"` (never `no-referrer`: breaks CSRF over HTTPS), COOP default. [DJ008]
- TR-04 CSP set (Django 6: `SECURE_CSP`; older: django-csp or proxy). [DJ009]
- TR-05 `SECURE_PROXY_SSL_HEADER` only behind a proxy that overwrites `X-Forwarded-Proto`. [DJ016]
- TR-06 CORS: explicit origin list, no wildcard, no `null`, credentials only with explicit origins. [DJ004, DJ005]
- TR-07 `CSRF_TRUSTED_ORIGINS` explicit with scheme; `@csrf_exempt` only for signed webhooks. [DJ017]
- TR-08 No state change on GET/HEAD/OPTIONS; `Cache-Control: no-store` on private API responses.
- TR-09 DB connections use TLS (`sslmode=require`/`verify-full`). [DJ013]

## SE - Secrets
- SE-01 No secrets in source, images, CI logs or git history (`gitleaks`); `.env` untracked. [SEC001, ENV001]
- SE-02 Secrets per environment, least privilege, rotated; rotate immediately after any exposure.
- SE-03 Application DB role is least-privilege (no superuser/DDL at runtime); RLS for multi-tenant tables where available.
- SE-04 CI uses short-lived credentials (OIDC) rather than long-lived keys.

## LG - Logging, errors, monitoring (API10)
- LG-01 Log auth success/failure, 401/403, throttle hits, validation floods, uploads, admin/role changes with request id, user id, IP. [DJ014]
- LG-02 Never log passwords, tokens, Authorization/Cookie headers, full PII; strip CR/LF from logged input; constant message templates. [LOG001]
- LG-03 Structured logs to stdout; central store with integrity and retention; alerts on auth-failure and 5xx spikes.
- LG-04 Unhandled errors: generic body, trace server-side; 4xx for client faults, 5xx only for real failures. [ERR001, DRF006]
- LG-05 Error monitoring (Sentry) with PII scrubbing; `send_default_pii` off.
- LG-06 `X-Request-ID` returned to clients so a user report maps to a log line.

## SC - Supply chain and inventory (API9, API10)
- SC-01 Dependencies pinned; `pip-audit` clean in CI; Django/DRF on supported security releases. [DEP001, DEP002]
- SC-02 Every new dependency verified on PyPI (exact name, maintainers, downloads) before install: AI assistants hallucinate package names.
- SC-03 Route inventory kept (OpenAPI schema committed/diffed); no orphan debug/test endpoints; old API versions retired. The schema generates with zero warnings (`manage.py spectacular --fail-on-warn --validate`), declares the auth scheme (`assets/openapi_auth_extension.py`) and is guarded by a test (`drf-pentest/assets/test_openapi_schema.py`).
- SC-04 `bandit` and `semgrep` (p/django) in CI; Dependabot/Renovate on.
- SC-05 Production image/host patched; no dev packages or debug tools in production.

## TS - Tests that prove it
- TS-01 Anonymous -> 401/403 on every non-public route (schema-driven sweep).
- TS-02 Cross-user/cross-tenant read, update, delete, list, nested, custom action -> denied.
- TS-03 Mass assignment attempt (`is_staff`, `owner`, `role`, `status`) ignored on create and update.
- TS-04 Throttling returns 429 on login/register/public forms.
- TS-05 Oversized body/upload/page size rejected; malformed JSON -> 4xx not 5xx.
- TS-06 Public serializer output asserted against a forbidden-keys list.
- TS-07 Each past vulnerability has a regression test.

## AR - Architecture that keeps it secure (see drf-clean-architecture)
- AR-01 Business rules in services/selectors, views thin: one place to audit per rule.
- AR-02 Permissions, throttles, exception handler, pagination, logging are central modules reused by every app.
- AR-03 Query scoping lives in selectors/managers (`visible_to(user)`), not copy-pasted in views.
- AR-04 Settings validated at startup; feature flags default to the safe state.
