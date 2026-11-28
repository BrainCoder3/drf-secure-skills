# Layout and conventions

Adapt to the existing project; introduce gradually. Based on the HackSoft Django Styleguide and cookiecutter-django layouts.

## Project layout
```
backend/
  manage.py
  config/                       # project config only
    settings.py                 # one module, env-driven (or settings/ package: base + integrations)
    urls.py  wsgi.py  asgi.py
    exceptions.py  throttles.py  pagination.py  request_id.py  logging_config.py   # central DRF/Django plumbing
  core/                         # shared, framework-level code reused by every app
    permissions.py  models.py (BaseModel: created_at, updated_at)  exceptions.py (ApplicationError tree)
    selectors.py (shared scoping helpers)  testing/ (factories base, API client helpers)
  apps/
    invoices/
      models.py                 # data + constraints
      selectors.py              # reads (scoped, optimised)
      services.py               # writes + business rules   (split into services/ package when it grows)
      apis.py                   # thin APIView/GenericAPIView classes, nested Input/Output serializers
      urls.py                   # one URL per API, grouped in a urlpatterns list
      filters.py                # FilterSet/FilterSerializer for list APIs
      tasks.py                  # thin Celery/RQ wrappers
      admin.py
      tests/
        factories.py
        test_models.py  test_selectors.py  test_services.py  test_apis.py  test_security.py
.env.example  requirements.txt (pinned)  requirements-dev.txt  pyproject.toml (ruff/mypy/bandit)  .pre-commit-config.yaml
```

## Dependency direction
`apis -> services/selectors -> models`; `services -> selectors` allowed; **models never import apis/services**; `core` imports nothing from `apps`.
Cross-app calls go through the other app's service/selector (public functions), not its models' internals.

## Services
```python
@transaction.atomic
def invoice_create(*, organization: Organization, created_by: User, customer_id: int, lines: list[dict]) -> Invoice:
    customer = customer_get_for_organization(organization=organization, customer_id=customer_id)  # scoped read
    invoice = Invoice(organization=organization, created_by=created_by, customer=customer)
    invoice.full_clean()
    invoice.save()
    ...
    transaction.on_commit(lambda: invoice_send_notification.delay(invoice.pk))
    logger.info("invoice created id=%s org=%s by=%s", invoice.pk, organization.pk, created_by.pk)
    return invoice
```
Keyword-only args force clarity; return the object; raise domain exceptions; log decisions with ids.

## Selectors
```python
def invoice_list(*, user: User, filters: dict | None = None) -> QuerySet[Invoice]:
    qs = Invoice.objects.filter(organization=user.organization).select_related("customer")
    return InvoiceFilter(filters or {}, qs).qs
```

## APIs
```python
class InvoiceCreateApi(APIView):
    permission_classes = [IsAuthenticated, InGroup("billing")]

    class InputSerializer(serializers.Serializer):
        customer_id = serializers.IntegerField()
        lines = LineInputSerializer(many=True, max_length=200)

    class OutputSerializer(serializers.Serializer):
        id = serializers.IntegerField(); number = serializers.CharField(); total = serializers.DecimalField(max_digits=12, decimal_places=2)

    def post(self, request):
        data = self.InputSerializer(data=request.data); data.is_valid(raise_exception=True)
        invoice = invoice_create(organization=request.user.organization, created_by=request.user, **data.validated_data)
        return Response(self.OutputSerializer(invoice).data, status=201)
```

## Models
- Abstract `BaseModel` with `created_at` (indexed) / `updated_at`.
- `TextChoices` for statuses/roles; `CheckConstraint`/`UniqueConstraint` for invariants (Django validates them in `full_clean()` since 4.1).
- `@property` only for cheap derived values without relations; heavier ones become selectors.
- `on_delete` chosen deliberately (`PROTECT` for financial/audit records).

## Settings and config
- Single source of truth, env-driven; `DJANGO_`-prefixed variables; `.env.example` documents every variable; `.env` untracked.
- Integration flags (`USE_SENTRY`, `USE_S3`) default to off; when on, their settings are required (fail fast with a clear message).
- Twelve-Factor: config in env, logs to stdout, one-off admin tasks as management commands, stateless processes, dev/prod parity.

## Tooling
```toml
# pyproject.toml (excerpt)
[tool.ruff]
line-length = 100
select = ["E", "F", "I", "B", "UP", "S", "DJ", "N"]      # S = bandit-style, DJ = flake8-django
[tool.bandit]
exclude_dirs = ["tests"]
```
Pre-commit: ruff, gitleaks, bandit, the `drf-security` audit. CI: tests + `check --deploy` + `pip-audit`.

## Naming and style
Verbs for functions, nouns for classes; no abbreviations a newcomer cannot decode; booleans read as questions (`is_active`, `has_paid`);
one concept per module; docstrings state the contract (inputs, side effects, raised exceptions) not the implementation.
