# Contributing

Thanks for helping make DRF backends safer.

## Ground rules
- Facts need a source: link the OWASP/Django/DRF page for any new rule or setting; mark anything unverified as "(verify)".
- Do not copy text or code from other skills or articles (licences differ). Summarise and link.
- Keep `SKILL.md` files under 500 lines and portable (only `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools` at top level). Put detail in `references/`.
- Scripts are stdlib-only, Python 3.9+, and must stay read-only / local-safe (see SECURITY.md).

## Add a scanner rule
1. Add it to `RULES` in `skills/drf-security/scripts/audit.py` (id, severity, title, CWE, OWASP API 2023 id, fix).
2. Implement it (line regex in `LINE_RULES`, AST in `audit_view/audit_serializer`, or settings checks).
3. Plant the flaw in `tests/fixtures/vulnerable_app` and add the rule to `EXPECTED` in `tests/test_audit.py`; make sure `secure_app` stays clean (no false positive).
4. Reference the rule id in `references/checklist.md` and `references/owasp-api-map.md`.

## Run the checks
```powershell
python -W error::ResourceWarning -m unittest discover -s tests -v
claude plugin validate . --strict      # if the Claude Code CLI is installed
```

## Release
Bump the version in `.claude-plugin/plugin.json` and every `metadata.version`, add a CHANGELOG entry, tag `vX.Y.Z`. `tests/test_repository.py` fails if they disagree.
