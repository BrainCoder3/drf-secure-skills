# drf-secure-skills

**Security, red-team and clean-architecture skills for Django REST Framework backends.**
Built for AI-assisted ("vibe") coding: the assistant audits the code, attacks it, fixes it at the root, writes the regression
tests, and reports what is proven and what is not.

[Francais](README.fr.md) · [Changelog](CHANGELOG.md) · [Security policy](SECURITY.md) · [Publishing guide](docs/PUBLISHING.md)

> **Honest promise:** no skill or tool can guarantee "zero vulnerabilities". This kit gives you defense in depth, evidence
> (tests, scans, attack results) and a clear list of residual risks - which is what a senior security engineer would hand you.

## What is inside

| Skill | Role |
|-------|------|
| **`drf-build`** (conductor, **start here to build**) | Give it an idea or a specification (it asks for one if you did not). It decomposes it into traceable requirements (`REQ/NFR/SEC`), a permission matrix and a threat model, then launches **multiple agents**: architect, parallel implementers per slice, test engineer, security reviewer, red team, code reviewer, QA verifier, performance reviewer. A **fix loop** runs until every quality gate is green (tests, audit, migrations, requirement-to-test traceability), with stall detection and escalation - never "done" because an agent said so. |
| **`drf-security`** (orchestrator) | 8-phase loop: recon -> static scan -> hardening -> access-control review -> red team -> fix -> prove -> report. Checklist of 100+ citable items mapped to the **OWASP API Security Top 10 (2023)**, the Django deployment checklist and CWE. Vibe-coding pitfall catalogue. Calls companion skills/tools when present. |
| **`drf-pentest`** | Attacks your API like an adversary: anonymous sweep, IDOR with two users, mass assignment, JWT/CSRF/CORS abuse, injection, SSRF, uploads, brute force, error leakage. In-process test templates + a black-box prober + Schemathesis/ZAP recipes. Local/test targets only. |
| **`drf-clean-architecture`** | Makes fixes modular and debuggable: services/selectors, thin APIs, explicit serializers, central permissions/exception handler, request ids, structured logs, health endpoints, test strategy, safe refactoring procedure. |

Bundled, dependency-free tooling (Python 3.9+):

- `gates.py` / `trace.py` (drf-build) - the executable definition of "done": `gates.py init|run` (tests, audit, migrations, traceability, optional deploy/pip-audit/bandit; stall detection) and `trace.py` (every requirement must be proven by a tagged test).
- `audit.py` - static scanner with a **0-100 health score** (per category, A-F, `--min-score` CI gate), **72 rules** (settings, access control, serializers, injection, SSRF, secrets, hygiene) with CWE/OWASP mapping; text, JSON and **SARIF** output; baselines; inline suppressions; `--deploy` runs `manage.py check --deploy`.
- `probe.py` - black-box prober for a **running local** API (anonymous access, sensitive keys, headers, CORS, host header, error leakage, pagination caps, IDOR, cookie flags, anonymous writes, brute force). Refuses non-local targets by default.
- Drop-in templates (`skills/drf-security/assets/`): hardened settings, safe exception handler, permissions, trusted-proxy throttles, bounded pagination, request-id middleware, logging config, GitHub Actions workflow, pre-commit config, `.env.example`; and a security **test suite template** (`skills/drf-pentest/assets/test_api_security.py`).

## Install

**Claude Code (recommended - plugin marketplace)**
```text
/plugin marketplace add BrainCoder3/drf-secure-skills
/plugin install drf-secure@drf-secure-skills
```
Shell equivalent: `claude plugin marketplace add BrainCoder3/drf-secure-skills` then `claude plugin install drf-secure@drf-secure-skills`.
Skills are namespaced: `/drf-secure:drf-security`, `/drf-secure:drf-pentest`, `/drf-secure:drf-clean-architecture`.

**Any Agent Skills client (Claude Code, Codex, Cursor, Copilot, ...) via the `skills` CLI**
```text
npx skills add BrainCoder3/drf-secure-skills            # add -g for a global install, --skill drf-security for one skill
```

**Manual**
```powershell
git clone https://github.com/BrainCoder3/drf-secure-skills
.\drf-secure-skills\scripts\install.ps1                  # user scope (~\.claude\skills); -Scope project for one repo
```
```sh
./drf-secure-skills/scripts/install.sh                   # --project, --target DIR, --force, --uninstall
```
or copy the three folders in `skills/` into `~/.claude/skills/` (all projects) or `<repo>/.claude/skills/` (one project).

## Use it

**Build a backend from an idea** (multi-agent, runs until the gates are green):
```text
/drf-secure:drf-build                         # no input -> it asks for your idea or your cahier des charges
/drf-secure:drf-build  A booking API for yoga studios: studios, classes, bookings, payments, staff roles
```
You get `.drf-build/BUILD_PLAN.md` (requirements, permission matrix, threat model, slices), a ledger of findings, tested code, docs and a report with residual risks.

Or talk to your assistant:

- "Run a drf-security audit on `backend/` and fix what you find."
- "Pentest my API: try to read another user's data and escalate privileges, then write regression tests."
- "Harden the settings for production and make `check --deploy` clean."
- "Refactor this view into a service + selector without changing behaviour."

Or run the tools directly (replace `<skill_dir>` with the installed folder):
```powershell
python <skill_dir>/drf-security/scripts/audit.py backend                           # static scan
python <skill_dir>/drf-security/scripts/audit.py backend --format sarif --output audit.sarif --fail-on MEDIUM   # CI
python <skill_dir>/drf-security/scripts/audit.py backend --deploy --settings config.settings
python manage.py spectacular --format openapi-json --file schema.json
python <skill_dir>/drf-pentest/scripts/probe.py --base-url http://127.0.0.1:8000 --schema schema.json
```

## How the loop works

```text
Recon -> Static scan -> Hardening -> Access-control review -> RED TEAM -> Fix at the root -> Prove (tests) -> Report
  asset map    audit.py       settings/templates   role x resource matrix   drf-pentest     drf-clean-architecture   residual risk
```
Every successful attack becomes a **failing test first**, then a fix, then green. The report lists findings with `file:line`,
exploit scenario, fix and test - plus what could not be verified.

## Companion skills it can call

Skills cannot import each other, so the orchestrator *invokes installed companions* through the Skill tool and falls back to
built-in steps when they are missing: Claude Code `/security-review`, `/code-review`, `/simplify`; Trail of Bits `static-analysis`,
`insecure-defaults`, `differential-review`, `variant-analysis`, `sharp-edges`, `fp-check`, `supply-chain-risk-auditor`;
community `VibeSec-Skill` and `vibe-security`. Details, licences and install commands: [companions.md](skills/drf-security/references/companions.md).

## Standards covered
OWASP API Security Top 10 2023 (API1-API10) · OWASP Cheat Sheets (REST, Django, Authorization, Mass Assignment, File Upload, SSRF, CSRF,
Password Storage, Logging, Error Handling, Secrets) · Django deployment checklist and system checks (security.W001-W025) · DRF permission,
throttling and authentication caveats · CWE · HackSoft Django Styleguide · Twelve-Factor App. Mapping: [owasp-api-map.md](skills/drf-security/references/owasp-api-map.md).

## Safety
The red-team tooling is for **your own** applications. `probe.py` refuses non-local targets unless `--i-own-this-target`; mutating requests
(`--unsafe`) are local-only; use a disposable database. See [SECURITY.md](SECURITY.md).

## Limitations
- The scanner is heuristic (regex + AST): expect false positives (suppress with a reason) and false negatives (business-logic flaws, cross-file data flow).
- Black-box probes cover generic classes of flaws; they cannot know your business rules. Write the isolation tests for your own resources.
- Infrastructure (TLS termination, WAF, secrets rotation, backups, monitoring) must be verified outside the code.
- Not a substitute for a human penetration test before a high-risk launch.

## Develop
```powershell
python -W error::ResourceWarning -m unittest discover -s tests -v     # 30+ tests: scanner, prober, skill format, manifests
claude plugin validate . --strict                                      # plugin + marketplace validation (Claude Code CLI)
```
See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits and licence
MIT licensed. Built on public guidance from OWASP, the Django and DRF documentation, HackSoft's Django Styleguide, the Twelve-Factor App and the
Agent Skills specification. Third-party skills are referenced, never copied.
