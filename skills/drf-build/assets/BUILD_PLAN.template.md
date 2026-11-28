# BUILD PLAN - <project name>

> Single source of truth. Ids are stable. Structure: see skills/drf-build/references/plan-template.md.
> Created: <date> | Mode: greenfield | brownfield | Autonomous: yes/no

## 1. Vision and scope
<problem, users, success criteria>

**Out of scope:** <list>

## 2. Requirements
| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-001 | <functional requirement> | must | todo |
| NFR-001 | <non-functional requirement> | should | todo |
| SEC-001 | <security requirement> | must | todo |

### Acceptance criteria
**REQ-001** Given ..., when ..., then ...

## 3. Domain model
<entities, constraints, state machines, data classification>

## 4. Roles and permission matrix
| Resource | anonymous | owner | other user | staff | admin |
|----------|-----------|-------|------------|-------|-------|

## 5. API surface
| Operation | Verb + path | Input | Output | Permission | Throttle scope | Notes |
|-----------|-------------|-------|--------|------------|----------------|-------|

## 6. Flows
1. <flow with failure branches>

## 7. Threat model
| Asset | Actor | Abuse case | Mitigation (SEC id) | Test |
|-------|-------|------------|---------------------|------|

## 8. Integrations
| Provider | Purpose | Data sent | Failure mode | Secret | Webhook verification |
|----------|---------|-----------|--------------|--------|----------------------|

## 9. Slices and ownership
| Slice | Requirements | Depends on | Owns (files/dirs) | Wave |
|-------|--------------|------------|-------------------|------|
| platform | | - | config/, core/ | 0 |

## 10. Assumptions, risks, open questions
- Assumption: ...
- Risk: ...
- Open question: ...

## 11. Traceability
<generated at handoff by scripts/trace.py --format markdown>
