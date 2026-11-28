#!/usr/bin/env python3
"""drf-build quality gates: the objective, machine-checkable definition of "done" (stdlib only).

    python gates.py init  [--root DIR]            detect the Django project and write <root>/.drf-build/gates.json
    python gates.py list  [--root DIR]
    python gates.py run   [--root DIR] [--only ID ...] [--stall-after N] [--json]

`run` executes every gate, prints a table plus the tail of each failing gate, writes `.drf-build/gates-report.json`
and appends the failing set to `.drf-build/gates-history.jsonl` for stall detection.

Exit codes: 0 = every required gate passed | 1 = a required gate failed | 2 = usage/config error
            3 = STALLED: the same required gates failed N runs in a row (change strategy or escalate; do not retry blindly)

A gate: {"id", "title", "cmd", "required": true, "timeout": 1800, "cwd": "project"|"root", "env": {},
         "requires": "<executable that must exist, else SKIPPED>", "requires_file": "<path relative to root>"}
Placeholders in cmd: {python} project interpreter (.venv if present) | {project} project dir | {skills} skills dir | {state} .drf-build dir
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from typing import Optional

STATE_DIRNAME = ".drf-build"
SKILLS_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def find_project(root: str) -> Optional[str]:
    if os.path.exists(os.path.join(root, "manage.py")):
        return root
    for dp, dn, _ in os.walk(root):
        dn[:] = [d for d in dn if d not in {".venv", "venv", "node_modules", ".git", "__pycache__", STATE_DIRNAME}]
        if dp[len(root):].count(os.sep) > 2:
            dn[:] = []
        if os.path.exists(os.path.join(dp, "manage.py")):
            return dp
    return None


def project_python(project: str) -> str:
    for cand in (".venv/Scripts/python.exe", ".venv/bin/python", "venv/Scripts/python.exe", "venv/bin/python"):
        full = os.path.join(project, cand)
        if os.path.exists(full):
            return full
    return sys.executable


def default_gates(project: str, root: str) -> list[dict]:
    rel = os.path.relpath(project, root) or "."
    settings_test = None
    for cand in ("config/settings_test.py", "settings_test.py", "config/settings/test.py"):
        if os.path.exists(os.path.join(project, cand)):
            settings_test = cand[:-3].replace("/", ".")
            break
    test_cmd = "{python} manage.py test" + (f" --settings={settings_test}" if settings_test else "")
    return [
        {"id": "django-check", "title": "manage.py check", "cmd": "{python} manage.py check", "required": True, "timeout": 300},
        {"id": "migrations", "title": "no missing migrations", "cmd": "{python} manage.py makemigrations --check --dry-run", "required": True, "timeout": 300},
        {"id": "tests", "title": "full test suite (unit + API + security)", "cmd": test_cmd, "required": True, "timeout": 3600},
        {"id": "audit", "title": "drf-security static audit (no MEDIUM/HIGH)", "cmd": "{python} {skills}/drf-security/scripts/audit.py . --fail-on MEDIUM", "required": True, "timeout": 600},
        {"id": "trace", "title": "every requirement has a test", "cmd": "{python} {skills}/drf-build/scripts/trace.py {state}/BUILD_PLAN.md --code . --fail-uncovered",
         "required": True, "timeout": 120, "requires_file": f"{STATE_DIRNAME}/BUILD_PLAN.md"},
        {"id": "deploy-check", "title": "manage.py check --deploy (set production env vars first)", "cmd": "{python} manage.py check --deploy --fail-level WARNING", "required": False, "timeout": 300},
        {"id": "pip-audit", "title": "dependency CVEs", "cmd": "pip-audit -r requirements.txt", "required": False, "timeout": 600, "requires": "pip-audit"},
        {"id": "bandit", "title": "bandit static analysis", "cmd": "bandit -q -r . -x ./tests,./.venv,./venv", "required": False, "timeout": 600, "requires": "bandit"},
    ]


def cfg_path(root: str) -> str:
    return os.path.join(root, STATE_DIRNAME, "gates.json")


def load_config(root: str) -> dict:
    path = cfg_path(root)
    if not os.path.exists(path):
        raise SystemExit(f"{path} not found: run `gates.py init --root {root}` first")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def cmd_init(a: argparse.Namespace) -> int:
    root = os.path.abspath(a.root)
    project = find_project(root)
    if not project:
        print("no manage.py found (depth <= 2): scaffold the Django project first, then run init", file=sys.stderr)
        return 2
    os.makedirs(os.path.join(root, STATE_DIRNAME), exist_ok=True)
    config = {"project": os.path.relpath(project, root).replace("\\", "/"), "stall_after": 3, "gates": default_gates(project, root)}
    with open(cfg_path(root), "w", encoding="utf-8") as fh:
        json.dump(config, fh, indent=2)
    print(f"wrote {cfg_path(root)} (project: {config['project']}, {len(config['gates'])} gates). Edit it: add project-specific gates (e2e, probe, load).")
    return 0


def cmd_list(a: argparse.Namespace) -> int:
    root = os.path.abspath(a.root)
    for g in load_config(root)["gates"]:
        print(f"{g['id']:14} {'required' if g.get('required', True) else 'optional':9} {g['title']}")
    return 0


def expand(cmd: str, project: str, root: str) -> str:
    return (cmd.replace("{python}", f'"{project_python(project)}"').replace("{project}", f'"{project}"')
            .replace("{skills}", SKILLS_DIR).replace("{state}", os.path.join(root, STATE_DIRNAME)))


def run_gate(g: dict, project: str, root: str) -> dict:
    res = {"id": g["id"], "title": g.get("title", g["id"]), "required": g.get("required", True)}
    if g.get("requires") and shutil.which(g["requires"]) is None:
        return {**res, "status": "skipped", "seconds": 0, "note": f"'{g['requires']}' not installed", "tail": []}
    if g.get("requires_file") and not os.path.exists(os.path.join(root, g["requires_file"])):
        return {**res, "status": "skipped", "seconds": 0, "note": f"{g['requires_file']} missing", "tail": []}
    cwd = root if g.get("cwd") == "root" else project
    env = {**os.environ, **{k: str(v) for k, v in g.get("env", {}).items()}}
    start = time.time()
    try:
        proc = subprocess.run(expand(g["cmd"], project, root), shell=True, cwd=cwd, env=env, capture_output=True, text=True,
                              timeout=g.get("timeout", 1800), encoding="utf-8", errors="replace")
        out = (proc.stdout + "\n" + proc.stderr).strip().splitlines()
        return {**res, "status": "pass" if proc.returncode == 0 else "fail", "code": proc.returncode,
                "seconds": round(time.time() - start, 1), "tail": out[-40:]}
    except subprocess.TimeoutExpired:
        return {**res, "status": "timeout", "seconds": round(time.time() - start, 1), "tail": ["timed out"]}


def cmd_run(a: argparse.Namespace) -> int:
    root = os.path.abspath(a.root)
    config = load_config(root)
    project = os.path.abspath(os.path.join(root, config.get("project", ".")))
    gates = [g for g in config["gates"] if not a.only or g["id"] in a.only]
    if not gates:
        print("no gate selected", file=sys.stderr)
        return 2

    results = [run_gate(g, project, root) for g in gates]
    failed = [r["id"] for r in results if r["required"] and r["status"] in ("fail", "timeout")]

    state = os.path.join(root, STATE_DIRNAME)
    os.makedirs(state, exist_ok=True)
    report = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "ok": not failed, "failed_required": failed, "gates": results}
    with open(os.path.join(state, "gates-report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)

    stalled = False
    if not a.only:                                   # partial runs do not count as an attempt
        hist = os.path.join(state, "gates-history.jsonl")
        with open(hist, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"time": report["time"], "failed": sorted(failed)}) + "\n")
        with open(hist, encoding="utf-8") as fh:
            runs = [json.loads(l)["failed"] for l in fh if l.strip()]
        n = a.stall_after or config.get("stall_after", 3)
        stalled = bool(failed) and len(runs) >= n and all(r == sorted(failed) for r in runs[-n:])

    if a.json:
        print(json.dumps({**report, "stalled": stalled}, indent=2))
    else:
        icon = {"pass": "PASS", "fail": "FAIL", "timeout": "TIME", "skipped": "skip"}
        for r in results:
            extra = f"  ({r['note']})" if r.get("note") else ""
            print(f"[{icon[r['status']]}] {r['id']:14} {'req' if r['required'] else 'opt'}  {r['seconds']:>7}s  {r['title']}{extra}")
        for r in results:
            if r["status"] in ("fail", "timeout") and r["required"]:
                print(f"\n--- {r['id']} (last lines) ---\n" + "\n".join(r["tail"][-15:]))
        print(f"\n{'ALL REQUIRED GATES PASSED' if not failed else 'FAILED: ' + ', '.join(failed)}")
        if stalled:
            print(f"STALLED: the same gates failed {config.get('stall_after', 3)} runs in a row. Do not retry the same approach: "
                  "diagnose the root cause, ask the architect agent for another approach, or escalate to the user with evidence.")
    if stalled:
        return 3
    return 1 if failed else 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="drf-build quality gates", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    for name, fn in (("init", cmd_init), ("list", cmd_list), ("run", cmd_run)):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.set_defaults(fn=fn)
        if name == "run":
            p.add_argument("--only", nargs="*", help="run only these gate ids (not counted for stall detection)")
            p.add_argument("--stall-after", type=int, default=0)
            p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
