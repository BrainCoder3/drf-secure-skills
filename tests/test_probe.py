"""Tests for skills/drf-pentest/scripts/probe.py against in-process mock servers (one insecure, one hardened)."""
import contextlib
import http.server
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("drf_probe", os.path.join(ROOT, "skills/drf-pentest/scripts/probe.py"))
probe = importlib.util.module_from_spec(spec)
sys.modules["drf_probe"] = probe       # required by dataclasses on recent Python versions
spec.loader.exec_module(probe)

SCHEMA = {
    "openapi": "3.0.3",
    "paths": {
        "/api/items/": {"get": {"parameters": []}},
        "/api/items/{id}/": {"get": {"parameters": [{"name": "id", "in": "path", "schema": {"type": "integer"}}]}},
        "/api/private/": {"get": {}, "post": {}},
        "/api/auth/login/": {"post": {"security": [{}]}},
    },
}


class Handler(http.server.BaseHTTPRequestHandler):
    secure = False
    login_attempts = 0

    def log_message(self, *a):
        pass

    def send(self, status, body, headers=None):
        raw = json.dumps(body).encode() if not isinstance(body, bytes) else body
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def hardened_headers(self):
        return {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
                "Cache-Control": "no-store"}

    def do_GET(self):
        secure = type(self).secure
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        h = self.hardened_headers() if secure else {}
        if origin and not secure:
            h.update({"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Credentials": "true"})
        if secure and not host.startswith(("127.0.0.1", "localhost")):
            return self.send(400, {"detail": "bad host"}, h)
        path = self.path.split("?")[0]
        if path == "/api/items/":
            size = 5 if secure else 2000
            items = [{"id": i, "name": f"n{i}"} for i in range(size)]
            if not secure:
                items[0]["password"] = "hunter2"
            return self.send(200, {"results": items}, {**h, "Set-Cookie": "session=abc; Path=/" if not secure else "session=abc; HttpOnly; SameSite=Lax"})
        if path.startswith("/api/items/"):
            return self.send(401 if secure else 200, {"id": 1} if not secure else {"detail": "auth"}, h)
        if path == "/api/private/":
            return self.send(401 if secure else 200, {"detail": "auth"} if secure else {"secret": "x"}, h)
        if path == "/__drf_probe_404__/":
            body = {"detail": "Not found."} if secure else b'Traceback (most recent call last):\n  File "/srv/app/views.py", line 3'
            return self.send(404, body, h)
        return self.send(404, {"detail": "Not found."}, h)

    do_OPTIONS = do_GET

    def do_POST(self):
        secure = type(self).secure
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        if path == "/api/auth/login/":
            type(self).login_attempts += 1
            if secure and type(self).login_attempts > 5:
                return self.send(429, {"detail": "throttled"}, self.hardened_headers())
            return self.send(401, {"detail": "bad credentials"}, self.hardened_headers() if secure else {})
        if path == "/api/private/":
            return self.send(401 if secure else 201, {"detail": "auth"} if secure else {"ok": True})
        return self.send(404, {"detail": "Not found."})


@contextlib.contextmanager
def server(secure):
    Handler.secure = secure
    Handler.login_attempts = 0
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{httpd.server_address[1]}"
    finally:
        httpd.shutdown()
        httpd.server_close()


def run_probe(base, *extra):
    with tempfile.TemporaryDirectory() as tmp:
        schema = os.path.join(tmp, "schema.json")
        with open(schema, "w") as fh:
            json.dump(SCHEMA, fh)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = probe.main(["--base-url", base, "--schema", schema, "--format", "json", "--min-severity", "INFO", *extra])
        text = out.getvalue()
        return code, json.loads(text[text.index("{"):])


class ProbeTests(unittest.TestCase):
    def test_vulnerable_server_is_flagged(self):
        with server(secure=False) as base:
            code, report = run_probe(base, "--unsafe", "--burst", "10")
        checks = {f["check"] for f in report["findings"]}
        self.assertEqual(code, 1)
        for expected in ("anonymous-access", "sensitive-key", "cors", "host-header", "info-leak", "pagination",
                         "cookie-flags", "anonymous-write", "brute-force", "headers"):
            self.assertIn(expected, checks, f"missed {expected}: {sorted(checks)}")

    def test_hardened_server_has_no_high_findings(self):
        with server(secure=True) as base:
            code, report = run_probe(base, "--unsafe", "--burst", "10")
        highs = [f for f in report["findings"] if f["severity"] == "HIGH"]
        self.assertEqual(highs, [], highs)
        self.assertEqual(code, 0)

    def test_idor_between_two_identities(self):
        with server(secure=False) as base:
            code, report = run_probe(base, "--token-a", "A", "--token-b", "B")
        self.assertIn("idor", {f["check"] for f in report["findings"]})

    def test_public_allowlist_silences_reviewed_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            allow = os.path.join(tmp, "public.txt")
            with open(allow, "w") as fh:
                fh.write("^/api/items/\n")
            with server(secure=False) as base:
                _, report = run_probe(base, "--public-allow", allow)
        flagged = [f for f in report["findings"] if f["check"] == "anonymous-access"]
        self.assertTrue(all("/api/items" not in f["target"] for f in flagged), flagged)
        self.assertTrue(any("/api/private/" in f["target"] for f in flagged))

    def test_refuses_remote_targets_without_flag(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            code = probe.main(["--base-url", "https://example.com", "--schema", "x.json"])
        self.assertEqual(code, 2)
        self.assertIn("non-local", buf.getvalue())

    def test_unsafe_is_local_only(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            code = probe.main(["--base-url", "https://example.com", "--schema", "x.json", "--i-own-this-target", "--unsafe"])
        self.assertEqual(code, 2)

    def test_csrf_url_must_be_a_path(self):
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            code = probe.main(["--base-url", "http://127.0.0.1:1", "--schema", "x.json", "--csrf-url", "C:/Program Files/Git/x"])
        self.assertEqual(code, 2)
        self.assertIn("--csrf-url must be a path", buf.getvalue())

    def test_request_budget_is_enforced(self):
        with server(secure=True) as base:
            with tempfile.TemporaryDirectory() as tmp:
                schema = os.path.join(tmp, "s.json")
                with open(schema, "w") as fh:
                    json.dump(SCHEMA, fh)
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf), contextlib.redirect_stdout(io.StringIO()):
                    code = probe.main(["--base-url", base, "--schema", schema, "--max-requests", "2"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
