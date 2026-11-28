# Hardened settings (Django 5.2 / DRF 3.17+; Django 6 differences noted)

Drop-in version: `assets/security_settings.py`. Principle: **safe default, explicit opt-in to unsafe**. One settings module,
behaviour driven by environment variables, no copies that drift.

## Identity and hosts
```python
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"            # default OFF
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]                             # KeyError = fail fast
ALLOWED_HOSTS = [h.strip() for h in os.environ["DJANGO_ALLOWED_HOSTS"].split(",") if h.strip()]
# Rotation: SECRET_KEY_FALLBACKS = [old_key]  (remove old keys promptly). Generate: django.core.management.utils.get_random_secret_key()
```
Never read `request.META["HTTP_HOST"]` (bypasses validation); use `request.get_host()`. `USE_X_FORWARDED_HOST` only if a trusted proxy sets it.

## Transport (Django system checks W004, W008, W012, W016, W018, W020...)
```python
SECURE_SSL_REDIRECT = not DEBUG          # or redirect at the proxy (301); then silence W008 knowingly
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = not DEBUG
SECURE_HSTS_SECONDS = 0 if DEBUG else int(os.getenv("SECURE_HSTS_SECONDS", "3600"))  # ramp 3600 -> 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = False   # opt in only if EVERY subdomain is HTTPS (W005)
SECURE_HSTS_PRELOAD = False              # opt in only deliberately; hard to undo (W021)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if os.getenv("TRUST_PROXY_SSL_HEADER") == "true" else None
```
`SECURE_PROXY_SSL_HEADER` is safe only when the proxy **overwrites** the header; otherwise a client can forge "HTTPS".

## Headers
```python
SECURE_CONTENT_TYPE_NOSNIFF = True                  # W006
X_FRAME_OPTIONS = "DENY"                            # W019 (XFrameOptionsMiddleware after SecurityMiddleware)
SECURE_REFERRER_POLICY = "same-origin"              # W022; NOT "no-referrer": it breaks CSRF checks over HTTPS
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"   # default
```
**CSP.** Django 6.0+: add `django.middleware.csp.ContentSecurityPolicyMiddleware`, set `SECURE_CSP` (enforced) and/or
`SECURE_CSP_REPORT_ONLY`; use `django.utils.csp.CSP` constants (`CSP.SELF`, `CSP.NONCE`); do not cache pages containing
nonces. Django 5.x: `django-csp` or set the header at the proxy. A pure JSON API can use `default-src 'none'; frame-ancestors 'none'`.

## Cookies and CSRF
```python
SESSION_COOKIE_HTTPONLY = True          # default True; keep (W013-W015)
SESSION_COOKIE_SAMESITE = "Lax"         # "Strict" if the UX allows
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_TRUSTED_ORIGINS = ["https://app.example.com"]   # exact origins WITH scheme
```
Cookie-based API auth (JWT in cookie, SessionAuthentication) **must** enforce CSRF on unsafe methods. DRF's `SessionAuthentication`
does; a custom cookie-JWT class must call Django's CSRF check itself (see `references/patterns.md`). `__Host-` cookie names
(Secure, Path=/, no Domain) are a good hardening step where JS does not read them.

## CORS (django-cors-headers)
```python
CORS_ALLOWED_ORIGINS = ["https://app.example.com"]  # never CORS_ALLOW_ALL_ORIGINS, never "null"
CORS_ALLOW_CREDENTIALS = True                        # only with the explicit list above; never with a wildcard
```
Put `CorsMiddleware` before `CommonMiddleware`. Regexes (`CORS_ALLOWED_ORIGIN_REGEXES`) must be anchored and unable to match attacker domains.

## Request limits
```python
DATA_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024       # request body (non-file); default 2.5 MB
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000
DATA_UPLOAD_MAX_NUMBER_FILES = 20
FILE_UPLOAD_MAX_MEMORY_SIZE = 2 * 1024 * 1024
```
Also enforce size at the proxy (e.g. `client_max_body_size`) and per-field in validators.

## Passwords
```python
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",   # pip install "django[argon2]"
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",   # keep old hashers so existing users upgrade at next login
]
AUTH_PASSWORD_VALIDATORS = [  # all four; validators run in forms/serializers/management commands, NOT in create_user()
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
```
OWASP minimums for Argon2id: m=19456 KiB, t=2, p=1 (or a stronger equivalent). Django does not throttle logins: add throttling (DRF scoped + per-account) or `django-axes`.

## DRF block
```python
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["<your cookie/bearer class>"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],   # add Browsable only if DEBUG
    "DEFAULT_PAGINATION_CLASS": "config.pagination.SafePageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": ["config.throttles.TrustedProxyScopedRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "60/min", "user": "600/min", "auth_login": "10/min", "auth_register": "5/hour"},
    "EXCEPTION_HANDLER": "config.exceptions.safe_exception_handler",
    "NUM_PROXIES": 1,       # number of trusted proxies in front; 0 = ignore X-Forwarded-For
}
```
Throttling caveats (DRF docs): not a security control against brute force/DoS; built-in throttles use non-atomic cache
operations; `LocMemCache` is per process (use a shared cache); clients can spoof `X-Forwarded-For` unless `NUM_PROXIES` is correct.
`DEFAULT_PERMISSION_CLASSES` is **ignored** on a view that sets its own `permission_classes`.

## JWT (SimpleJWT)
```python
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True, "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",           # or RS256/EdDSA with a key pair
    "SIGNING_KEY": SECRET_KEY,      # prefer a dedicated JWT key from env
    "AUDIENCE": "api.example.com", "ISSUER": "example.com",
    "UPDATE_LAST_LOGIN": False,
}
```
Add `rest_framework_simplejwt.token_blacklist` to `INSTALLED_APPS` and migrate; call blacklist on logout.

## Database, cache, email
- `OPTIONS: {"sslmode": "require"}` (or `verify-full` with a CA). App role = least privilege; migrations run with a separate role.
- Shared cache with auth restricted to app servers. Never expose Redis/Memcached publicly.
- `ADMINS` for 500 emails only if you accept tracebacks by email (prefer Sentry with scrubbing). `EMAIL_TIMEOUT` set so SMTP cannot hang workers.

## Files and static
`STATIC_ROOT` + `collectstatic`; serve static/media from the web server/CDN with the same security headers; treat `MEDIA_ROOT`
as untrusted (never executed/interpreted); user content ideally on a separate registrable domain.

## Verify
```powershell
$env:DJANGO_SETTINGS_MODULE="config.settings"; $env:DJANGO_DEBUG="false"   # + all production env vars
python manage.py check --deploy --fail-level WARNING
```
`SILENCED_SYSTEM_CHECKS` only for checks you have consciously handled elsewhere (e.g. W008 when the load balancer redirects), each with a comment.
