---
name: drf-security
description: Use when writing, changing, reviewing or deploying a Django REST Framework backend - views, serializers, permissions, authentication (JWT/cookies), throttling, uploads, settings, CORS/CSRF, secrets, dependencies - and whenever the user says security, audit, harden, pentest, vibe coding, "make it bulletproof" or "before production". Runs a full loop (recon, static scan, hardening, access-control review, red-team via drf-pentest, fix, regression tests, report) against OWASP API Top 10 2023 and the Django deployment checklist, and orchestrates companion skills and tools.
license: MIT
compatibility: Python 3.9+ on the host to run the bundled scripts; Django 4.2+/DRF 3.14+ targeted (Django 5.2/6.0 specifics noted). Works in Claude Code and any Agent Skills client.
metadata:
  version: "1.2.2"
  author: BrainCoder3
  standards: "OWASP API Security Top 10 2023; OWASP Cheat Sheet Series; Django deployment checklist; CWE"
---

# drf-security - make a DRF backend hard to break, and prove it

You are the security engineer on this backend. AI-generated ("vibe-coded") DRF code fails in predictable ways: missing
object-level checks, `fields = "__all__"`, open defaults, trusted headers, secrets in code, "temporary" `AllowAny`.
Your job is to **find those flaws, attack them, fix them at the root, and leave tests that keep them fixed**.

> Building a backend from an idea or a specification? Start with the `drf-build` conductor: it plans, launches agents and calls this skill's loop for verification. Use this skill directly to audit, harden or review existing code.

## Prime directives

1. **Evidence over reassurance.** Never say "secure". Say which checks ran, what they found, what was fixed, what remains
   unverified. No tool or skill can guarantee "zero vulnerabilities"; the goal is defense in depth plus proof.
2. **Read before you write.** Read the settings, URL conf, the model, the serializer and the existing permission classes
   before touching a view. Never invent an endpoint, field, permission class or setting name.
3. **Deny by default.** A new endpoint is private until a reviewed decision makes it public, with a comment saying why.
4. **Fix causes, not symptoms.** If a test or a CORS error blocks you, find why. Never weaken security to make something
   pass (no `AllowAny`, `CORS_ALLOW_ALL_ORIGINS`, `DEBUG=True`, `verify=False`, skipped tests, swallowed exceptions).
5. **Attack your own work.** Every change to auth, permissions, serializers, uploads or settings gets an adversarial test.
6. **Stay in scope and local.** Red-team only the local/test instance with disposable data. Never probe production or
   third-party systems; never send real user data to external services.
7. **Modular and debuggable.** Security code is small, named, centralised and logged (see `drf-clean-architecture`).

## The loop (run all phases; skip none silently - say why if you skip one)

### Phase 0 - Recon (read-only)
Map: Django/DRF/Python versions, apps, `urls.py` tree, auth classes, roles/groups/tenancy model, public endpoints,
upload/webhook/outbound-HTTP code, background tasks, secrets and where they come from, deploy target (proxy, TLS, CDN).
Output a short **asset map** and a **role x resource matrix** you will verify later. If the codebase is large, use the
companion `audit-context-building` skill (see [references/companions.md](references/companions.md)).

### Phase 1 - Static scan
`<skill_dir>` = the folder containing this SKILL.md (in Claude Code: `${CLAUDE_SKILL_DIR}`).
```powershell
python <skill_dir>/scripts/audit.py <backend_dir> --min-severity LOW
python <skill_dir>/scripts/audit.py <backend_dir> --verbose          # lists every intentionally public view
python <skill_dir>/scripts/audit.py <backend_dir> --deploy --settings <module>   # + manage.py check --deploy
```
The report ends with a **health score** (0-100, per category, A-F; formula printed in the output). Record it in the report and use it as a trend
(`--min-score 80` as a CI gate), never as proof of security: it only measures what the scanner can see.
Then the external tools when installed (see [references/supply-chain-ci.md](references/supply-chain-ci.md)):
`pip-audit`, `bandit -r`, `semgrep scan --config p/django`, `gitleaks`. Triage every finding: **confirm by reading code**,
mark false positives with `# drf-security: ignore[RULE] reason`, never with silence. `--explain RULE` explains a rule.

### Phase 2 - Configuration hardening
Apply [references/settings-hardened.md](references/settings-hardened.md); drop-in modules live in `assets/`
(`security_settings.py`, `exceptions.py`, `throttles.py`, `permissions.py`, `pagination.py`, `request_id.py`, `logging_config.py`).
Done when `manage.py check --deploy` is clean with production env vars and every remaining warning is justified.

### Phase 3 - Access-control and data-exposure review (the #1 real-world failure)
For every endpoint verify, in code, the answers to: *who may call it? on which objects? with which fields? how often?*
Use [references/checklist.md](references/checklist.md) sections AC (access control), DX (data exposure), AU (authentication).
Fill the role x resource matrix from Phase 0 and turn **each cell** into a test.

### Phase 4 - Red team (invoke the `drf-pentest` skill)
Attack the running local app: anonymous sweep, IDOR with two identities, mass assignment, injection, auth bypass,
rate-limit/brute-force, upload and SSRF abuse, error leakage. In-process tests (`drf-pentest/assets/test_api_security.py`)
are the default; `probe.py` and Schemathesis cover black-box. Every successful attack becomes a failing test first.

### Phase 5 - Fix at the root
Smallest correct change at the right layer (queryset scoping, permission class, serializer field list, validator, setting).
Prefer one central mechanism over scattered `if`s. Follow `drf-clean-architecture` (services/selectors, thin views).
Do not "fix" by hiding the symptom (e.g. filtering the response while the object is still reachable).

### Phase 6 - Prove it
Each fixed finding has a regression test that **failed before** and **passes after** (run both). Add the generic security
test module to the project and to CI. Re-run Phases 1 and 4. Run the project's own test suite.

### Phase 7 - Report
Use [references/report-template.md](references/report-template.md): findings by severity with `file:line`, exploit
scenario, fix, test; what was verified; **residual risk and manual items** (WAF, secrets rotation, infra, pen-test by a
human, dependency updates). Answer the user in the language they use.

## Non-negotiable rules (condensed; full list in the checklist)

**Access control (API1, API5):** `DEFAULT_PERMISSION_CLASSES=[IsAuthenticated]`; `AllowAny` only on reviewed public views;
every authenticated `get_queryset()` scoped to the caller; overriding `get_object()` requires `check_object_permissions`;
create paths check ownership of related objects; custom `@action` declares its own permissions; `DjangoModelPermissions`
does not cover GET (add `view` perms or scope the queryset); 404 rather than 403 for objects the caller must not know.

**Properties (API3):** explicit `fields`, never `"__all__"`/`exclude`; privileged fields read-only; owner/org set in
`perform_create`; separate public/admin serializers; related-field querysets scoped; no `**request.data` into the ORM.

**Authentication (API2):** short access tokens, rotation + blacklist, fixed algorithm, key from env; cookie-JWT needs CSRF
enforcement on unsafe methods; throttle login per IP **and** per account; generic errors; Argon2; revoke on logout/password change.

**Resources (API4, API6):** pagination with `max_page_size`; scoped throttles on every public/expensive endpoint; body, upload
and list-length limits; trusted-proxy aware client IP; anti-automation on sensitive flows; DRF throttling is not a DoS shield.

**Injection / SSRF / consumption (API7, API10):** ORM only, parameterised SQL; no `eval/exec/pickle/yaml.load/shell=True`;
SSRF guard (allowlist, private-IP block, no redirects, timeouts); verify webhook HMAC + timestamp; validate third-party data.

**Config (API8):** `DEBUG` off by default, `SECRET_KEY` from env, explicit `ALLOWED_HOSTS`/CORS/CSRF origins, HTTPS + HSTS +
secure cookies, nosniff/frame/referrer/CSP, JSON-only renderers in prod, schema/docs/admin restricted, generic error handler,
DB TLS and least-privilege role.

**Visibility (API9, API10):** log auth failures, denials, throttles and admin actions with request id (no secrets/PII);
route inventory via OpenAPI diff; pinned and audited dependencies; secrets scanning in CI.

## Vibe-coding guardrails (what the assistant must never do)
Read [references/vibe-coding-pitfalls.md](references/vibe-coding-pitfalls.md) once per session. In short: never add `AllowAny`
/ wildcard CORS / `DEBUG=True` "just to make it work"; never commit `.env` or paste secrets; never install a package you
have not verified exists on PyPI and is the intended one (hallucinated/typosquatted names); never delete or skip a failing
security test; never catch-and-ignore exceptions; never trust a client-supplied id, role, price, status or tenant.

## Companion skills and tools (call them when present; fallbacks are built in)
See [references/companions.md](references/companions.md). Summary: `drf-pentest` and `drf-clean-architecture` (this plugin);
Claude Code built-ins `/security-review`, `/code-review`, `/simplify`; Trail of Bits `static-analysis`, `insecure-defaults`,
`differential-review`, `variant-analysis`, `sharp-edges`, `fp-check`, `supply-chain-risk-auditor`; community
`VibeSec-Skill` and `vibe-security`. Invoke an installed companion through the Skill tool with a narrow scope; if it is
not installed, run the fallback listed beside it and tell the user which companion would deepen the review.

## References (load on demand)
- [references/checklist.md](references/checklist.md) - 14 citable sections (CFG, AC, DX, AU, IN, UP, NET, RS, TR, SE, LG, SC, TS, AR)
- [references/owasp-api-map.md](references/owasp-api-map.md) - each OWASP API 2023 risk -> DRF symptom -> rule -> red-team proof
- [references/patterns.md](references/patterns.md) - bad -> good code for scoping, serializers, cookie-JWT + CSRF, SSRF, uploads, webhooks
- [references/settings-hardened.md](references/settings-hardened.md) - every security setting explained (Django 5.2 / 6.0, DRF, SimpleJWT)
- [references/supply-chain-ci.md](references/supply-chain-ci.md) - pip-audit, bandit, semgrep, gitleaks, CI
- [references/vibe-coding-pitfalls.md](references/vibe-coding-pitfalls.md) - what AI assistants get wrong, and the rule for each
- [references/companions.md](references/companions.md) - companion skills/tools, how to call them, fallbacks
- [references/report-template.md](references/report-template.md) - the final report format

## Definition of done
- [ ] Phase 1 scan: 0 HIGH, MEDIUM triaged; external tools run or their absence stated
- [ ] `manage.py check --deploy` clean on production settings (or each warning justified)
- [ ] Role x resource matrix covered by tests; anonymous sweep, IDOR, mass-assignment tests present and green
- [ ] Each fix has a regression test that failed before the fix
- [ ] CI runs audit + tests + `pip-audit`; secrets scanning enabled
- [ ] Report delivered with residual risks and manual follow-ups
