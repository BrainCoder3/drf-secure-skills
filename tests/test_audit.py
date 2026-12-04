"""Tests for skills/drf-security/scripts/audit.py (stdlib unittest: python -m unittest discover -s tests -v)."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(ROOT, "tests", "fixtures")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod            # required by dataclasses on recent Python versions
    spec.loader.exec_module(mod)
    return mod


audit = load("skills/drf-security/scripts/audit.py", "drf_audit")


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = audit.main(list(args))
    return code, out.getvalue()


def findings(target, *extra):
    code, text = run(target, "--format", "json", "--min-severity", "INFO", "--verbose", *extra)
    return code, json.loads(text)["findings"]


class VulnerableFixtureTests(unittest.TestCase):
    EXPECTED = {
        "DJ001", "DJ002", "DJ003", "DJ004", "DJ013", "DRF001", "DRF002", "DRF003", "DRF004", "JWT001", "JWT003",
        "SER001", "SER002", "SER003", "AUTHZ004", "AUTHZ005", "AUTHZ006", "AUTHZ008", "MASS001", "FILTER001",
        "INJ001", "INJ003", "INJ004", "INJ005", "SSRF001", "NET001", "CRYPTO003", "PATH001", "ERR001", "SEC001", "CSRF001",
    }

    def test_detects_every_planted_flaw(self):
        code, items = findings(os.path.join(FIXTURES, "vulnerable_app"))
        found = {f["rule"] for f in items}
        self.assertEqual(code, 1, "HIGH findings must fail the run")
        self.assertFalse(self.EXPECTED - found, f"missed: {sorted(self.EXPECTED - found)}")

    def test_findings_have_locations_and_fingerprints(self):
        _, items = findings(os.path.join(FIXTURES, "vulnerable_app"))
        for f in items:
            self.assertGreaterEqual(f["line"], 1)
            self.assertTrue(f["file"])
            self.assertEqual(len(f["fingerprint"]), 16)


class SecureFixtureTests(unittest.TestCase):
    def test_no_medium_or_high(self):
        code, items = findings(os.path.join(FIXTURES, "secure_app"))
        bad = [f for f in items if f["severity"] in ("MEDIUM", "HIGH")]
        self.assertEqual(code, 0)
        self.assertEqual(bad, [], f"false positives: {[(f['rule'], f['file'], f['line']) for f in bad]}")


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_inline_suppression(self):
        self.write("a.py", "eval(x)  # drf-security: ignore[INJ003] reviewed: constant input\n")
        _, items = findings(self.tmp.name)
        self.assertEqual([f for f in items if f["rule"] == "INJ003"], [])

    def test_file_suppression(self):
        self.write("a.py", "# drf-security: ignore-file[INJ003]\neval(x)\n")
        _, items = findings(self.tmp.name)
        self.assertEqual([f for f in items if f["rule"] == "INJ003"], [])

    def test_baseline_hides_accepted_findings_but_not_new_ones(self):
        self.write("a.py", "eval(x)\n")
        base = os.path.join(self.tmp.name, "base.json")
        code, _ = run(self.tmp.name, "--write-baseline", base)
        self.assertEqual(code, 0)
        _, items = findings(self.tmp.name, "--baseline", base)
        self.assertEqual([f for f in items if f["rule"] == "INJ003"], [])
        self.write("b.py", "exec(y)\n")
        _, items = findings(self.tmp.name, "--baseline", base)
        self.assertEqual({f["file"] for f in items if f["rule"] == "INJ003"}, {"b.py"})

    def test_sarif_is_valid_shape(self):
        self.write("a.py", "eval(x)\n")
        code, text = run(self.tmp.name, "--format", "sarif")
        doc = json.loads(text)
        self.assertEqual(doc["version"], "2.1.0")
        result = doc["runs"][0]["results"][0]
        self.assertEqual(result["level"], "error")
        self.assertIn("physicalLocation", result["locations"][0])
        self.assertTrue(doc["runs"][0]["tool"]["driver"]["rules"])

    def test_test_files_are_not_scanned_for_code_rules(self):
        os.makedirs(os.path.join(self.tmp.name, "tests"))
        self.write("tests/test_x.py", "eval(x)\n")
        _, items = findings(self.tmp.name)
        self.assertEqual([f for f in items if f["rule"] == "INJ003"], [])

    def test_inherited_permission_classes_are_resolved(self):
        self.write("v.py", (
            "from rest_framework.views import APIView\n"
            "class Base(APIView):\n    permission_classes = [IsAuthenticated]\n"
            "class Child(Base):\n    pass\n"))
        _, items = findings(self.tmp.name)
        self.assertEqual([f for f in items if f["rule"] == "AUTHZ001" and "Child" in f["message"]], [])

    def test_fail_on_threshold(self):
        self.write("a.py", "import hashlib\nhashlib.md5(b'x')\n")
        code, _ = run(self.tmp.name, "--fail-on", "LOW")
        self.assertEqual(code, 1)
        code, _ = run(self.tmp.name, "--fail-on", "HIGH")
        self.assertEqual(code, 0)

    def test_invalid_directory(self):
        self.assertEqual(run(os.path.join(self.tmp.name, "nope"))[0], 2)


class HealthScoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        with open(os.path.join(self.tmp.name, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def score(self, *extra):
        code, text = run(self.tmp.name, "--format", "json", *extra)
        return code, json.loads(text)["score"]

    def test_empty_project_fails_without_a_score(self):
        code, text = run(self.tmp.name, "--format", "json", "--min-score", "100")
        report = json.loads(text)
        self.assertEqual(code, 1)
        self.assertEqual(report["files_scanned"], 0)
        self.assertIsNone(report["score"])
        self.assertIn("No Python files", report["scan_errors"][0]["message"])

    def test_syntax_error_marks_a_partial_scan_incomplete(self):
        self.write("good.py", "x = 1\n")
        self.write("broken.py", "def broken(:\n")
        code, text = run(self.tmp.name, "--format", "json", "--min-score", "100")
        report = json.loads(text)
        self.assertEqual(code, 1)
        self.assertEqual(report["files_scanned"], 1)
        self.assertIsNone(report["score"])
        self.assertEqual(report["scan_errors"][0]["file"], "broken.py")
        self.assertEqual(report["scan_errors"][0]["line"], 1)
        code, text = run(self.tmp.name, "--format", "sarif")
        self.assertEqual(code, 1)
        props = json.loads(text)["runs"][0]["properties"]
        self.assertEqual(props["scanErrors"], report["scan_errors"])

    def test_clean_project_scores_100(self):
        self.write("a.py", "x = 1\n")
        _, s = self.score()
        self.assertEqual((s["overall"], s["grade"]), (100, "A"))

    def test_severity_points_and_per_rule_cap(self):
        self.write("a.py", "\n".join(["eval(x)"] * 10) + "\n")       # 10 HIGH findings of ONE rule: capped at 3 x 10 points
        _, s = self.score()
        self.assertEqual(s["overall"], 70)
        self.assertEqual(s["categories"]["Injection and unsafe code"]["score"], 70)
        self.assertEqual(s["categories"]["Configuration and transport"]["score"], 100)

    def test_distinct_rules_add_up_and_floor_at_zero(self):
        self.write("a.py", "eval(x)\nimport pickle\npickle.loads(b)\nos.system(c)\nopen(request.GET['f'])\nverify=False\n")
        _, s = self.score()
        self.assertLess(s["overall"], 70)
        self.assertGreaterEqual(s["overall"], 0)

    def test_vulnerable_fixture_fails_and_secure_fixture_is_a(self):
        bad = json.loads(run(os.path.join(FIXTURES, "vulnerable_app"), "--format", "json")[1])["score"]
        good = json.loads(run(os.path.join(FIXTURES, "secure_app"), "--format", "json")[1])["score"]
        self.assertEqual(bad["grade"], "F")
        self.assertEqual(good["grade"], "A")

    def test_min_score_gate(self):
        self.write("a.py", "import hashlib\nhashlib.md5(b'x')\n")      # one LOW (1 point): score 99
        self.assertEqual(run(self.tmp.name, "--min-score", "99")[0], 0)
        self.assertEqual(run(self.tmp.name, "--min-score", "100")[0], 1)

    def test_text_report_and_sarif_carry_the_score(self):
        self.write("a.py", "eval(x)\n")
        _, text = run(self.tmp.name)
        self.assertIn("Health score: 90/100 (grade A)", text)
        _, sarif = run(self.tmp.name, "--format", "sarif")
        self.assertEqual(json.loads(sarif)["runs"][0]["properties"]["healthScore"]["overall"], 90)

    def test_baselined_and_suppressed_findings_do_not_cost_points(self):
        self.write("a.py", "eval(x)  # drf-security: ignore[INJ003] reviewed\n")
        self.assertEqual(self.score()[1]["overall"], 100)


class ReadOnlySerializerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        with open(os.path.join(self.tmp.name, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    SERIALIZER = (
        "from rest_framework import serializers\n"
        "class AccountDetailSerializer(serializers.ModelSerializer):\n"
        "    class Meta:\n"
        "        model = Account\n"
        "        fields = ['id', 'email', 'role']\n"
        "        {ro}\n"
    )

    def sensitive(self, ro):
        self.write("s.py", self.SERIALIZER.format(ro=ro))
        _, items = findings(self.tmp.name)
        return [f for f in items if f["rule"] == "SER001"]

    def test_read_only_fields_equals_fields_protects_everything(self):
        self.assertEqual(self.sensitive("read_only_fields = fields"), [])

    def test_explicit_read_only_list_protects_listed_fields(self):
        self.assertEqual(self.sensitive("read_only_fields = ['id', 'role']"), [])

    def test_writable_role_is_still_reported(self):
        self.assertEqual(len(self.sensitive("read_only_fields = ['id']")), 1)


class SettingsSplitAcrossModulesTests(unittest.TestCase):
    """A hardened project may configure LOGGING/CSP outside settings.py: the scanner must not report them as missing."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        with open(os.path.join(self.tmp.name, name), "w", encoding="utf-8") as fh:
            fh.write(text)

    def rules(self):
        _, items = findings(self.tmp.name)
        return {f["rule"] for f in items}

    def test_missing_logging_and_csp_are_reported(self):
        self.write("settings.py", "INSTALLED_APPS = []\n")
        self.assertTrue({"DJ009", "DJ014"} <= self.rules())

    def test_logging_imported_and_csp_in_middleware_are_accepted(self):
        self.write("settings.py", "INSTALLED_APPS = []\nfrom .logging_config import LOGGING\n")
        self.write("security_headers.py", 'def mw(r):\n    r["Content-Security-Policy"] = "default-src \'none\'"\n')
        self.assertFalse({"DJ009", "DJ014"} & self.rules())


class CatalogueTests(unittest.TestCase):
    def test_every_rule_has_complete_metadata(self):
        for rid, (sev, title, cwe, owasp, fix) in audit.RULES.items():
            self.assertIn(sev, audit.SEV, rid)
            self.assertTrue(title and cwe.startswith("CWE-") and owasp and fix, rid)

    def test_explain_and_list(self):
        self.assertEqual(run("--explain", "DRF001")[0], 0)
        self.assertEqual(run("--explain", "NOPE")[0], 2)
        code, text = run("--list-rules")
        self.assertEqual(code, 0)
        self.assertEqual(len(text.strip().splitlines()), len(audit.RULES))

    def test_rules_used_in_code_exist(self):
        for _, rule, _ in audit.LINE_RULES:
            self.assertIn(rule, audit.RULES)


if __name__ == "__main__":
    unittest.main()
