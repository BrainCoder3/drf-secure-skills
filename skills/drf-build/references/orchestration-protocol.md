# Orchestration protocol

## State on disk (`<root>/.drf-build/`)
| File | Purpose |
|------|---------|
| `BUILD_PLAN.md` | requirements, model, matrix, API, flows, threat model, slices, ownership (source of truth) |
| `LEDGER.md` | findings (status machine), decisions, ownership map, iteration log |
| `gates.json` | executable definition of done (`scripts/gates.py init`) |
| `gates-report.json` / `gates-history.jsonl` | last gate run / failing sets per run (stall detection) |
| `reports/<agent>-<n>.md` | raw agent reports (evidence) |
Re-read these after any interruption or context compaction. Update the ledger **before** dispatching work and **after** every verification.

## Wave planning
1. Build the slice graph from plan section 9. Wave 0 = platform. A slice enters the earliest wave where all its dependencies are `verified`.
2. Within a wave, check pairwise that owned paths are disjoint; shared edits (root `urls.py`, settings, `INSTALLED_APPS`, `core/`) are done by **you at integration time** or by the platform owner.
3. Wave size: up to ~5 parallel implementers (more adds merge risk without speed). Verifiers: all of them in one batch.

## Running a wave
1. For each slice write the brief (agent-roles.md skeleton) with its REQ/SEC ids, acceptance criteria excerpt, owned paths, commands.
2. Launch implementers in **one message**, background + worktree isolation when available. Collect reports.
3. **Integrate:** merge worktree branches one by one (smallest first), resolve conflicts yourself, add urls/INSTALLED_APPS wiring, run `gates.py run`. If a merge breaks another slice, fix at integration or send back with the failing test.
4. **Test engineer** pass (independent): strengthen tests per slice; failures are findings, not silent fixes.
5. Launch the **verification swarm** (verification-swarm.md). Merge findings into the ledger.

## Fix loop mechanics
- Confirm each finding by reproduction (a failing test) before spending effort; mark false positives `rejected` with evidence.
- Group by owner slice and root cause (one root cause often explains five findings). Fix the cause, not each symptom.
- After fixes: `gates.py run`, then re-launch **only the verifiers that raised findings**, as fresh agents, plus a full swarm before final acceptance.
- Log every iteration: action, gate result, failing set, next hypothesis.

## Stall handling
`gates.py run` exits **3** when the same required gates failed N runs in a row (default 3). Also treat a finding reopened twice as stalled. Then:
1. **Stop retrying.** Read the failing output yourself; write the root-cause hypothesis in the ledger.
2. **Change strategy:** smaller step, different approach, ask `architect` for an alternative design, isolate with a minimal reproduction, bisect recent changes.
3. After **two** strategy changes without progress: **escalate to the user** with evidence (what fails, what was tried, hypotheses, options with trade-offs). Do not lower a gate, skip a test, or mark accepted to escape.

## Verifying agent claims (never skip)
- Re-run the tests/gates the agent reported; compare to its claim.
- `git diff --stat` per worktree/branch: edits outside owned paths = reject and redo.
- Open the 3 riskiest files (auth, permissions, money/state transitions) and read them.
- Grep for forbidden leftovers: `AllowAny` without comment, `fields = "__all__"`, `print(`, `TODO`, `# type: ignore` abuse, skipped tests (`skip`, `xfail`), `except Exception: pass`.

## Gates (objective done)
Default gates from `gates.py init`: `django-check`, `migrations`, `tests`, `audit` (no MEDIUM+), `trace` (every REQ/NFR/SEC tested) - required; `deploy-check`, `pip-audit`, `bandit` - optional unless the environment supports them.
Add project gates: end-to-end script, `probe.py` run, load smoke test, schema diff. A gate may be made optional only with a written reason in the ledger.

## Context and time management
- Keep your own context lean: read agent **summaries**, store raw reports under `reports/`, and quote evidence into the ledger.
- Long runs: use background agents and wait for notifications instead of polling.
- You may take as many cycles as needed while progress continues; report progress to the user at wave boundaries (what is done, what is next, what changed in the plan).

## Failure modes to expect
| Symptom | Likely cause | Response |
|---------|--------------|----------|
| Agent claims green, you see red | stale env, wrong settings, skipped tests | re-run yourself; check `--settings`, test discovery path |
| Parallel merge conflicts everywhere | overlapping ownership | tighten ownership map; sequence the conflicting slices |
| Flaky test | time, ordering, shared state, randomness | fix determinism (freeze time, factories, seeds); never retry-until-green |
| Gate cannot run (no DB/secret) | environment | use sqlite test settings; document limitation; manual follow-up |
| Scope creep from agents | vague brief | re-brief with exact REQ ids and owned paths; revert extras |
| Findings explode after a wave | systemic flaw (e.g. base class) | fix at the shared layer once, re-run everything |

## Commit policy
Do not commit or push unless the user asks. If asked, commit per slice/wave with clear messages; never include `.env`, secrets or the `.drf-build/reports` raw logs if they contain sensitive output.
