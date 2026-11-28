# Security policy

## Scope
This repository ships instructions (skills), a static scanner (`audit.py`) and a black-box prober (`probe.py`).
Relevant reports: the tools executing unintended actions, unsafe defaults in the shipped templates (`assets/`),
guidance that would lead users to an insecure configuration, or supply-chain problems in this repository.

## Reporting
Use GitHub **private vulnerability reporting** (Security tab -> "Report a vulnerability"). Please do not open a public issue for a
vulnerability. Include the file, the version (`plugin.json`), and a minimal reproduction. You will get an acknowledgement as soon as possible.

## Safety design of the tools
- `audit.py` is read-only: it parses source files and runs `git ls-files`; with `--deploy` it runs `manage.py check --deploy` in the project's own environment.
- `probe.py` sends HTTP requests only to the base URL you give it, refuses non-local targets unless `--i-own-this-target`, restricts mutating requests (`--unsafe`) to local targets, and enforces a request budget.
- Nothing is uploaded anywhere; there is no telemetry.

## Responsible use
Only test systems you own or have written permission to test. The red-team material is for defensive use on your own applications.
