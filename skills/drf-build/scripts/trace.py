#!/usr/bin/env python3
"""drf-build traceability checker: every requirement in BUILD_PLAN.md must be proven by at least one test (stdlib only).

    python trace.py .drf-build/BUILD_PLAN.md --code backend [--fail-uncovered] [--format text|json|markdown]

Requirement rows are Markdown table rows whose first cell is an id such as REQ-001, SEC-004, NFR-002 (see references/plan-template.md):
    | REQ-001 | Users can register | must | todo |
Mark non-goals with `deferred` or `out of scope` anywhere in the row: they are not checked.
A test "covers" an id when the id appears in a test file (comment, docstring, test name or `@tag`):
    def test_a_cannot_read_b_invoice(self):   # SEC-003 REQ-014
Exit codes: 0 = all covered (or --fail-uncovered not set) | 1 = uncovered requirements | 2 = usage error
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Optional

ID_RX = re.compile(r"\b((?:REQ|SEC|NFR)-\d{2,4})\b")
ROW_RX = re.compile(r"^\s*\|\s*((?:REQ|SEC|NFR)-\d{2,4})\s*\|(.*)$")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "migrations", "staticfiles", ".drf-build"}


def parse_plan(path: str) -> dict[str, dict]:
    reqs: dict[str, dict] = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = ROW_RX.match(line)
            if not m:
                continue
            rid, rest = m.group(1), m.group(2)
            cells = [c.strip() for c in rest.split("|") if c.strip()]
            reqs[rid] = {"text": cells[0] if cells else "", "deferred": bool(re.search(r"deferred|out of scope", rest, re.I))}
    return reqs


def is_test_file(rel: str) -> bool:
    p = "/" + rel.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]
    return name.endswith(".py") and ("/tests/" in p or "/test/" in p or name.startswith("test_") or name.endswith("_test.py") or name == "tests.py")


def scan(code_dir: str) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    tests: dict[str, set[str]] = {}
    source: dict[str, set[str]] = {}
    for dp, dn, fn in os.walk(code_dir):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if not f.endswith(".py"):
                continue
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, code_dir).replace("\\", "/")
            try:
                with open(full, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            target = tests if is_test_file(rel) else source
            for rid in set(ID_RX.findall(text)):
                target.setdefault(rid, set()).add(rel)
    return tests, source


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Requirement -> test traceability check", epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", help="path to BUILD_PLAN.md")
    ap.add_argument("--code", default=".", help="project directory to scan for tests")
    ap.add_argument("--fail-uncovered", action="store_true")
    ap.add_argument("--format", choices=["text", "json", "markdown"], default="text")
    a = ap.parse_args(argv)

    if not os.path.exists(a.plan):
        print(f"plan not found: {a.plan}", file=sys.stderr)
        return 2
    reqs = parse_plan(a.plan)
    if not reqs:
        print("no requirement rows found (expected table rows starting with REQ-001, SEC-001, NFR-001)", file=sys.stderr)
        return 2
    tests, source = scan(a.code)

    rows = []
    for rid in sorted(reqs):
        info = reqs[rid]
        rows.append({"id": rid, "text": info["text"], "deferred": info["deferred"], "tests": sorted(tests.get(rid, [])),
                     "code": sorted(source.get(rid, []))})
    checked = [r for r in rows if not r["deferred"]]
    uncovered = [r["id"] for r in checked if not r["tests"]]
    unknown = sorted((set(tests) | set(source)) - set(reqs))

    if a.format == "json":
        print(json.dumps({"requirements": rows, "uncovered": uncovered, "unknown_ids_in_code": unknown}, indent=2))
    elif a.format == "markdown":
        print("| ID | Requirement | Tests | Status |\n|----|-------------|-------|--------|")
        for r in rows:
            status = "deferred" if r["deferred"] else ("covered" if r["tests"] else "**UNCOVERED**")
            print(f"| {r['id']} | {r['text']} | {', '.join(r['tests']) or '-'} | {status} |")
    else:
        for r in rows:
            status = "deferred" if r["deferred"] else ("ok" if r["tests"] else "MISSING")
            print(f"[{status:8}] {r['id']}  {r['text'][:70]}" + (f"  <- {', '.join(r['tests'][:2])}" if r["tests"] else ""))
        print(f"\n{len(checked) - len(uncovered)}/{len(checked)} requirements covered by tests; {len(rows) - len(checked)} deferred.")
        if uncovered:
            print("UNCOVERED: " + ", ".join(uncovered))
        if unknown:
            print("Ids referenced in code but absent from the plan (typo or stale): " + ", ".join(unknown))
    return 1 if (uncovered and a.fail_uncovered) else 0


if __name__ == "__main__":
    sys.exit(main())
