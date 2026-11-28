# Verification swarm

Launched **in one batch** after each wave and for final acceptance. Verifiers are independent, read-only (except running commands against
throwaway data) and report findings in the contract from agent-roles.md. Fresh agents each time: they must not inherit the implementer's bias.

| Verifier | Checks | Typical commands |
|----------|--------|------------------|
| **qa-verifier** | full suite; every acceptance criterion and flow through the real HTTP API on a fresh DB; migrations forward/backward; OpenAPI generation; `check`, `check --deploy` | `gates.py run`; `manage.py migrate`; scripted flows; `manage.py spectacular --validate` |
| **security-reviewer** | checklist AC/DX/AU/IN/UP/NET/RS/TR/SE/LG on the code; static audit; secrets; dependency CVEs | `audit.py`, `pip-audit`, `bandit`, `gitleaks` |
| **red-team** | live attacks: anonymous sweep, cross-user access, privilege escalation, mass assignment, JWT/CSRF/CORS, injection, SSRF/upload, brute force, races | `probe.py` (+ `--unsafe` on throwaway DB), Schemathesis, manual playbook |
| **code-reviewer** | layering, naming, duplication, error handling, typing, dead code, readability, debuggability | read + `ruff`/`mypy` if configured |
| **perf-reviewer** | N+1, indexes, pagination caps, expensive serializers, unbounded queries, transactions/locks | `assertNumQueries`, `EXPLAIN`, query counts on seeded data |
| **trace gate** (you) | every REQ/NFR/SEC has a tagged test | `trace.py --fail-uncovered` |

## "Does the whole platform work?" - the end-to-end method
1. **Fresh environment:** new throwaway database (sqlite or disposable Postgres), `migrate`, seed fake users: anonymous, user A, user B (different tenant), staff, admin.
2. **Start the app** locally (`runserver`, DEBUG off, production-like settings except TLS redirect), wait for readiness (`/ready`).
3. **Script each flow** from BUILD_PLAN section 6 with real HTTP calls (cookies/tokens like a real client, CSRF included): happy path -> assert status, body shape, DB side effects (queries through `manage.py shell` or the test client), emails/events queued.
4. **Failure branches:** invalid input, missing fields, wrong state, expired/forged token, other user's ids, duplicates, over-limit.
5. **Idempotency and races:** repeat the same POST, run N parallel requests on a contended resource, interrupt and retry a multi-step flow.
6. **Operational checks:** `/health`, `/ready`, request-id header on every response, logs contain ids and no secrets, graceful 4xx/5xx bodies, pagination caps, schema endpoints restricted.
7. **Teardown:** stop the server, delete the throwaway DB, confirm nothing touched real data.
Record each criterion as pass/fail with the command and output in `reports/`.

## Final acceptance swarm (Step 6)
Same verifiers, **all fresh**, on the final code, plus: dependency audit, secrets scan over the whole tree and git history, README/runbook rehearsal
(follow the README from a clean checkout to a running, tested app), and a last review of the ledger: every finding `verified`, `accepted` (with reason) or `rejected` (with evidence).

## Reading results
- A single HIGH from any verifier blocks acceptance.
- Disagreement between verifiers (e.g. red-team succeeds where the reviewer saw no issue) = trust the exploit; write the failing test.
- "Not verified" lists are part of the result: carry them to the final report as residual risks.
