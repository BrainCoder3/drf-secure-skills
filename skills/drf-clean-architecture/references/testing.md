# Testing strategy for DRF backends

## Pyramid
| Level | What | How | Speed |
|-------|------|-----|-------|
| Unit | Pure logic: validators, helpers, model `clean()`/properties | `SimpleTestCase`, no DB | ms |
| Service/selector | Business rules and scoping (the heart of the app) | `TestCase` with factories; hit the real test DB | fast |
| API | Permissions, status codes, payload shape, throttle scopes, serializer fields | `APIClient`; `force_authenticate` for identity | fast |
| Security | Anonymous sweep, isolation A/B, mass assignment, error leakage, headers | `drf-pentest/assets/test_api_security.py` | fast |
| Integration/E2E | A few critical flows across components | staging-like env | slow |

## Rules
- Test **services and selectors thoroughly**; API tests check the HTTP contract (and that the API calls the service), not every branch again.
- Do not mock the database; mock only what leaves the process (email, payment provider, Celery `.delay`, third-party HTTP).
- Build data with `factory_boy` (or `Model.objects.create`); one factory module per app; no shared mutable fixtures.
- Name tests after behaviour: `test_user_cannot_read_other_organizations_invoice`. Files `test_<thing>.py`, classes `<Thing>Tests`.
- Every bug fix and every security finding gets a regression test that **fails before the fix**.
- Control time and randomness (`freezegun`, `time-machine`, fixed seeds); no sleeps.
- Query budgets: `with self.assertNumQueries(n):` on list endpoints.
- Tests must not need the network or real secrets; CI sets throwaway env vars.

## Security tests every project needs (map to `drf-security` checklist TS-*)
1. Anonymous sweep over the OpenAPI schema (TS-01).
2. Isolation matrix: for each tenant-owned resource, A cannot get/patch/delete/list B's objects (TS-02).
3. Mass-assignment: privileged fields ignored on create and update (TS-03).
4. Throttling: login/register/public forms return 429 past the limit (TS-04).
5. Limits: oversized body/upload/page size rejected; malformed JSON is 4xx (TS-05).
6. Output contract: public serializers never contain forbidden keys (TS-06).

## Example: isolation test with `APIClient`
```python
class InvoiceIsolationTests(TestCase):
    def setUp(self):
        self.a, self.b = UserFactory(), UserFactory()
        self.invoice_b = InvoiceFactory(organization=self.b.organization)
        self.client = APIClient(); self.client.force_authenticate(self.a)

    def test_a_cannot_read_update_delete_b_invoice(self):
        url = reverse("invoice-detail", args=[self.invoice_b.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {"note": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_list_excludes_other_organizations(self):
        ids = [i["id"] for i in self.client.get(reverse("invoice-list")).json()["results"]]
        self.assertNotIn(self.invoice_b.pk, ids)
```

## CSRF with cookie auth
```python
client = APIClient(enforce_csrf_checks=True)       # default test client skips CSRF; this one does not
client.cookies["access_token"] = token
self.assertEqual(client.post("/api/items/", {}, format="json").status_code, 403)   # no CSRF token -> must fail
```

## CI
Run the full suite + `check --deploy` + `pip-audit` + `bandit` + the audit on every PR; a weekly scheduled run catches new CVEs.
