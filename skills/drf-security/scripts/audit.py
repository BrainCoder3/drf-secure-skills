#!/usr/bin/env python3
"""drf-security static audit: a fast, dependency-free security linter for Django REST Framework projects.

    python audit.py <project_dir> [options]

Examples:
    python audit.py backend
    python audit.py backend --min-severity MEDIUM --fail-on HIGH
    python audit.py backend --format sarif --output audit.sarif      (GitHub code scanning, Trail of Bits tooling)
    python audit.py backend --deploy --settings config.settings      (also runs `manage.py check --deploy`)
    python audit.py --list-rules | --explain DRF001

Exit codes: 0 = no finding at or above --fail-on, 1 = findings, 2 = usage/runtime error.

This is a HEURISTIC scanner: it finds the mistakes AI assistants and rushed humans make most often.
Every finding must be confirmed by reading the code, and a clean run is NOT proof of security.

Suppress a reviewed false positive inline:   # drf-security: ignore[AUTHZ005] reason
Suppress a rule for a whole file (first 10 lines):   # drf-security: ignore-file[SER001]
Accept existing debt without hiding new findings:     --write-baseline base.json  then  --baseline base.json
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from typing import Iterable, Optional

VERSION = "1.1.0"
SEV = {"INFO": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}
SKIP_DIRS = {"venv", ".venv", "env", ".env", "node_modules", "migrations", "__pycache__", ".git", "staticfiles",
             "site-packages", "build", "dist", ".tox", ".mypy_cache", ".pytest_cache", "htmlcov"}

# --------------------------------------------------------------------------------------------------
# Rule catalogue: id -> (severity, title, CWE, OWASP API 2023 / category, how to fix)
# --------------------------------------------------------------------------------------------------
RULES: dict[str, tuple[str, str, str, str, str]] = {
    # --- DRF defaults
    "DRF001": ("HIGH", "No safe DEFAULT_PERMISSION_CLASSES", "CWE-862", "API5", "Set DEFAULT_PERMISSION_CLASSES to IsAuthenticated (DRF default is AllowAny = every view public)."),
    "DRF002": ("MEDIUM", "DEFAULT_AUTHENTICATION_CLASSES not set", "CWE-287", "API2", "Set it explicitly (DRF default: Session + Basic)."),
    "DRF003": ("MEDIUM", "Throttling not configured globally", "CWE-770", "API4", "Set DEFAULT_THROTTLE_CLASSES + DEFAULT_THROTTLE_RATES, plus scoped rates for login/register/forms."),
    "DRF004": ("MEDIUM", "No default pagination", "CWE-770", "API4", "Set DEFAULT_PAGINATION_CLASS + PAGE_SIZE; cap max_page_size."),
    "DRF005": ("LOW", "Browsable API renderer enabled in production", "CWE-200", "API8", "Use JSONRenderer only unless DEBUG."),
    "DRF006": ("LOW", "No custom EXCEPTION_HANDLER", "CWE-209", "API8", "Return generic bodies for unhandled errors and log the trace server-side."),
    "DRF007": ("MEDIUM", "API schema/docs publicly served", "CWE-200", "API9", "Restrict SERVE_PERMISSIONS to admins outside DEBUG."),
    # --- Django settings
    "DJ001": ("HIGH", "SECRET_KEY hardcoded", "CWE-798", "API8", "Read SECRET_KEY from the environment and fail fast when missing."),
    "DJ002": ("HIGH", "DEBUG enabled by default or hardcoded", "CWE-489", "API8", "Default to False; opt in with an explicit environment variable."),
    "DJ003": ("HIGH", "ALLOWED_HOSTS wildcard", "CWE-644", "API8", "List the real hostnames."),
    "DJ004": ("HIGH", "CORS allows every origin", "CWE-942", "API8", "Use an explicit CORS_ALLOWED_ORIGINS list."),
    "DJ005": ("MEDIUM", "CORS credentials with origin regexes", "CWE-942", "API8", "Make sure the regex cannot match attacker-controlled domains."),
    "DJ006": ("MEDIUM", "HTTPS enforcement settings missing", "CWE-319", "API8", "Set SECURE_SSL_REDIRECT, SESSION_COOKIE_SECURE, CSRF_COOKIE_SECURE (True in production)."),
    "DJ007": ("MEDIUM", "HSTS not configured", "CWE-319", "API8", "Set SECURE_HSTS_SECONDS (ramp to 31536000) once HTTPS-only is confirmed."),
    "DJ008": ("LOW", "Browser hardening headers not set explicitly", "CWE-693", "API8", "Set SECURE_CONTENT_TYPE_NOSNIFF, X_FRAME_OPTIONS='DENY', SECURE_REFERRER_POLICY."),
    "DJ009": ("LOW", "No Content-Security-Policy configured", "CWE-693", "API8", "Django 6+: SECURE_CSP; older: django-csp; or set it at the proxy."),
    "DJ010": ("MEDIUM", "Password validators missing", "CWE-521", "API2", "Configure AUTH_PASSWORD_VALIDATORS."),
    "DJ011": ("LOW", "No Argon2 password hasher", "CWE-916", "API2", "Put Argon2PasswordHasher first in PASSWORD_HASHERS (pip install django[argon2])."),
    "DJ012": ("LOW", "No explicit request size limits", "CWE-770", "API4", "Set DATA_UPLOAD_MAX_MEMORY_SIZE (and enforce upload size in validators)."),
    "DJ013": ("HIGH", "Database TLS disabled", "CWE-319", "API8", "Use sslmode=require (or verify-full)."),
    "DJ014": ("LOW", "No LOGGING configuration", "CWE-778", "API10", "Log auth failures, denials and errors with request ids to stdout."),
    "DJ015": ("MEDIUM", "Session/CSRF cookie weakened", "CWE-1004", "API2", "Keep HttpOnly (session) and SameSite Lax/Strict; never SameSite=None without need."),
    "DJ016": ("LOW", "SECURE_PROXY_SSL_HEADER set", "CWE-348", "API8", "Only behind a proxy that overwrites X-Forwarded-Proto; document it."),
    "DJ017": ("MEDIUM", "CSRF_TRUSTED_ORIGINS wildcard", "CWE-352", "API8", "List exact origins."),
    "DJ018": ("HIGH", "DEBUG_PROPAGATE_EXCEPTIONS enabled", "CWE-209", "API8", "Never in production."),
    "DJ019": ("LOW", "Default /admin/ URL mounted", "CWE-200", "API8", "Disable the admin in production or move it behind VPN/2FA."),
    "JWT001": ("MEDIUM", "Access token lifetime too long", "CWE-613", "API2", "Keep access tokens <= 15-30 minutes."),
    "JWT002": ("MEDIUM", "Refresh rotation / blacklist not enabled", "CWE-613", "API2", "ROTATE_REFRESH_TOKENS=True and BLACKLIST_AFTER_ROTATION=True."),
    "JWT003": ("HIGH", "JWT algorithm 'none' or hardcoded signing key", "CWE-347", "API2", "Pin the algorithm; load the key from the environment."),
    # --- Access control (AST)
    "AUTHZ001": ("LOW", "View relies on default permissions", "CWE-862", "API5", "Confirm DEFAULT_PERMISSION_CLASSES is not AllowAny, or set permission_classes explicitly."),
    "AUTHZ002": ("INFO", "Public (AllowAny) view", "CWE-862", "API5", "Confirm it is intentional, throttled, and returns the minimum data."),
    "AUTHZ003": ("MEDIUM", "Public write endpoint without throttle", "CWE-770", "API4/API6", "Add throttle_scope / throttle_classes."),
    "AUTHZ004": ("HIGH", "get_object() override without object-permission check", "CWE-639", "API1", "Call self.check_object_permissions(request, obj) or call super().get_object()."),
    "AUTHZ005": ("MEDIUM", "get_queryset() returns unscoped objects.all()", "CWE-639", "API1", "Filter by request.user / organization / role."),
    "AUTHZ006": ("HIGH", "Privileged field taken from request data", "CWE-915", "API3", "Derive owner/role/status server-side."),
    "AUTHZ007": ("MEDIUM", "Custom @action without permission_classes", "CWE-862", "API5", "Declare permission_classes on every @action."),
    "AUTHZ008": ("HIGH", "permission_classes = [] makes the view public", "CWE-862", "API5", "An empty list means no check at all."),
    "AUTHZ009": ("HIGH", "authentication_classes = [] on a non-public view", "CWE-306", "API2", "Remove, or make the view explicitly public."),
    "AUTHZ010": ("LOW", "@api_view function without @permission_classes", "CWE-862", "API5", "Add @permission_classes([...])."),
    "AUTHZ011": ("MEDIUM", "Direct Model lookup by id in a view (IDOR candidate)", "CWE-639", "API1", "Look the object up through a scoped queryset, then check object permissions."),
    "AUTHZ012": ("LOW", "get_object() override on a singleton", "CWE-639", "API1", "Confirm it can never return another user's object."),
    "SER001": ("MEDIUM", "Sensitive field writable in serializer", "CWE-915", "API3", "Put it in read_only_fields / use a separate admin serializer."),
    "SER002": ("MEDIUM", "Related field queryset not scoped", "CWE-639", "API1/API3", "Scope the PrimaryKeyRelatedField queryset to the caller."),
    "SER003": ("HIGH", "fields = '__all__' on a serializer", "CWE-915", "API3", "List fields explicitly."),
    "SER004": ("MEDIUM", "Serializer Meta.exclude", "CWE-915", "API3", "Use an explicit fields list: new model fields become exposed automatically."),
    "MASS001": ("HIGH", "Request data unpacked into model/ORM call", "CWE-915", "API3", "Validate through a serializer with explicit fields."),
    "FILTER001": ("MEDIUM", "User-controlled ORM filter/ordering", "CWE-943", "API3/API8", "Whitelist filter and ordering fields."),
    "PAG001": ("LOW", "pagination_class = None", "CWE-770", "API4", "An unpaginated list is an unbounded response: use BoundedListPagination (plain array, hard cap) from assets/pagination.py."),
    # --- Injection and unsafe APIs
    "INJ001": ("HIGH", "String-built SQL passed to execute()", "CWE-89", "API8", "Pass parameters separately: cursor.execute(sql, [value])."),
    "INJ002": ("MEDIUM", "raw()/extra()/RawSQL usage", "CWE-89", "API8", "Confirm no user input is concatenated; prefer the ORM."),
    "INJ003": ("HIGH", "eval()/exec()", "CWE-95", "API8", "Remove; never evaluate data."),
    "INJ004": ("HIGH", "pickle / unsafe YAML load", "CWE-502", "API8", "Use json / yaml.safe_load."),
    "INJ005": ("HIGH", "Shell command execution", "CWE-78", "API8", "subprocess with a list and shell=False; validate arguments."),
    "INJ006": ("MEDIUM", "mark_safe / |safe", "CWE-79", "API8", "Never on user-controlled data; sanitize with an allowlist (nh3)."),
    "SSRF001": ("MEDIUM", "Outbound request to a user-influenced URL", "CWE-918", "API7", "Allowlist scheme+host, block private IPs, no redirects, timeout."),
    "NET001": ("HIGH", "TLS verification disabled", "CWE-295", "API10", "Remove verify=False."),
    "NET002": ("LOW", "HTTP call without timeout", "CWE-400", "API4", "Always pass timeout=."),
    "CSRF001": ("MEDIUM", "csrf_exempt", "CWE-352", "API2", "Only for signed webhooks; verify the signature."),
    "CRYPTO001": ("LOW", "md5/sha1 usage", "CWE-327", "API8", "Never for passwords, tokens or signatures."),
    "CRYPTO002": ("LOW", "random module used (not cryptographic)", "CWE-338", "API2", "Use the secrets module for tokens/codes."),
    "CRYPTO003": ("HIGH", "JWT decoded without signature verification", "CWE-347", "API2", "Never verify_signature=False; always pass algorithms=[...]."),
    "PATH001": ("HIGH", "File opened from a request-derived path", "CWE-22", "API8", "Resolve and check against a base directory; use server-side names."),
    "PATH002": ("MEDIUM", "Client filename used for storage/path", "CWE-22", "API8", "Generate random server-side filenames."),
    "ERR001": ("MEDIUM", "Exception detail returned to the client", "CWE-209", "API8", "Return a generic message; log the exception server-side."),
    "ERR002": ("LOW", "Bare/silenced except", "CWE-390", "API10", "Catch specific exceptions and log them."),
    "LOG001": ("MEDIUM", "Possible secret written to logs", "CWE-532", "API10", "Never log passwords, tokens or Authorization headers."),
    # --- Repository hygiene
    "SEC001": ("HIGH", "Credential/token committed in source", "CWE-798", "API8", "Rotate it now and load it from the environment."),
    "ENV001": ("HIGH", "Real .env file tracked by git", "CWE-540", "API8", "git rm --cached it and rotate every secret in it."),
    "ENV002": ("HIGH", ".env not ignored by .gitignore", "CWE-540", "API8", "Add .env to .gitignore."),
    "DEP001": ("LOW", "Dependencies not pinned", "CWE-1104", "API10", "Pin exact versions (or use a lock file) so audits are reproducible."),
    "DEP002": ("LOW", "No dependency vulnerability tooling declared", "CWE-1104", "API10", "Add pip-audit (and run it in CI)."),
    "DEPLOY001": ("MEDIUM", "manage.py check --deploy reported issues", "CWE-16", "API8", "Run it with production settings and fix or justify each warning."),
}


@dataclass
class Finding:
    rule: str
    severity: str
    file: str
    line: int
    message: str
    snippet: str = ""

    @property
    def fingerprint(self) -> str:
        raw = f"{self.rule}|{self.file.replace(os.sep, '/')}|{self.snippet.strip()}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


class Collector:
    def __init__(self) -> None:
        self.items: list[Finding] = []
        self.suppressed = 0

    def add(self, rule: str, file: str, line: int, detail: str = "", sev: Optional[str] = None, snippet: str = "") -> None:
        base = RULES[rule]
        message = base[1] + (f": {detail}" if detail else "")
        self.items.append(Finding(rule, sev or base[0], file, line, message, snippet))


# --------------------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------------------
def read(path: str) -> str:
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def is_test_path(rel: str) -> bool:
    p = "/" + rel.replace("\\", "/")
    name = p.rsplit("/", 1)[-1]
    return ("/tests/" in p or "/test/" in p or name.startswith("test_") or name.endswith("_test.py")
            or name in ("tests.py", "conftest.py") or "/fixtures/" in p)


def py_files(root: str, excludes: list[str]) -> Iterable[str]:
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f.endswith(".py"):
                full = os.path.join(dp, f)
                rel = os.path.relpath(full, root).replace("\\", "/")
                if any(fnmatch.fnmatch(rel, pat) for pat in excludes):
                    continue
                yield full


SUPPRESS_LINE = re.compile(r"drf-security:\s*ignore\[([A-Z0-9_,\s-]+)\]")
SUPPRESS_FILE = re.compile(r"drf-security:\s*ignore-file\[([A-Z0-9_,\s-]+)\]")


def suppressed_rules(lines: list[str], idx: int) -> set[str]:
    out: set[str] = set()
    for i in (idx, idx - 1):
        if 0 <= i < len(lines):
            m = SUPPRESS_LINE.search(lines[i])
            if m:
                out |= {r.strip() for r in m.group(1).split(",")}
    return out


def file_suppressions(lines: list[str]) -> set[str]:
    out: set[str] = set()
    for l in lines[:10]:
        m = SUPPRESS_FILE.search(l)
        if m:
            out |= {r.strip() for r in m.group(1).split(",")}
    return out


# --------------------------------------------------------------------------------------------------
# 1. Settings
# --------------------------------------------------------------------------------------------------
def find_settings(root: str, excludes: list[str]) -> list[str]:
    out = []
    for p in py_files(root, excludes):
        rel = os.path.relpath(p, root).replace("\\", "/")
        if is_test_path(rel):
            continue
        parts = rel.split("/")
        name = parts[-1]
        in_settings_dir = "settings" in parts[:-1]
        if name in ("settings.py", "base.py", "production.py", "prod.py", "common.py") and (name == "settings.py" or in_settings_dir):
            txt = read(p)
            if "INSTALLED_APPS" in txt or "SECRET_KEY" in txt or "REST_FRAMEWORK" in txt:
                out.append(p)
        elif in_settings_dir and name.endswith(".py") and name != "__init__.py":
            txt = read(p)
            if re.search(r"^(SECRET_KEY|DEBUG|REST_FRAMEWORK|ALLOWED_HOSTS)\s*=", txt, re.M):
                out.append(p)
    return out


def audit_settings(paths: list[str], root: str, c: Collector, csp_elsewhere: bool = False) -> None:
    if not paths:
        return
    texts = {p: read(p) for p in paths}
    combined = "\n".join(texts.values())
    main = paths[0]
    mrel = os.path.relpath(main, root).replace("\\", "/")

    def line_of(pattern: str, p: Optional[str] = None) -> tuple[str, int, str]:
        for path, txt in ([(p, texts[p])] if p else texts.items()):
            for i, l in enumerate(txt.splitlines(), 1):
                if re.search(pattern, l):
                    return os.path.relpath(path, root).replace("\\", "/"), i, l
        return mrel, 1, ""

    def has(pattern: str, flags: int = 0) -> bool:
        return re.search(pattern, combined, flags) is not None

    def add(rule: str, pattern: Optional[str], detail: str = "", sev: Optional[str] = None) -> None:
        f, i, snip = line_of(pattern) if pattern else (mrel, 1, "")
        c.add(rule, f, i, detail, sev, snip)

    if re.search(r"^SECRET_KEY\s*=\s*(['\"])[^'\"]{4,}\1", combined, re.M):
        add("DJ001", r"^SECRET_KEY\s*=")
    if re.search(r"^DEBUG\s*=\s*True\b", combined, re.M) or \
       re.search(r"^DEBUG\s*=.*(?:,\s*|default\s*=\s*)['\"]?(?:True|true|1)['\"]?\s*\)", combined, re.M):
        add("DJ002", r"^DEBUG\s*=")
    if re.search(r"ALLOWED_HOSTS\s*=\s*\[[^\]]*['\"]\*['\"]", combined):
        add("DJ003", r"ALLOWED_HOSTS")
    if re.search(r"CORS_(ALLOW_ALL_ORIGINS|ORIGIN_ALLOW_ALL)\s*=\s*True", combined):
        add("DJ004", r"CORS_(ALLOW_ALL_ORIGINS|ORIGIN_ALLOW_ALL)")
    if has(r"CORS_ALLOW_CREDENTIALS\s*=\s*True") and has(r"CORS_ALLOWED_ORIGIN_REGEXES"):
        add("DJ005", r"CORS_ALLOWED_ORIGIN_REGEXES")
    if re.search(r"CSRF_TRUSTED_ORIGINS\s*=\s*\[[^\]]*\*", combined):
        add("DJ017", r"CSRF_TRUSTED_ORIGINS")
    if re.search(r"DEBUG_PROPAGATE_EXCEPTIONS\s*=\s*True", combined):
        add("DJ018", r"DEBUG_PROPAGATE_EXCEPTIONS")
    if re.search(r"SESSION_COOKIE_HTTPONLY\s*=\s*False|SESSION_COOKIE_SAMESITE\s*=\s*(['\"]None['\"]|False)|CSRF_COOKIE_SAMESITE\s*=\s*(['\"]None['\"]|False)", combined):
        add("DJ015", r"SESSION_COOKIE_HTTPONLY|SESSION_COOKIE_SAMESITE|CSRF_COOKIE_SAMESITE")
    if has(r"^SECURE_PROXY_SSL_HEADER\s*=|^\s+SECURE_PROXY_SSL_HEADER\s*=", re.M) and not has(r"TRUST_PROXY|trusted proxy|overwrites?", re.I):
        add("DJ016", r"SECURE_PROXY_SSL_HEADER")
    if re.search(r"sslmode['\"]?\s*[:=]\s*['\"](disable|allow|prefer)", combined):
        add("DJ013", r"sslmode")
    elif has(r"DATABASES") and not has(r"sslmode|DATABASE_URL|dj_database_url|ssl_require"):
        add("DJ013", r"DATABASES", "no sslmode configured", sev="LOW")

    # DRF block
    if not has(r"REST_FRAMEWORK\s*="):
        add("DRF001", None, "no REST_FRAMEWORK block at all")
    else:
        if not has(r"DEFAULT_PERMISSION_CLASSES"):
            add("DRF001", r"REST_FRAMEWORK", "DEFAULT_PERMISSION_CLASSES missing")
        elif re.search(r"DEFAULT_PERMISSION_CLASSES[^\]\)]*AllowAny", combined, re.S):
            add("DRF001", r"DEFAULT_PERMISSION_CLASSES", "set to AllowAny")
        if not has(r"DEFAULT_AUTHENTICATION_CLASSES"):
            add("DRF002", r"REST_FRAMEWORK")
        if not (has(r"DEFAULT_THROTTLE_CLASSES") and has(r"DEFAULT_THROTTLE_RATES")):
            add("DRF003", r"REST_FRAMEWORK")
        if not has(r"DEFAULT_PAGINATION_CLASS"):
            add("DRF004", r"REST_FRAMEWORK")
        if not has(r"DEFAULT_RENDERER_CLASSES"):
            add("DRF005", r"REST_FRAMEWORK", "DEFAULT_RENDERER_CLASSES not set")
        elif has(r"BrowsableAPIRenderer") and not has(r"BrowsableAPIRenderer[^\n]*\n?[^\n]*if\s+DEBUG|if\s+DEBUG[^\n]*Browsable|DEBUG\s*\n?\s*else"):
            add("DRF005", r"BrowsableAPIRenderer", "present without a DEBUG condition")
        if not has(r"EXCEPTION_HANDLER"):
            add("DRF006", r"REST_FRAMEWORK")
    if re.search(r"SERVE_PERMISSIONS['\"]?\s*:\s*\[?['\"]rest_framework.permissions.AllowAny", combined) and not has(r"SERVE_PERMISSIONS[^\n]*\n?[^\n]*if\s+DEBUG|if DEBUG\s*\n?\s*else"):
        add("DRF007", r"SERVE_PERMISSIONS")

    missing_https = [n for n in ("SECURE_SSL_REDIRECT", "SESSION_COOKIE_SECURE", "CSRF_COOKIE_SECURE") if not has(n)]
    if missing_https:
        add("DJ006", None, ", ".join(missing_https) + " not set")
    if not has(r"SECURE_HSTS_SECONDS"):
        add("DJ007", None)
    missing_hdr = [n for n in ("SECURE_CONTENT_TYPE_NOSNIFF", "X_FRAME_OPTIONS", "SECURE_REFERRER_POLICY") if not has(n)]
    if missing_hdr:
        add("DJ008", None, ", ".join(missing_hdr) + " not set")
    if not csp_elsewhere and not has(r"SECURE_CSP|CSP_|CONTENT_SECURITY_POLICY|csp\.middleware|django_csp"):
        add("DJ009", None)
    if not has(r"AUTH_PASSWORD_VALIDATORS"):
        add("DJ010", None)
    if not has(r"Argon2PasswordHasher"):
        add("DJ011", None)
    if not has(r"DATA_UPLOAD_MAX_MEMORY_SIZE|MAX_UPLOAD|FILE_UPLOAD_MAX_MEMORY_SIZE"):
        add("DJ012", None)
    if not has(r"\bLOGGING\s*=|import[^\n]*\bLOGGING\b"):
        add("DJ014", None)

    if has(r"SIMPLE_JWT"):
        m = re.search(r"ACCESS_TOKEN_LIFETIME['\"]?\s*:\s*timedelta\(([^)]*)\)", combined)
        if m:
            arg = m.group(1)
            minutes = sum(int(v) * mult for k, mult in (("minutes", 1), ("hours", 60), ("days", 1440))
                          for v in re.findall(k + r"\s*=\s*(\d+)", arg))
            if minutes > 30:
                add("JWT001", r"ACCESS_TOKEN_LIFETIME", f"{minutes} min")
        if not (has(r"ROTATE_REFRESH_TOKENS['\"]?\s*:\s*True") and has(r"BLACKLIST_AFTER_ROTATION['\"]?\s*:\s*True")):
            add("JWT002", r"SIMPLE_JWT")
        if re.search(r"['\"]ALGORITHM['\"]\s*:\s*['\"](none|None)['\"]", combined) or \
           re.search(r"['\"]SIGNING_KEY['\"]\s*:\s*['\"][^'\"]{4,}['\"]", combined):
            add("JWT003", r"ALGORITHM|SIGNING_KEY")


def audit_urls(root: str, excludes: list[str], c: Collector) -> None:
    for p in py_files(root, excludes):
        rel = os.path.relpath(p, root).replace("\\", "/")
        if is_test_path(rel) or not rel.endswith("urls.py"):
            continue
        for i, l in enumerate(read(p).splitlines(), 1):
            if re.search(r"path\(\s*['\"]admin/['\"]", l) and "ENABLE_DJANGO_ADMIN" not in l:
                src = read(p)
                if not re.search(r"if\s+.*(ADMIN|DEBUG)", src):
                    c.add("DJ019", rel, i, snippet=l)


# --------------------------------------------------------------------------------------------------
# 2. Source code: line rules
# --------------------------------------------------------------------------------------------------
LINE_RULES: list[tuple[re.Pattern[str], str, Optional[str]]] = [
    (re.compile(r"fields\s*=\s*['\"]__all__['\"]"), "SER003", None),
    (re.compile(r"^\s*exclude\s*=\s*[\(\[]"), "SER004", None),
    (re.compile(r"\.raw\("), "INJ002", None),
    (re.compile(r"\.extra\("), "INJ002", None),
    (re.compile(r"RawSQL\("), "INJ002", None),
    (re.compile(r"execute\(\s*(f['\"]|['\"][^'\"]*['\"]\s*(%|\.format\()|[A-Za-z_]+\s*\+)"), "INJ001", None),
    (re.compile(r"@csrf_exempt|csrf_exempt\("), "CSRF001", None),
    (re.compile(r"mark_safe\(|\|\s*safe\b"), "INJ006", None),
    (re.compile(r"(?<![\w.])eval\("), "INJ003", None),
    (re.compile(r"(?<![\w.])exec\("), "INJ003", None),
    (re.compile(r"pickle\.loads?\(|cPickle\.loads?\(|read_pickle\(|marshal\.loads?\("), "INJ004", None),
    (re.compile(r"yaml\.load\((?!.*Safe)"), "INJ004", None),
    (re.compile(r"shell\s*=\s*True|os\.system\(|os\.popen\("), "INJ005", None),
    (re.compile(r"verify\s*=\s*False"), "NET001", None),
    (re.compile(r"requests\.(get|post|put|delete|patch|head|request)\((?!.*timeout)"), "NET002", None),
    (re.compile(r"hashlib\.(md5|sha1)\("), "CRYPTO001", None),
    (re.compile(r"(?<![\w.])random\.(random|randint|choice|randrange|getrandbits)\("), "CRYPTO002", None),
    (re.compile(r"jwt\.decode\(.*verify_signature['\"]?\s*[:=]\s*False|jwt\.decode\([^)]*verify\s*=\s*False"), "CRYPTO003", None),
    (re.compile(r"(?<![\w.])open\(\s*(request|self\.request|kwargs|data)\b"), "PATH001", None),
    (re.compile(r"os\.path\.join\(.*(request\.|kwargs\[|validated_data)"), "PATH002", None),
    (re.compile(r"(default_storage|storage|\.save)\(.*\.(name|filename)\b.*\)|upload(ed)?_?(file)?\.name\b.*(join|open|save)"), "PATH002", "MEDIUM"),
    (re.compile(r"Response\(.*\bstr\((e|exc|err|error|ex)\)|Response\(.*traceback\.format_exc|JsonResponse\(.*\bstr\((e|exc|err|error|ex)\)"), "ERR001", None),
    (re.compile(r"except\s*:\s*$|except\s+Exception\s*:\s*pass"), "ERR002", None),
    (re.compile(r"(print|logger\.\w+|logging\.\w+|log\.\w+)\(.*(password|token|secret|authorization|api_key)", re.I), "LOG001", None),
    (re.compile(r"\*\*\s*(self\.)?request\.(data|POST|GET|query_params)\b"), "MASS001", None),
    (re.compile(r"\.(order_by|filter|exclude)\(\s*(\*\*)?\s*(self\.)?request\.(GET|query_params|data)"), "FILTER001", None),
    (re.compile(r"(ordering_fields|filterset_fields|filter_fields|search_fields)\s*=\s*['\"]__all__['\"]"), "FILTER001", None),
    (re.compile(r"pagination_class\s*=\s*None"), "PAG001", None),
    (re.compile(r"(requests|httpx)\.(get|post|put|request|head)\(\s*(request\.|self\.request|data\[|data\.get|validated_data|url\b|target)"), "SSRF001", None),
    (re.compile(r"urlopen\(\s*(request\.|url\b|validated_data|data\b)"), "SSRF001", None),
]

SECRET_RX = re.compile(r"(AKIA[0-9A-Z]{16}|sk_live_[0-9a-zA-Z]{16,}|-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----|"
                       r"xox[baprs]-[0-9A-Za-z-]{10,}|ghp_[0-9A-Za-z]{30,}|AIza[0-9A-Za-z_-]{35}|"
                       r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,})")
HARD_SECRET_RX = re.compile(r"^\s*[A-Z0-9_]*(PASSWORD|SECRET|API_KEY|TOKEN)[A-Z0-9_]*\s*=\s*['\"][^'\"\s]{8,}['\"]\s*$")

VIEW_BASES = re.compile(r"(APIView|ViewSet|GenericViewSet|GenericAPIView|ListAPIView|RetrieveAPIView|CreateAPIView|"
                        r"UpdateAPIView|DestroyAPIView|ListCreateAPIView|RetrieveUpdateAPIView|RetrieveUpdateDestroyAPIView|"
                        r"RetrieveDestroyAPIView|View)$")


def base_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call):
        return base_name(node.func)
    return ""


def class_attr(cls: ast.ClassDef, name: str) -> Optional[ast.Assign]:
    for n in cls.body:
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    return n
    return None


def seg(node: ast.AST, lines: list[str]) -> str:
    try:
        return "\n".join(lines[node.lineno - 1: node.end_lineno])  # type: ignore[attr-defined]
    except Exception:
        return ""


SENSITIVE_WRITE = r"is_staff|is_superuser|password|role|owner|owner_id|user|user_id|organization|permissions|groups|verified|is_verified"
HARD_FIELDS = {"is_staff", "is_superuser", "permissions", "groups", "password"}


def audit_python(path: str, rel: str, c: Collector) -> Optional[SyntaxError]:
    src = read(path)
    lines = src.splitlines()
    test = is_test_path(rel)
    skip_file = file_suppressions(lines)
    local = Collector()

    for i, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if SECRET_RX.search(line) and not test:
            local.add("SEC001", rel, i, snippet=line)
        if not test and HARD_SECRET_RX.match(line) and "os.environ" not in line and "getenv" not in line:
            local.add("SEC001", rel, i, "hardcoded credential assignment", sev="MEDIUM", snippet=line)
        if test:
            continue
        for rx, rule, sev in LINE_RULES:
            if rx.search(line):
                local.add(rule, rel, i, sev=sev, snippet=line)

    parse_error = None
    try:
        tree = ast.parse(src)
    except SyntaxError as error:
        parse_error = error
    else:
        if not test:
            audit_ast(tree, rel, lines, local)

    for f in local.items:
        if f.rule in skip_file or f.rule in suppressed_rules(lines, f.line - 1):
            c.suppressed += 1
            continue
        c.items.append(f)
    return parse_error


def effective_attr(cls: ast.ClassDef, name: str, classes: dict[str, ast.ClassDef], depth: int = 0) -> Optional[ast.Assign]:
    """Class attribute, resolved through base classes defined in the same module."""
    found = class_attr(cls, name)
    if found is not None or depth > 6:
        return found
    for b in cls.bases:
        parent = classes.get(base_name(b))
        if parent is not None and parent is not cls:
            found = effective_attr(parent, name, classes, depth + 1)
            if found is not None:
                return found
    return None


def audit_ast(tree: ast.AST, rel: str, lines: list[str], c: Collector) -> None:
    classes = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    # function-based views
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        decos = [base_name(d) for d in fn.decorator_list]
        if "api_view" in decos and "permission_classes" not in decos:
            c.add("AUTHZ010", rel, fn.lineno, fn.name, snippet=lines[fn.lineno - 1])

    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        bases = [base_name(b) for b in cls.bases]
        is_view = any(VIEW_BASES.search(b) for b in bases)
        is_serializer = any(b.endswith("Serializer") for b in bases)

        if is_view:
            audit_view(cls, bases, rel, lines, c, classes)
        if is_serializer:
            audit_serializer(cls, rel, lines, c)


def audit_view(cls: ast.ClassDef, bases: list[str], rel: str, lines: list[str], c: Collector, classes: dict[str, ast.ClassDef]) -> None:
    perm = effective_attr(cls, "permission_classes", classes)
    auth = effective_attr(cls, "authentication_classes", classes)
    perm_src = seg(perm, lines) if perm else ""
    public = "AllowAny" in perm_src or bool(re.search(r"=\s*(\[\s*\]|\(\s*\))", perm_src))
    empty_perm = bool(re.search(r"=\s*(\[\s*\]|\(\s*\))", perm_src))
    perm_names = set(re.findall(r"[A-Z]\w+", perm_src)) - {"IsAuthenticated", "AllowAny", "IsAuthenticatedOrReadOnly"}
    guarded = bool(perm_names) and not public
    is_base = any(b.startswith("_") for b in [cls.name]) or cls.name.startswith("_") or cls.name.startswith("Base")

    if perm is None and not is_base and not any("Mixin" in b or "Base" in b for b in bases):
        c.add("AUTHZ001", rel, cls.lineno, cls.name, snippet=lines[cls.lineno - 1])
    if empty_perm:
        c.add("AUTHZ008", rel, perm.lineno, cls.name, snippet=lines[perm.lineno - 1])  # type: ignore[union-attr]
    elif public:
        c.add("AUTHZ002", rel, perm.lineno, cls.name, snippet=lines[perm.lineno - 1])  # type: ignore[union-attr]
    if auth is not None and re.search(r"=\s*(\[\s*\]|\(\s*\))", seg(auth, lines)) and not public:
        c.add("AUTHZ009", rel, auth.lineno, cls.name, snippet=lines[auth.lineno - 1])

    has_get_throttles = any(isinstance(m, ast.FunctionDef) and m.name == "get_throttles" for m in cls.body)
    for fn in [n for n in cls.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        body = seg(fn, lines)
        if public and fn.name in ("post", "put", "patch", "delete", "create", "update", "destroy") and not has_get_throttles \
           and effective_attr(cls, "throttle_scope", classes) is None and effective_attr(cls, "throttle_classes", classes) is None            and not any(isinstance(m, ast.FunctionDef) and m.name == "get_throttles" for p in [classes.get(base_name(b)) for b in cls.bases] if p for m in p.body):
            c.add("AUTHZ003", rel, fn.lineno, f"{cls.name}.{fn.name}", snippet=lines[fn.lineno - 1])
        if fn.name == "get_object" and "check_object_permissions" not in body and "super().get_object" not in body:
            if re.search(r"kwargs|get_object_or_404|\.objects\.get\(|\bpk\b", body):
                c.add("AUTHZ004", rel, fn.lineno, cls.name, snippet=lines[fn.lineno - 1])
            else:
                c.add("AUTHZ012", rel, fn.lineno, cls.name, snippet=lines[fn.lineno - 1])
        if fn.name == "get_queryset" and not public:
            create_only = all(b in ("CreateAPIView", "GenericAPIView") or b.endswith("Mixin") for b in bases)
            if not create_only and re.search(r"\.objects\.all\(\)", body) and \
               not re.search(r"request\.user|self\.request|\.filter\(|\.exclude\(|for_user|visible|scoped|permission", body):
                c.add("AUTHZ005", rel, fn.lineno, cls.name, snippet=lines[fn.lineno - 1])
        if fn.name in ("post", "put", "patch", "delete", "create", "update", "destroy", "perform_create", "perform_update"):
            if re.search(r"request\.data\.get\(\s*['\"](is_staff|is_superuser|role|owner|user|user_id|owner_id|organization|status)['\"]", body):
                c.add("AUTHZ006", rel, fn.lineno, f"{cls.name}.{fn.name}", snippet=lines[fn.lineno - 1])
        decos = " ".join(seg(d, lines) for d in fn.decorator_list)
        if re.search(r"(^|\W)action\(", decos) and "permission_classes" not in decos and perm is None:
            c.add("AUTHZ007", rel, fn.lineno, f"{cls.name}.{fn.name}", snippet=lines[fn.lineno - 1])
        if not public and re.search(r"get_object_or_404\(\s*[A-Z]\w+\s*,|\b[A-Z]\w+\.objects\.get\([^)]*(pk|id|kwargs)", body):
            c.add("AUTHZ011", rel, fn.lineno, f"{cls.name}.{fn.name}", sev="LOW" if guarded else "MEDIUM", snippet=lines[fn.lineno - 1])


def audit_serializer(cls: ast.ClassDef, rel: str, lines: list[str], c: Collector) -> None:
    meta = next((n for n in cls.body if isinstance(n, ast.ClassDef) and n.name == "Meta"), None)
    cls_src = seg(cls, lines)
    if meta is not None and not re.search(r"List|Summary|Public|Read|Output|Brief", cls.name):
        fields = class_attr(meta, "fields")
        ro = class_attr(meta, "read_only_fields")
        if fields is not None:
            f_src = seg(fields, lines)
            risky = set(re.findall(r"['\"](" + SENSITIVE_WRITE + r")['\"]", f_src))
            ro_src = seg(ro, lines) if ro else ""
            all_read_only = bool(re.search(r"=\s*\(?\s*fields\b", ro_src))       # read_only_fields = fields
            unprotected = [r for r in risky
                           if not all_read_only
                           and r not in ro_src
                           and not re.search(r"\b" + r + r"\b[^\n]*(read_only|write_only)", cls_src)
                           and not (r == "password" and "write_only" in cls_src)]
            if unprotected:
                sev = "MEDIUM" if HARD_FIELDS & set(unprotected) else "LOW"
                c.add("SER001", rel, fields.lineno, f"{cls.name} {sorted(unprotected)}", sev=sev, snippet=lines[fields.lineno - 1])
    for n in cls.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and base_name(n.value.func) in ("PrimaryKeyRelatedField", "SlugRelatedField"):
            if re.search(r"queryset\s*=\s*\w+\.objects\.all\(\)", seg(n, lines)):
                sev = "LOW" if re.search(r"Admin|Console|Staff", cls.name) else "MEDIUM"
                c.add("SER002", rel, n.lineno, cls.name, sev=sev, snippet=lines[n.lineno - 1])


# --------------------------------------------------------------------------------------------------
# 3. Repository hygiene
# --------------------------------------------------------------------------------------------------
def git(args: list[str], cwd: str) -> Optional[subprocess.CompletedProcess]:
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None


def audit_repo(root: str, excludes: list[str], c: Collector) -> None:
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS - {".env"} and d != ".venv"]
        for f in fn:
            if f in (".env", ".env.production", ".env.local", ".env.prod"):
                full = os.path.join(dp, f)
                r = git(["ls-files", "--error-unmatch", full], dp)
                if r is not None and r.returncode == 0:
                    c.add("ENV001", os.path.relpath(full, root).replace("\\", "/"), 1)
    top = git(["rev-parse", "--show-toplevel"], root)
    if top is not None and top.returncode == 0:
        repo = top.stdout.strip()
        gi = os.path.join(repo, ".gitignore")
        if os.path.exists(gi) and not re.search(r"^\s*(/|\*\*/)?\.env(\*|\b)|^\*\.env", read(gi), re.M):
            c.add("ENV002", os.path.relpath(gi, root).replace("\\", "/"), 1)

    reqs = [f for f in ("requirements.txt", "requirements-dev.txt", "requirements/base.txt", "pyproject.toml", "Pipfile", "poetry.lock", "uv.lock") if os.path.exists(os.path.join(root, f))]
    if reqs:
        blob = " ".join(read(os.path.join(root, f)).lower() for f in reqs)
        if not re.search(r"pip-audit|safety|pip_audit", blob):
            c.add("DEP002", reqs[0], 1)
        req = os.path.join(root, "requirements.txt")
        if os.path.exists(req):
            loose = [l for l in read(req).splitlines() if l.strip() and not l.startswith(("#", "-")) and "==" not in l and "@" not in l]
            if loose:
                c.add("DEP001", "requirements.txt", 1, f"{len(loose)} unpinned, e.g. {loose[0].strip()}")


def run_deploy_check(root: str, settings: Optional[str], c: Collector) -> None:
    manage = os.path.join(root, "manage.py")
    if not os.path.exists(manage):
        print("--deploy skipped: manage.py not found", file=sys.stderr)
        return
    py = sys.executable
    for cand in (".venv/Scripts/python.exe", ".venv/bin/python", "venv/Scripts/python.exe", "venv/bin/python"):
        full = os.path.join(root, cand)
        if os.path.exists(full):
            py = full
            break
    cmd = [py, manage, "check", "--deploy", "--fail-level", "WARNING"]
    if settings:
        cmd += ["--settings", settings]
    proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
    out = (proc.stdout + proc.stderr).strip()
    if proc.returncode != 0:
        warns = [l for l in out.splitlines() if re.search(r"security\.[WE]\d+", l)]
        detail = "; ".join(w.split(")")[0].split("(")[-1] for w in warns) or out[-300:]
        c.add("DEPLOY001", "manage.py", 1, detail[:400])
    else:
        print("check --deploy: OK")


# --------------------------------------------------------------------------------------------------
# Health score
# --------------------------------------------------------------------------------------------------
POINTS = {"HIGH": 10, "MEDIUM": 4, "LOW": 1, "INFO": 0}
DUPLICATE_CAP = 3          # one noisy rule cannot zero the score: a rule costs at most POINTS x 3
CATEGORIES = [             # (name, rule id prefixes) - first match wins, so DEPLOY must precede DEP
    ("Access control and data exposure", ("AUTHZ", "SER", "MASS", "FILTER")),
    ("Configuration and transport", ("DJ", "DRF", "JWT", "DEPLOY", "PAG")),
    ("Injection and unsafe code", ("INJ", "SSRF", "NET", "CSRF", "CRYPTO", "PATH", "ERR", "LOG")),
    ("Secrets and supply chain", ("SEC", "ENV", "DEP")),
]


def category_of(rule: str) -> str:
    for name, prefixes in CATEGORIES:
        if rule.startswith(prefixes):
            return name
    return "Other"


def grade(score: int) -> str:
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F"


def compute_score(findings: list[Finding]) -> dict:
    """100 minus severity points per rule (capped at DUPLICATE_CAP findings per rule), overall and per category. Floor 0."""
    per_rule: dict[str, list[Finding]] = {}
    for f in findings:
        per_rule.setdefault(f.rule, []).append(f)
    deductions: dict[str, int] = {name: 0 for name, _ in CATEGORIES}
    for rule, items in per_rule.items():
        cost = sum(sorted((POINTS[f.severity] for f in items), reverse=True)[:DUPLICATE_CAP])
        cat = category_of(rule)
        deductions[cat] = deductions.get(cat, 0) + cost
    overall = max(0, 100 - sum(deductions.values()))
    cats = {name: {"score": max(0, 100 - d), "grade": grade(max(0, 100 - d))} for name, d in deductions.items()}
    return {"overall": overall, "grade": grade(overall), "categories": cats,
            "method": f"100 - severity points (HIGH {POINTS['HIGH']}, MEDIUM {POINTS['MEDIUM']}, LOW {POINTS['LOW']}), max {DUPLICATE_CAP} findings counted per rule"}


# --------------------------------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------------------------------
def sarif(findings: list[Finding], score: Optional[dict] = None) -> dict:
    level = {"HIGH": "error", "MEDIUM": "warning", "LOW": "note", "INFO": "note"}
    used = sorted({f.rule for f in findings})
    return {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [{
            "tool": {"driver": {
                "name": "drf-security-audit", "version": VERSION,
                "informationUri": "https://github.com/BrainCoder3/drf-secure-skills",
                "rules": [{"id": r, "name": RULES[r][1], "shortDescription": {"text": RULES[r][1]},
                           "help": {"text": RULES[r][4]},
                           "properties": {"tags": [RULES[r][2], "OWASP-" + RULES[r][3]]}} for r in used],
            }},
            "results": [{
                "ruleId": f.rule, "level": level[f.severity], "message": {"text": f.message},
                "partialFingerprints": {"primaryLocationLineHash": f.fingerprint},
                "locations": [{"physicalLocation": {"artifactLocation": {"uri": f.file.replace("\\", "/")},
                                                   "region": {"startLine": max(f.line, 1)}}}],
            } for f in findings],
            "properties": {"healthScore": score} if score else {},
        }],
    }


def explain(rule: str) -> int:
    r = RULES.get(rule.upper())
    if not r:
        print(f"unknown rule {rule}", file=sys.stderr)
        return 2
    print(f"{rule.upper()}  [{r[0]}]  {r[1]}\n  CWE: {r[2]}   OWASP API 2023: {r[3]}\n  Fix: {r[4]}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Static security audit for Django REST Framework projects.",
                                 epilog="Heuristic scanner: confirm every finding by reading the code.")
    ap.add_argument("root", nargs="?", help="project directory (contains manage.py)")
    ap.add_argument("--format", choices=["text", "json", "sarif"], default="text")
    ap.add_argument("--output", help="write the report to a file instead of stdout")
    ap.add_argument("--min-severity", default="LOW", choices=list(SEV), help="hide findings below this level (default LOW)")
    ap.add_argument("--fail-on", default="HIGH", choices=list(SEV), help="exit 1 if a finding is at/above this level (default HIGH)")
    ap.add_argument("--min-score", type=int, default=0, metavar="N", help="exit 1 if the health score (0-100) is below N (CI gate)")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="path glob to skip (repeatable)")
    ap.add_argument("--baseline", help="JSON file of accepted findings (see --write-baseline)")
    ap.add_argument("--write-baseline", help="write current findings as the accepted baseline and exit 0")
    ap.add_argument("--verbose", action="store_true", help="also list every intentionally public (AllowAny) view")
    ap.add_argument("--deploy", action="store_true", help="also run manage.py check --deploy")
    ap.add_argument("--settings", help="settings module for --deploy (e.g. config.settings)")
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--explain", metavar="RULE")
    ap.add_argument("--version", action="version", version=VERSION)
    a = ap.parse_args(argv)

    if a.list_rules:
        for rid, r in sorted(RULES.items()):
            print(f"{rid:10} {r[0]:7} {r[2]:8} API:{r[3]:10} {r[1]}")
        return 0
    if a.explain:
        return explain(a.explain)
    if not a.root:
        ap.print_usage(sys.stderr)
        return 2
    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        print(f"not a directory: {root}", file=sys.stderr)
        return 2

    c = Collector()
    settings_files = find_settings(root, a.exclude)
    csp_elsewhere = False
    for p in py_files(root, a.exclude):            # a CSP header set by a middleware/proxy module counts
        if not is_test_path(os.path.relpath(p, root)) and "Content-Security-Policy" in read(p):
            csp_elsewhere = True
            break
    audit_settings(settings_files, root, c, csp_elsewhere)
    audit_urls(root, a.exclude, c)
    n_files = 0
    scan_errors = []
    for p in py_files(root, a.exclude):
        rel = os.path.relpath(p, root).replace("\\", "/")
        error = audit_python(p, rel, c)
        if error is None:
            n_files += 1
        else:
            scan_errors.append({"file": rel, "line": error.lineno, "message": error.msg})
    if n_files == 0 and not scan_errors:
        scan_errors.append({"file": None, "line": None, "message": "No Python files found to scan."})
    audit_repo(root, a.exclude, c)
    if a.deploy:
        run_deploy_check(root, a.settings, c)

    seen: set[tuple[str, str, int]] = set()
    items: list[Finding] = []
    for f in c.items:
        k = (f.rule, f.file, f.line)
        if k not in seen:
            seen.add(k)
            items.append(f)

    if a.write_baseline and not scan_errors:
        with open(a.write_baseline, "w", encoding="utf-8") as fh:
            json.dump(sorted({f.fingerprint for f in items}), fh, indent=2)
        print(f"baseline written: {len(items)} findings accepted -> {a.write_baseline}")
        return 0
    baselined = 0
    if a.baseline and os.path.exists(a.baseline):
        with open(a.baseline, encoding="utf-8") as fh:
            accepted = set(json.load(fh))
        kept = [f for f in items if f.fingerprint not in accepted]
        baselined = len(items) - len(kept)
        items = kept

    # Compute the score before display filters, and only for a complete scan.
    score = None if scan_errors else compute_score(items)
    public_views = [f for f in items if f.rule == "AUTHZ002"]
    if not a.verbose:
        items = [f for f in items if f.rule != "AUTHZ002"]
    items = [f for f in items if SEV[f.severity] >= SEV[a.min_severity]]
    items.sort(key=lambda f: (-SEV[f.severity], f.file, f.line))

    if a.format == "json":
        text = json.dumps({"version": VERSION, "files_scanned": n_files, "score": score,
                           "scan_errors": scan_errors,
                           "findings": [dict(asdict(f), fingerprint=f.fingerprint) for f in items]}, indent=2)
    elif a.format == "sarif":
        report = sarif(items, score)
        report["runs"][0]["properties"]["scanErrors"] = scan_errors
        text = json.dumps(report, indent=2)
    else:
        out = []
        for f in items:
            out.append(f"[{f.severity}] {f.rule}  {f.file}:{f.line}\n    {f.message}")
        counts = {s: sum(1 for f in items if f.severity == s) for s in ("HIGH", "MEDIUM", "LOW", "INFO")}
        out.append("")
        if not a.verbose:
            out.append(f"Public (AllowAny) views: {len(public_views)} (use --verbose to list; each must be intentional, throttled, minimal output)")
        if a.deploy is False:
            out.append("Tip: add --deploy (with production settings) to also run Django's own deployment checks.")
        out.append(f"Scanned {n_files} files. Suppressed inline: {c.suppressed}. Baselined: {baselined}.")
        out.append(f"Summary: HIGH={counts['HIGH']} MEDIUM={counts['MEDIUM']} LOW={counts['LOW']} INFO={counts['INFO']}")
        if score is None:
            out.append("Health score unavailable: incomplete scan.")
            for error in scan_errors:
                location = f"{error['file']}:{error['line']}: " if error["file"] else ""
                out.append(f"Scan error: {location}{error['message']}")
        else:
            out.append(f"Health score: {score['overall']}/100 (grade {score['grade']})")
            for name, cat in score["categories"].items():
                out.append(f"  {name:36} {cat['score']:>3}/100  {cat['grade']}")
            out.append("  (static-scan score: it measures what the scanner can see, it is not a security guarantee)")
        out.append("Heuristic scan only: confirm each finding by reading the code, then walk references/checklist.md and run the red-team phase.")
        text = "\n".join(out)

    if a.output:
        with open(a.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    else:
        print(text)
    if scan_errors:
        return 1
    below_min = a.min_score and score["overall"] < a.min_score
    return 1 if (below_min or any(SEV[f.severity] >= SEV[a.fail_on] for f in items)) else 0


if __name__ == "__main__":
    sys.exit(main())
