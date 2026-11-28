# BUILD_PLAN.md structure

Copy `assets/BUILD_PLAN.template.md` to `.drf-build/BUILD_PLAN.md` and fill it. The plan is the single source of truth: agents read it,
tests cite its ids, `scripts/trace.py` proves coverage. Keep ids stable (never renumber); mark dropped items `deferred` or `out of scope`.

## 1. Vision and scope
One paragraph: problem, users, success criteria. **Out of scope** list (prevents silent scope growth).

## 2. Requirements (table rows are machine-read by trace.py)
```markdown
| ID      | Requirement                                         | Priority | Status |
|---------|-----------------------------------------------------|----------|--------|
| REQ-001 | A visitor can register with email + password        | must     | todo   |
| NFR-001 | List endpoints answer < 300 ms p95 with 10k rows    | should   | todo   |
| SEC-001 | A user can never read or change another user's data | must     | todo   |
```
Rules: **atomic** (one behaviour), **testable** (a test can fail), **no solution leakage** (what, not how), priority `must/should/could`.
Prefixes: `REQ` functional, `NFR` non-functional (performance, availability, observability, accessibility), `SEC` security/privacy.
Status: `todo`, `in-progress`, `done`, `deferred` (not checked by trace.py).

### Acceptance criteria (one block per must requirement)
```markdown
**REQ-001** Given no account for ada@example.com, when she POSTs valid credentials to /api/v1/auth/register/,
then 201, the password is stored hashed, a verification email is queued, and the response contains no password or token.
Also: duplicate email -> 400 with a generic message; weak password -> 400; 6th attempt in an hour -> 429.
```
Cover the happy path, validation failures, permission failures, abuse (rate), and idempotency/race where relevant.

## 3. Domain model
Entities with fields, types, constraints (unique, check), relations (`on_delete` choice), indexes, soft-delete or audit needs, **state machines**
(`draft -> submitted -> approved`), data classification (public / internal / personal / sensitive) and retention.

## 4. Roles and permission matrix
| Resource | anonymous | user (owner) | user (other) | staff | admin |
|----------|-----------|--------------|--------------|-------|-------|
| Invoice  | -         | CRUD own     | none (404)   | read  | all   |
Every cell becomes a test (`SEC-` ids). "none" means 404/403 and absent from lists.

## 5. API surface
| Operation | Verb + path | Input | Output | Permission | Throttle scope | Notes |
One row per operation. Mark public endpoints explicitly with the reason. Pagination, filtering whitelist, ordering whitelist, idempotency key if needed.

## 6. Flows
Numbered multi-step journeys (register -> verify -> login -> create -> pay -> webhook -> confirm) including failure branches. Each flow becomes an end-to-end scenario.

## 7. Threat model (STRIDE-lite)
| Asset | Actor | Abuse case | Mitigation (-> SEC id) | Test |
|-------|-------|------------|-------------------------|------|
| Invoices | other user | read/modify by id guessing | scoped selector, 404 | SEC-001 |
| Login | botnet | credential stuffing | per-IP + per-account throttle, generic errors | SEC-004 |
Consider per flow: Spoofing (auth), Tampering (mass assignment, replay), Repudiation (audit log), Information disclosure (data exposure, errors),
Denial of service (pagination, uploads, throttles), Elevation of privilege (roles, object permissions). Include third-party/webhook trust and SSRF surfaces.

## 8. Integrations
Provider, purpose, data sent, failure mode (timeouts, retries, idempotency), secret location, webhook verification.

## 9. Slices, dependencies, ownership
```markdown
| Slice | Requirements | Depends on | Owns (files/dirs) | Wave |
|-------|--------------|------------|-------------------|------|
| platform | NFR-*, SEC-005.. | - | config/, core/, conftest | 0 |
| accounts | REQ-001..004, SEC-004 | platform | apps/accounts/ | 1 |
| invoices | REQ-010..015, SEC-001..003 | accounts | apps/invoices/ | 2 |
```
A slice is a **vertical** feature (model -> selector -> service -> API -> tests). Slices in the same wave must not share owned files.

## 10. Assumptions, risks, open questions
Assumptions (with defaults taken), risks (likelihood/impact/mitigation), open questions (who decides, by when).

## 11. Traceability (generated)
`python <skill_dir>/scripts/trace.py .drf-build/BUILD_PLAN.md --code . --format markdown` -> paste the result here at handoff.

## Tagging tests
Put the ids in the test name, docstring or a trailing comment: `def test_a_cannot_read_b_invoice(self):  # SEC-001 REQ-014`.
Ids in source files document intent but **do not** count as coverage; only tests do.
