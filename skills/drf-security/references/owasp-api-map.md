# OWASP API Security Top 10 (2023) mapped to DRF

Official list: https://owasp.org/API-Security/editions/2023/en/0x11-t10/ . For each risk: what it looks like in DRF,
where to look, which rules/checklist items cover it, and how the red team proves it.

| Risk | In DRF it looks like | Static rules | Checklist | Red-team proof (drf-pentest) |
|------|----------------------|--------------|-----------|------------------------------|
| **API1 Broken Object Level Authorization** | `Model.objects.all()` in an authenticated view; `get_object()` override; FK ids accepted on create | AUTHZ004/005/011, SER002 | AC-02..AC-07 | Two users: A's object ids requested as B and anonymous (probe `idor`; `ObjectLevelAuthorization` in Schemathesis) |
| **API2 Broken Authentication** | long tokens, no rotation, cookie-JWT without CSRF, no login throttling, user enumeration | JWT001-003, DJ010/011/015, AUTHZ009 | AU-01..AU-12 | Brute-force burst, token tampering (`alg:none`, expired, wrong audience), reset-token reuse |
| **API3 Broken Object Property Level Authorization** | `fields="__all__"`, writable `is_staff`/`role`/`owner`, response with hashes | SER001/003/004, MASS001, AUTHZ006 | DX-01..DX-08 | POST/PATCH with extra privileged fields; assert forbidden keys in responses (`sensitive-key`) |
| **API4 Unrestricted Resource Consumption** | no pagination/throttle, huge `page_size`, unbounded uploads, N+1, expensive exports | DRF003/004, PAG001, DJ012, NET002, AUTHZ003 | RS-01..RS-07 | `?page_size=100000`, oversized bodies, bursts hitting 429 |
| **API5 Broken Function Level Authorization** | default `AllowAny`, `permission_classes=[]`, admin/console views protected only by `IsAuthenticated`, unprotected `@action` | DRF001, AUTHZ001/002/007/008/010 | AC-01, AC-08..AC-10 | Anonymous sweep; low-privilege user calls admin endpoints; method tampering (`--unsafe`) |
| **API6 Unrestricted Access to Sensitive Business Flows** | signup/booking/coupon/invite abusable by scripts | AUTHZ003 | RS-06, RS-07, AC-14 | Scripted repetition of the flow; check quotas, verification, idempotency |
| **API7 Server Side Request Forgery** | link preview, webhook URL, image fetch from user URL | SSRF001, NET001/002 | NET-01..NET-05 | URL pointing to `127.0.0.1`, `169.254.169.254`, redirect chains, DNS rebinding hostnames |
| **API8 Security Misconfiguration** | `DEBUG`, wildcard hosts/CORS, missing headers/HTTPS, public schema, verbose errors | DJ001-019, DRF005-007, INJ*, ERR001 | CFG-*, TR-*, IN-* | Headers/CORS/host-header/error-leak probes; `check --deploy` |
| **API9 Improper Inventory Management** | old versions, debug routes, undocumented endpoints, staging exposed | DJ019, DRF007 | SC-03 | Compare OpenAPI schema vs URL conf vs probe sweep |
| **API10 Unsafe Consumption of APIs** | trusting provider/webhook data, no TLS verification, no timeouts | NET001/002, CSRF001 | NET-03, NET-04 | Forged webhook without/with bad signature, replayed timestamp |

Cross-cutting: logging/monitoring (LG-*) is how you notice the above in production; supply chain (SC-*) is how new flaws arrive.
CWE anchors used by the rules: CWE-639 (IDOR), CWE-915 (mass assignment), CWE-862/306 (missing authz/authn), CWE-770 (resources),
CWE-918 (SSRF), CWE-89 (SQLi), CWE-209 (error leakage), CWE-798 (hardcoded credentials), CWE-352 (CSRF).
