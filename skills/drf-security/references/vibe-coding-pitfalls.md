# Vibe-coding pitfalls (what AI assistants and rushed humans get wrong in DRF)

Read once per session. Each item: the failure, why it happens, the rule. The scanner (`audit.py`) catches many of these.

| # | Pitfall | Why it happens | Rule |
|---|---------|----------------|------|
| 1 | `permission_classes = [AllowAny]` to "make the 401 go away" | Blocked on auth while building the frontend | Fix the credential/cookie/CSRF flow. `AllowAny` needs a written justification + throttle |
| 2 | `permission_classes = []` | Looks like "no extra restriction" | An empty list means **no check**. Treat as a HIGH finding |
| 3 | `queryset = Model.objects.all()` on an authenticated view | Works in the demo with one user | Scope in `get_queryset()`; test with a second user |
| 4 | `fields = "__all__"` | Shortest serializer | Explicit fields; read-only for privileged ones |
| 5 | `ModelViewSet` for everything | Free CRUD | Expose only the verbs needed (`http_method_names`, read-only viewsets, one API per operation) |
| 6 | Trusting ids/roles/tenant from the request body | Frontend already sends them | Derive from `request.user`; ignore client values |
| 7 | `CORS_ALLOW_ALL_ORIGINS = True` / `CORS_ALLOW_CREDENTIALS` with regex | Browser console shows a CORS error | Add the exact origin; understand preflight |
| 8 | `DEBUG = True` / `ALLOWED_HOSTS = ["*"]` committed | Local convenience leaks to deploy | Env-driven, default off, fail-fast on missing config |
| 9 | Secrets in code, `.env` committed, keys pasted in chat/issues | Copy-paste workflow | `.env` ignored, `gitleaks` pre-commit, rotate on exposure |
| 10 | Hallucinated or typosquatted packages (`pip install djang-rest-jwt-pro`) | The model invents plausible names | Verify the exact name on PyPI (maintainer, history, downloads) before adding; pin versions |
| 11 | `csrf_exempt` on a view because POST returned 403 | CSRF error is confusing | Fix the CSRF flow; exempt only signed webhooks (and verify the signature) |
| 12 | `except Exception: pass` / returning `str(e)` | "Make it not crash" | Catch specific errors, log server-side, return a generic body |
| 13 | Disabling or deleting a failing security test | Green CI pressure | The test is right until proven wrong; fix the code |
| 14 | JWT in `localStorage`, long-lived access tokens, no rotation | Tutorials | HttpOnly cookie or short token + rotation + CSRF defence |
| 15 | Login endpoint without throttling, distinct "user not found" message | Not part of the happy path | Per-IP + per-account throttle, generic message |
| 16 | Raw SQL via f-strings, `.extra()`, `eval` for dynamic filters | Dynamic filtering shortcuts | ORM + whitelisted filter fields |
| 17 | `requests.get(user_url)` (SSRF) / no `timeout` | Link preview/webhook features | Allowlist + private-IP block + no redirects + timeout |
| 18 | File upload using the client filename and `Content-Type` | Easiest implementation | Random names, content validation, size caps, private storage |
| 19 | Pagination off (`pagination_class = None`) "for the frontend" | Frontend wants everything | Paginate; cap `max_page_size`; for short lists read as one array use `BoundedListPagination` (assets/pagination.py), never `pagination_class = None` |
| 20 | Same serializer for public and admin | Reuse | Separate serializers; assert forbidden keys in tests |
| 21 | Swagger/OpenAPI public in production | Left on after the demo | Admin-only or off outside DEBUG |
| 22 | Print/log of request bodies, tokens, passwords while debugging | Debug leftovers | Structured logging with a redaction filter; grep before commit |
| 23 | "Fixing" an IDOR by hiding the id in the UI | Frontend-first thinking | Authorise on the server for every request |
| 24 | Copying a snippet using deprecated or removed settings (`SECURE_BROWSER_XSS_FILTER`) | Stale training data | Check the Django/DRF version docs for every setting |
| 25 | Pinning nothing, never updating | Fear of breakage | Pin + `pip-audit` in CI + scheduled updates |

## Guardrails for the assistant
- Before adding a dependency: state the exact package name and why; check it exists and is the intended one.
- Before weakening any security setting: stop, find the root cause, tell the user what the blocker really is.
- After any change to auth/permissions/serializers: run `audit.py` and the security tests.
- Never paste secrets, tokens, personal data or private source into an external service, issue, or search query.
- When unsure whether an endpoint should be public: it is private until the user decides.
