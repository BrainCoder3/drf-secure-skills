# Security report template

Write in the user's language. Be precise and short; evidence over adjectives. Never write "secure" or "no vulnerabilities".

```markdown
# Security review - <project> - <date>

## Scope and method
- Code reviewed: <apps/paths>, commit <sha>. Environment: local dev, disposable DB.
- Ran: audit.py (<n> files), check --deploy (<settings module>), pip-audit, bandit, semgrep, gitleaks, drf-pentest (probe / in-process tests / Schemathesis).
- Not run (and why): <tool> - <reason>.

## Summary
<2-3 sentences: risk posture, how many findings by severity, what was fixed.>

| Severity | Found | Fixed | Open |
|----------|-------|-------|------|
| HIGH | | | |
| MEDIUM | | | |
| LOW | | | |

## Findings
### [HIGH] <ID> <title> (CWE-xxx, OWASP API<n>)
- **Where:** `path/to/file.py:42`
- **Impact / exploit:** <who can do what to which data, with a concrete request>
- **Fix:** <what changed and at which layer>
- **Proof:** test `tests/security/test_x.py::test_name` failed before (<output>) and passes after.
- **Status:** fixed | open (reason) | accepted (owner, expiry)

## Verified controls (positive evidence)
- <e.g. anonymous sweep: 120 operations, 0 unexpected 2xx>

## Residual risk and manual follow-ups
- Infra: TLS termination, WAF/rate limit at the proxy, backups, secret rotation, monitoring/alerts.
- Process: human penetration test before launch, dependency update cadence, incident contact.
- Unverified: <anything not testable locally: production config, third-party services>.
```
