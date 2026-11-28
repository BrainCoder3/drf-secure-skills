# Companion skills and tools

Skills cannot import each other. "Calling" a companion means: if it is installed in the current session, invoke it with the
Skill tool (narrow scope, one purpose) and merge its findings into your report; if not, run the **fallback** and tell the user
which companion would deepen the review. Never copy a third-party skill's text into the project (licences differ).
Install commands were verified against each project's README at writing time; check the README if one fails.

## In this plugin
| Skill | Use it for |
|-------|-----------|
| `drf-build` | The conductor above this skill: builds a whole backend from an idea/spec with multiple agents and calls this skill's loop as part of its verification swarm and fix loop |
| `drf-pentest` | Phase 4: attack the running local app (probe.py, in-process security tests, Schemathesis, ZAP baseline) |
| `drf-clean-architecture` | Phase 5: fix in a modular, debuggable way (services/selectors, thin views, logging, request ids) |

## Claude Code built-ins
| Skill | When | Fallback |
|-------|------|----------|
| `/security-review` | After Phase 5, on the pending diff | `audit.py` + manual diff review with the checklist |
| `/code-review` | Before merging | Self-review against the checklist sections AC/DX/AU |
| `/simplify` | After fixes, to keep the code small and clear | Manual cleanup |

## Trail of Bits skills (CC BY-SA 4.0; install: `/plugin marketplace add trailofbits/skills`, then pick plugins with `/plugin`)
| Plugin | When | Fallback |
|--------|------|----------|
| `audit-context-building` | Phase 0 on an unfamiliar or large codebase | Recon steps in SKILL.md |
| `insecure-defaults` | Phase 2: fail-open settings, hardcoded secrets, permissive defaults | `audit.py` settings rules + `references/settings-hardened.md` |
| `static-analysis` (CodeQL, Semgrep, SARIF) | Phase 1 deep scan; consume `audit.py --format sarif` output | `semgrep scan --config p/django`, `bandit -r` |
| `differential-review` | Reviewing a PR/diff with git history | `/security-review` |
| `variant-analysis` | After finding one bug, hunt the same pattern elsewhere | `grep`/`audit.py` rule sweep |
| `sharp-edges` | Error-prone APIs and dangerous configuration | `references/vibe-coding-pitfalls.md` |
| `fp-check` | Verify a suspected finding is real before reporting | Reproduce with a failing test |
| `supply-chain-risk-auditor` | Dependency risk beyond CVEs (abandoned upstreams) | `pip-audit` + manual PyPI review |
| `semgrep-rule-creator` | Encode a project-specific rule (e.g. "every ViewSet scopes get_queryset") | Add a rule to `audit.py` |
| `property-based-testing` | Hypothesis tests for validators and parsers | Hand-written edge-case tests |

## Community security skills (read their README/licence first)
| Skill | Licence | Notes |
|-------|---------|-------|
| `BehiSecc/VibeSec-Skill` | Apache-2.0 | Router + references: IDOR, JWT, CSRF/CORS, SSRF, uploads, mass assignment. JS/Next.js-leaning; the server-side topics apply. Install: clone into `~/.claude/skills/vibesec` |
| `raroque/vibe-security-skill` | MIT | Vibe-coded app audit (secrets, auth, rate limiting, deployment). Mostly BaaS/JS; useful checklists. `npx skills add https://github.com/raroque/vibe-security-skill --skill vibe-security` |

## Tools (non-LLM, run in CI)
| Tool | Purpose | Command |
|------|---------|---------|
| `pip-audit` | Known CVEs in dependencies | `pip-audit -r requirements.txt` |
| `bandit` | Python static analysis | `bandit -r apps config -x tests` |
| `semgrep` | Rule-based SAST | `semgrep scan --config p/django --config p/python --error` |
| `gitleaks` | Secrets in files/history | `gitleaks dir -v .` and `gitleaks git -v .` (project is in maintenance mode: patches only) |
| `schemathesis` | Property-based API fuzzing from OpenAPI (BOLA, auth, 5xx) | see `drf-pentest/references/tools.md` |
| OWASP ZAP | DAST (baseline = passive; active = attacks) | see `drf-pentest/references/tools.md` |
| `check --deploy` | Django's own deployment checks | `python manage.py check --deploy --fail-level WARNING` |

## Architecture references
HackSoft Django Styleguide (services/selectors/APIs) and the Twelve-Factor App (config, logs, admin processes) underpin
`drf-clean-architecture`; link, do not copy.
