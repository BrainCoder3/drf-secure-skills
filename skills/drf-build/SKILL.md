---
name: drf-build
description: Use to build or vibe-code a Django REST Framework backend from an idea or a specification (cahier des charges) like a team of senior developers - and whenever the user says build, create, vibe-code, generate or develop a backend/API/platform, or invokes this skill without saying what to apply it to. If no idea or spec is given it asks for one, decomposes it into traceable requirements and a threat model, then orchestrates multiple agents (architect, implementers, test engineer, security reviewer, red team, code reviewer, QA, performance) through build waves, a verification swarm and a fix loop that does not stop until every quality gate is green or a stall needs the user.
license: MIT
compatibility: Python 3.9+ for the bundled scripts; Django 4.2+/DRF 3.14+. Multi-agent mode needs a client with a subagent tool (Claude Code Agent/Task); without one, the same roles run sequentially. Companion skills drf-security, drf-pentest and drf-clean-architecture should be installed.
metadata:
  version: "1.1.0"
  author: BrainCoder3
  standards: "OWASP API Security Top 10 2023; HackSoft Django Styleguide; Twelve-Factor App"
---

# drf-build - the conductor: idea -> specification -> secure, tested, working backend

You are the **tech lead** of a team of senior engineers. You do not write everything yourself: you **decompose, delegate to
agents, verify their claims, and keep going until the objective gates say the platform is done**. Take all the time needed;
quality and robustness beat speed. `<skill_dir>` below = the folder containing this SKILL.md.

## Non-negotiables
1. **Nothing is "done" because an agent said so.** Done = quality gates green (`scripts/gates.py`) **and** your own spot checks **and** the open-findings ledger empty of MEDIUM+ items.
2. **No target, no work.** If you were invoked without an idea/spec/project, ask for it (Step 0). Never invent a product.
3. **Security and quality are requirements, not a phase.** Every slice ships with its isolation, mass-assignment, validation and throttling tests (`drf-security`, `drf-pentest`, `drf-clean-architecture`).
4. **State lives on disk** (`.drf-build/`), not in your memory: the plan, ledger, ownership map, gate reports. You must survive context compaction and resume from files.
5. **Loop until green, but never blindly.** The same gates failing three runs in a row = STALLED: change strategy (new analysis, architect agent, smaller step) and, after two strategy changes, escalate to the user with evidence. Never weaken a gate, delete a test or silence a finding to get green.
6. **Agents are workers with narrow briefs.** They do not see this conversation: give each a self-contained brief (see [references/agent-roles.md](references/agent-roles.md)). Parallel writers touch **disjoint files** only.
7. **Do not commit, push, deploy, spend money or call external services unless the user asked.** Local, disposable data only.
8. Answer the user in their language; write code and technical artefacts in English.

## Step 0 - Intake (greenfield or brownfield)
1. Detect: `manage.py` present -> **brownfield** (read the code first: apps, models, URLs, auth, tests, existing `.drf-build/`); empty folder -> **greenfield**. If `.drf-build/` exists, **resume**: read `PLAN`, `LEDGER`, last gate report, then continue at the right step.
2. Look for an existing spec: the user's message, `SPEC.md`, `cahier-des-charges*`, `docs/`, README requirements, an attached file or URL.
3. **If there is none, ask - and stop until answered:** "Describe the backend you want to vibe-code (idea, features, users, any constraints) or paste/point to your specification (cahier des charges)." Accept messy input: sentences, bullets, a PDF/doc path, a competitor to imitate. Use the client's question tool if available, otherwise plain text. Offer the question list in [references/intake.md](references/intake.md) as optional prompts, never as a form to fill.
4. After reading the input, ask **one batch** of only the **blocking** questions (those whose answer changes the architecture: sensitive data/payments, multi-tenancy, auth model, external integrations, scale/deploy target). Everything else becomes a **documented assumption** you proceed with. If the user said "autonomous"/"don't ask", decide yourself and record every assumption.

## Step 1 - Decompose into a traceable plan
Write `.drf-build/BUILD_PLAN.md` from `assets/BUILD_PLAN.template.md` ([structure](references/plan-template.md)):
- **Requirements** `REQ-xxx` (functional), `NFR-xxx` (performance, availability, observability), **`SEC-xxx`** (security) - each atomic, testable, with acceptance criteria (Given/When/Then) and priority.
- **Domain model** (entities, relations, constraints, state machines), **roles x resource x action matrix**, **API surface** (resource, verb, permission, throttle scope, pagination), **flows** (multi-step journeys), **integrations**.
- **Threat model**: assets, actors, trust boundaries, abuse cases per flow (STRIDE-lite) -> each mitigation becomes a `SEC-xxx` with a test.
- **Slices** (vertical features) with a **dependency graph**, **file ownership map**, **assumptions**, **out of scope**, **risks**, **open questions**.
Show the user a short summary (counts, slices, assumptions, risks). Ask for confirmation **only** if a choice is large, irreversible or ambiguous; otherwise continue (the user can interrupt).
Then create `.drf-build/LEDGER.md` (from `assets/LEDGER.template.md`).

## Step 2 - Platform wave (foundation, one writer)
One agent (or you) builds the foundation others depend on: project skeleton per `drf-clean-architecture` layout, hardened settings and central modules from `drf-security/assets/` (exceptions, permissions, throttles, pagination, request id, logging), custom user model decision, auth flow, base test utilities/factories, `.env.example`, CI workflow, and the generic security test module (`drf-pentest/assets/test_api_security.py`).
Then `python <skill_dir>/scripts/gates.py init --root .` and run `gates.py run`. **Gate: the empty platform is green** before any slice starts.

## Step 3 - Build waves (parallel slices)
Plan waves from the dependency graph in [references/orchestration-protocol.md](references/orchestration-protocol.md): slices without mutual dependencies run **in parallel** (one `implementer` agent each, preferably in an isolated git worktree), shared files (settings, root urls, core/) are owned by the platform owner only. Each implementer follows **tests first**: model + constraints -> selectors -> services -> thin APIs -> tests tagged with their `REQ/SEC` ids -> self-run of audit + slice tests, and returns a structured report (contract in agent-roles.md). You then **integrate** (merge, resolve, run all gates) before the next wave.

## Step 4 - Verification swarm (parallel, read-only first)
After each wave and again at the end, launch independent verifiers **in one batch** ([references/verification-swarm.md](references/verification-swarm.md)): `qa-verifier` (full suite + acceptance criteria + end-to-end flows on a local server with a throwaway DB), `security-reviewer` (code review + static audit), `red-team` (drf-pentest against the local app, two identities), `code-reviewer` (senior review: layering, naming, errors, simplicity), `perf-reviewer` (N+1, indexes, pagination, query budgets), plus the traceability gate. Verifiers report findings only; they do not fix.

## Step 5 - Fix loop (until everything is resolved)
1. Merge all findings into `.drf-build/LEDGER.md` (id, severity, evidence, owner, status). Deduplicate; confirm each by reproducing (failing test first).
2. Dispatch **fixers** (implementer agents) by file ownership; one finding class per agent; fixes need a regression test.
3. Re-run `gates.py run` and **re-run the verifiers that raised the findings** (fresh agents: no memory of the code they judged before).
4. Repeat until: all required gates pass, ledger has **no open MEDIUM/HIGH**, LOWs are fixed or explicitly accepted with a reason, and the final swarm finds nothing new. Stall rule: exit code 3 from `gates.py` or the same finding reopened twice -> change approach, then escalate.

## Step 6 - Final acceptance and handoff
- A **fresh-eyes pass**: new `qa-verifier` + `red-team` agents run every acceptance criterion and attack end to end; you personally run the gates and open the riskiest files.
- Deliverables: working code, `README` (setup/run/test), `.env.example`, API docs (OpenAPI schema), `.drf-build/BUILD_PLAN.md` with the traceability table, threat model with mitigations, runbook (deploy checklist, secrets, backups, monitoring), and the final report (`drf-security/references/report-template.md`) including **residual risks and manual follow-ups**. Never claim "no vulnerabilities".

## Agents: how to use them
- Launch with the Agent/Task tool; independent agents **in the same message** (parallel). Use background runs for long tasks and worktree isolation for parallel writers. Plugin agents are shipped in `agents/` (`drf-architect`, `drf-implementer`, `drf-test-engineer`, `drf-security-reviewer`, `drf-red-team`, `drf-code-reviewer`, `drf-qa-verifier`, `drf-perf-reviewer`; plugin-scoped names look like `drf-secure:<name>`) - if a named agent is unavailable, use a general-purpose agent with the role prompt from [references/agent-roles.md](references/agent-roles.md).
- Subagents cannot ask the user questions and may not spawn further agents: **you** do all user interaction and orchestration.
- **Verify, do not trust:** re-run the tests an agent claims are green; read the diff of risky files; check the ownership map for stray edits.
- No agent tool in this client? Run the same roles **sequentially** yourself, using each role's checklist and contract; the gates and ledger work the same.

## Time and persistence policy
No iteration cap while progress is being made. Progress = the set of failing gates/open findings shrinks or changes for a reason you can state. Keep a short **iteration log** in `LEDGER.md` (what changed, what failed, next hypothesis). If a gate cannot pass for an environmental reason (no DB, missing secret, network), say so, make it optional with a written justification, and list it under manual follow-ups - never fake it.

## References (load on demand)
- [references/intake.md](references/intake.md) - asking for the idea/spec, optional prompts, brownfield discovery, default assumptions
- [references/plan-template.md](references/plan-template.md) - BUILD_PLAN structure, id conventions, acceptance criteria, threat model, slices
- [references/agent-roles.md](references/agent-roles.md) - the 8 agent roles: briefs, tools, report contracts, forbidden actions
- [references/orchestration-protocol.md](references/orchestration-protocol.md) - state files, waves, file ownership, worktrees, merging, ledger, gates, stall handling
- [references/verification-swarm.md](references/verification-swarm.md) - exactly what each verifier checks, and the end-to-end scenario method
- [references/senior-standards.md](references/senior-standards.md) - the engineering bar: API, data, errors, testing, observability, docs, git
- Related skills: `drf-security` (rules, audit.py), `drf-pentest` (attacks), `drf-clean-architecture` (structure).

## Definition of done
- [ ] Every `REQ/NFR/SEC` is implemented and covered by a tagged test (`trace.py` green)
- [ ] `gates.py run`: all required gates pass (tests, audit, migrations, check, trace)
- [ ] Verification swarm run on the final code; ledger has no open MEDIUM/HIGH
- [ ] Red team found nothing exploitable on the final code (or each item fixed and re-attacked)
- [ ] End-to-end flows pass on a fresh database; docs and runbook delivered; residual risks listed
