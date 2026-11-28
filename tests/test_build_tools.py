"""Tests for skills/drf-build/scripts/gates.py and trace.py."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(rel, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gates = load("skills/drf-build/scripts/gates.py", "drf_gates")
trace = load("skills/drf-build/scripts/trace.py", "drf_trace")

PLAN = """# Plan
| ID | Requirement | Priority | Status |
|----|-------------|----------|--------|
| REQ-001 | Users can register | must | todo |
| REQ-002 | Users can list invoices | must | todo |
| SEC-001 | A cannot read B's invoices | must | todo |
| REQ-003 | CSV export | could | deferred |
"""


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def quiet(fn, *args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = fn(*args)
    return code, out.getvalue() + err.getvalue()


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path


class TraceTests(Workspace):
    def test_reports_uncovered_and_deferred(self):
        plan = self.write(".drf-build/BUILD_PLAN.md", PLAN)
        self.write("app/tests/test_a.py", "def test_register():  # REQ-001\n    pass\n")
        code, out = quiet(trace.main, [plan, "--code", self.root, "--fail-uncovered"])
        self.assertEqual(code, 1)
        self.assertIn("UNCOVERED: REQ-002, SEC-001", out)
        self.assertNotIn("REQ-003,", out)

    def test_all_covered_passes(self):
        plan = self.write(".drf-build/BUILD_PLAN.md", PLAN)
        self.write("app/tests/test_a.py", "# REQ-001 REQ-002 SEC-001\n")
        code, out = quiet(trace.main, [plan, "--code", self.root, "--fail-uncovered"])
        self.assertEqual(code, 0)
        self.assertIn("3/3 requirements covered", out)

    def test_ids_in_source_do_not_count_as_tests(self):
        plan = self.write(".drf-build/BUILD_PLAN.md", PLAN)
        self.write("app/services.py", "# implements REQ-001 REQ-002 SEC-001\n")
        code, _ = quiet(trace.main, [plan, "--code", self.root, "--fail-uncovered"])
        self.assertEqual(code, 1)

    def test_unknown_ids_are_reported(self):
        plan = self.write(".drf-build/BUILD_PLAN.md", PLAN)
        self.write("app/tests/test_a.py", "# REQ-001 REQ-002 SEC-001 REQ-099\n")
        _, out = quiet(trace.main, [plan, "--code", self.root])
        self.assertIn("REQ-099", out)

    def test_json_and_markdown_formats(self):
        plan = self.write(".drf-build/BUILD_PLAN.md", PLAN)
        self.write("app/tests/test_a.py", "# REQ-001\n")
        _, out = quiet(trace.main, [plan, "--code", self.root, "--format", "json"])
        data = json.loads(out)
        self.assertEqual(data["uncovered"], ["REQ-002", "SEC-001"])
        _, md = quiet(trace.main, [plan, "--code", self.root, "--format", "markdown"])
        self.assertIn("**UNCOVERED**", md)

    def test_usage_errors(self):
        self.assertEqual(quiet(trace.main, [os.path.join(self.root, "nope.md")])[0], 2)
        empty = self.write("plan.md", "# nothing here\n")
        self.assertEqual(quiet(trace.main, [empty])[0], 2)


class GatesTests(Workspace):
    def config(self, gate_list, **extra):
        self.write("manage.py", "")
        self.write(".drf-build/gates.json", json.dumps({"project": ".", "gates": gate_list, **extra}))

    def gate(self, gid, code, **kw):
        return {"id": gid, "title": gid, "cmd": f'"{sys.executable}" -c "import sys; print(\'out-{gid}\'); sys.exit({code})"', **kw}

    def test_init_detects_project_and_writes_defaults(self):
        self.write("backend/manage.py", "")
        self.write("backend/config/settings_test.py", "")
        code, _ = quiet(gates.main, ["init", "--root", self.root])
        self.assertEqual(code, 0)
        cfg = read_json(os.path.join(self.root, ".drf-build", "gates.json"))
        self.assertEqual(cfg["project"], "backend")
        ids = {g["id"] for g in cfg["gates"]}
        self.assertTrue({"tests", "audit", "trace", "migrations", "django-check"} <= ids)
        tests_gate = next(g for g in cfg["gates"] if g["id"] == "tests")
        self.assertIn("--settings=config.settings_test", tests_gate["cmd"])

    def test_init_without_django_project_fails(self):
        self.assertEqual(quiet(gates.main, ["init", "--root", self.root])[0], 2)

    def test_pass_fail_and_report(self):
        self.config([self.gate("ok", 0), self.gate("bad", 1)])
        code, out = quiet(gates.main, ["run", "--root", self.root])
        self.assertEqual(code, 1)
        self.assertIn("FAILED: bad", out)
        self.assertIn("out-bad", out)
        report = read_json(os.path.join(self.root, ".drf-build", "gates-report.json"))
        self.assertFalse(report["ok"])
        self.assertEqual(report["failed_required"], ["bad"])

    def test_optional_failure_does_not_fail_the_run(self):
        self.config([self.gate("ok", 0), self.gate("opt", 1, required=False)])
        self.assertEqual(quiet(gates.main, ["run", "--root", self.root])[0], 0)

    def test_skipped_when_tool_or_file_missing(self):
        self.config([self.gate("a", 1, requires="definitely-not-installed-tool"), self.gate("b", 1, requires_file="missing.md")])
        code, out = quiet(gates.main, ["run", "--root", self.root])
        self.assertEqual(code, 0)
        self.assertIn("not installed", out)
        self.assertIn("missing", out)

    def test_timeout_counts_as_failure(self):
        slow = {"id": "slow", "title": "slow", "cmd": f'"{sys.executable}" -c "import time; time.sleep(5)"', "timeout": 1}
        self.config([slow])
        code, out = quiet(gates.main, ["run", "--root", self.root])
        self.assertEqual(code, 1)
        self.assertIn("TIME", out)

    def test_stall_detection_after_identical_failures(self):
        self.config([self.gate("bad", 1)], stall_after=3)
        codes = [quiet(gates.main, ["run", "--root", self.root])[0] for _ in range(3)]
        self.assertEqual(codes, [1, 1, 3])

    def test_progress_resets_stall(self):
        self.config([self.gate("bad", 1), self.gate("other", 0)], stall_after=3)
        quiet(gates.main, ["run", "--root", self.root])
        quiet(gates.main, ["run", "--root", self.root])
        self.config([self.gate("bad", 0), self.gate("other", 1)], stall_after=3)
        self.assertEqual(quiet(gates.main, ["run", "--root", self.root])[0], 1)

    def test_only_runs_selected_gates_and_does_not_count_for_stall(self):
        self.config([self.gate("a", 1), self.gate("b", 0)], stall_after=2)
        for _ in range(3):
            code, _ = quiet(gates.main, ["run", "--root", self.root, "--only", "a"])
            self.assertEqual(code, 1)

    def test_list(self):
        self.config([self.gate("a", 0)])
        code, out = quiet(gates.main, ["list", "--root", self.root])
        self.assertEqual(code, 0)
        self.assertIn("a", out)


if __name__ == "__main__":
    unittest.main()
