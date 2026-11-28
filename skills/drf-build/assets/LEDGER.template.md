# LEDGER - findings, decisions, iteration log

Statuses: `open` -> `confirmed` (reproduced by a failing test) -> `fixing` -> `fixed` (gates re-run) -> `verified` (fresh agent re-checked) | `accepted` (reason + owner) | `rejected` (false positive, evidence).
Severity: HIGH / MEDIUM / LOW. **Exit rule:** no `open|confirmed|fixing|fixed` MEDIUM/HIGH; every LOW `verified` or `accepted`.

## Findings
| ID | Sev | Source (agent/gate) | Where | Evidence | Owner slice | Status | Test |
|----|-----|---------------------|-------|----------|-------------|--------|------|
| F-001 | HIGH | red-team | apps/x/views.py:42 | GET /api/x/7/ as B -> 200 | x | open | |

## Decisions
| Date | Decision | Why | Alternatives rejected |
|------|----------|-----|-----------------------|

## File ownership (parallel writers)
| Path | Owner (agent/slice) | Wave |
|------|---------------------|------|

## Iteration log
| # | Time | Action | Gates result | Failing set | Next hypothesis |
|---|------|--------|--------------|-------------|-----------------|
