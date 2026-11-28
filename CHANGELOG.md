# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org/). The plugin version, `plugin.json` and each skill's `metadata.version` move together.

## [1.2.2] - 2026-11-28
### Added
- OpenAPI hygiene: `drf-security/assets/openapi_auth_extension.py` (describe a custom authentication class to drf-spectacular) and `drf-pentest/assets/test_openapi_schema.py` (schema must generate with zero warnings, unique operation ids, declared auth scheme); checklist item SC-03 extended. Validated on a real project: 351 schema warnings and 108 errors reduced to zero.

## [1.2.1] - 2026-11-28
### Added
- `assets/pagination.py`: `BoundedListPagination` - keeps a plain-array response but caps the list, signals truncation (`X-Result-Truncated`) and logs a warning; the recommended replacement for `pagination_class = None` (rule PAG001).
- Scanner: recognises `read_only_fields = fields` as fully read-only (no more SER001 false positives on output serializers); recognises a CSP header set in a middleware module and `LOGGING` imported from another module.
### Fixed
- CI: Ubuntu job pinned to `ubuntu-24.04` (the `ubuntu-latest` image no longer ships Python 3.9).
- Request-id log filter now also tags `django.request` lines (logged after the middleware chain returns).

## [1.2.0] - 2026-11-28
### Added
- `audit.py` health score: 0-100 overall plus four category scores (access control and data exposure, configuration and transport, injection and unsafe code, secrets and supply chain) with A-F grades. Formula: 100 minus severity points (HIGH 10, MEDIUM 4, LOW 1), at most 3 findings counted per rule so one noisy rule cannot zero the score. Shown in text, JSON (`score`) and SARIF (`properties.healthScore`); `--min-score N` turns it into a CI gate. Suppressed and baselined findings cost nothing.

## [1.1.0] - 2026-11-28
### Added
- `drf-build`: multi-agent conductor that turns an idea or a specification (cahier des charges) into a traceable plan (REQ/NFR/SEC ids, permission matrix, threat model, slices) and builds it through platform and parallel build waves, a verification swarm and a fix loop that runs until every quality gate is green; asks for the idea/spec when invoked without a target; resumes from `.drf-build/` state.
- `gates.py`: executable definition of "done" (tests, audit, migrations, traceability, optional deploy/pip-audit/bandit) with JSON reports and stall detection (exit code 3 after N identical failing runs).
- `trace.py`: requirement-to-test traceability checker (REQ/NFR/SEC ids found in tests; deferred items supported).
- Eight plugin subagents in `agents/` (architect, implementer, test engineer, security reviewer, red team, code reviewer, QA verifier, performance reviewer) with a shared report contract; portable role prompts for clients without named agents.
- Plan and ledger templates; orchestration protocol (waves, file ownership, worktrees, stall escalation); verification swarm and end-to-end method; senior engineering standards.

## [1.0.0] - 2026-11-28
### Added
- `drf-security`: 8-phase security loop (recon, static scan, hardening, access-control review, red team, fix, prove, report) mapped to the OWASP API Security Top 10 2023; 14-section citable checklist; hardened-settings guide; vibe-coding pitfall catalogue; companion-skill orchestration.
- `audit.py`: dependency-free static scanner, 72 rules with CWE/OWASP mapping, text/JSON/SARIF output, baselines, inline suppressions, `--deploy` integration.
- `drf-pentest`: rules of engagement, attack playbook, in-process security test template (anonymous sweep, isolation, mass assignment, error leakage, headers) and `probe.py` black-box prober with local-only safety rails.
- `drf-clean-architecture`: services/selectors/thin-API layering, debuggability guide (request ids, logging, health, Sentry), testing strategy, refactoring procedure.
- Drop-in assets: hardened settings, safe exception handler, permissions, trusted-proxy throttles, bounded pagination, request-id middleware, logging config, CI workflow, pre-commit config, `.env.example`.
- Claude Code plugin + marketplace manifests; installers for Windows/macOS/Linux; unit tests and CI.
