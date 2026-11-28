# Supply chain, secrets and CI

## Dependencies
```powershell
python -m pip install pip-audit
pip-audit -r requirements.txt               # exit 1 when a known vulnerability exists
pip-audit -r requirements.txt -f json -o pip-audit.json
pip-audit --ignore-vuln <ID>                # only with a written justification and an expiry date
```
Do not use `--fix` in CI (it upgrades packages). Run inside the project's virtualenv. Pin versions (`==`) or use a lock file
(`uv.lock`, `poetry.lock`, hashes with `pip-compile --generate-hashes`) so an audit result is reproducible.
Enable Dependabot or Renovate for security updates. Update Django/DRF on security releases (DRF 3.18.2 shipped fixes for
Accept-header handling, charset handling and `TokenProxy` deletion; verify the current advisories with `pip-audit`).

**Hallucinated packages:** before adding any dependency suggested by an AI, verify the exact name on pypi.org (maintainer,
release history, project links) - attackers register plausible names. Prefer well-known maintained libraries; fewer dependencies = smaller attack surface.

## Static analysis
```powershell
python -m pip install bandit semgrep
bandit -r apps config -x tests -f json -o bandit.json
semgrep scan --config p/django --config p/python --config p/owasp-top-ten --error --sarif --sarif-output semgrep.sarif
```
`semgrep scan` runs locally without an account; `semgrep ci` requires login. Set `SEMGREP_SEND_METRICS=off` if you want no telemetry.
SARIF files from `audit.py --format sarif`, `semgrep` and others can be uploaded to GitHub code scanning.

## Secrets
```powershell
gitleaks dir -v .                              # working tree
gitleaks git -v . --redact                     # full git history, redacted output
```
Add a pre-commit hook (`assets/pre-commit-config.yaml`). If a secret ever reached git history or a chat: **rotate it first**,
then clean history. The gitleaks project is feature-complete and receives security patches only; alternatives exist (detect-secrets, trufflehog).

## GitHub Actions
Ready-to-copy workflow: `assets/github-security.yml` (tests, `check --deploy`, `pip-audit`, `bandit`, `audit.py` SARIF upload).
Rules: pin third-party actions by commit SHA, least-privilege `permissions:` block, no secrets in logs, use OIDC for cloud credentials,
never run untrusted PR code with secrets (`pull_request_target` is dangerous).

## Release hygiene
- Tag releases; keep a CHANGELOG; sign tags if possible.
- Build from a clean checkout; production image without dev dependencies.
- Rotate keys on staff changes; remove access when people leave.
