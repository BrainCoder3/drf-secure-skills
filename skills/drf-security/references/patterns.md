# Secure DRF patterns (bad -> good)

All snippets are self-contained examples; adapt names to the project and read the surrounding code first.

## Scoped queryset + owner set server-side (BOLA/IDOR)
```python
# BAD: any authenticated user lists and edits every invoice
class InvoiceViewSet(ModelViewSet):
    queryset = Invoice.objects.all()
    serializer_class = InvoiceSerializer

# GOOD
class InvoiceViewSet(ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = InvoiceSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]      # no PUT/DELETE exposed

    def get_queryset(self):
        return invoice_visible_to(self.request.user)                     # selector: single place to audit

    def perform_create(self, serializer):
        serializer.save(organization=self.request.user.organization, created_by=self.request.user)
```

## Object permission (and the places it does NOT run)
```python
class IsOwner(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.owner_id == request.user.id

# Runs only inside get_object()/check_object_permissions(). NOT on list, NOT on create.
def get_object(self):
    obj = get_object_or_404(self.get_queryset(), pk=self.kwargs["pk"])
    self.check_object_permissions(self.request, obj)
    return obj
```

## Serializer without mass assignment
```python
# BAD
class UserSerializer(ModelSerializer):
    class Meta: model = User; fields = "__all__"

# GOOD: input and output are separate, privileged fields are not writable
class ProfileInputSerializer(Serializer):
    display_name = CharField(max_length=80, allow_blank=False)
    bio = CharField(max_length=500, allow_blank=True, required=False)

class ProfileOutputSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "display_name", "bio"]
        read_only_fields = fields
```
`read_only_fields` is ignored for fields you declare explicitly: use `read_only=True` on the declared field.

## Related field scoped to the caller (create/update IDOR)
```python
class ProjectInputSerializer(Serializer):
    folder = PrimaryKeyRelatedField(queryset=Folder.objects.none())
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        request = self.context["request"]
        self.fields["folder"].queryset = Folder.objects.filter(owner=request.user)
```

## Filter and ordering whitelist
```python
filter_backends = [DjangoFilterBackend, OrderingFilter]
filterset_fields = ["status", "created_at"]
ordering_fields = ["created_at", "title"]       # never "__all__"; never order_by(request.GET[...])
```

## Pagination with a cap
```python
class SafePageNumberPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
```

## Safe SQL
```python
Model.objects.raw("SELECT * FROM t WHERE name = %s", [name])   # parameters, never f-strings
cursor.execute("SELECT * FROM t WHERE id = %s", [pk])
```

## Cookie-JWT authentication with CSRF enforcement
```python
from rest_framework import exceptions
from rest_framework.authentication import CSRFCheck
from rest_framework_simplejwt.authentication import JWTAuthentication

class CookieJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        raw = request.COOKIES.get(settings.JWT_ACCESS_COOKIE_NAME)
        if raw is None:
            return None
        validated = self.get_validated_token(raw)
        user = self.get_user(validated)
        self.enforce_csrf(request)          # unsafe methods need a valid CSRF token (cookie auth is ambient)
        return user, validated

    def enforce_csrf(self, request):
        if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
            return
        check = CSRFCheck(lambda r: None)
        check.process_request(request)
        reason = check.process_view(request, None, (), {})
        if reason:
            raise exceptions.PermissionDenied(f"CSRF Failed: {reason}")
```
(Verify against your SimpleJWT version; DRF's own `SessionAuthentication.enforce_csrf` is the reference implementation.)

## Login: generic error, per-IP + per-account throttle
```python
class LoginView(TokenObtainPairView):
    throttle_classes = [TrustedProxyScopedRateThrottle, LoginAccountThrottle]
    throttle_scope = "auth_login"
# Always the same body/status whether the account exists or not.
# Password reset: always answer 200 "If the address exists, an email was sent."
```

## Webhook signature (constant-time, replay window)
```python
def verify(body: bytes, signature: str, timestamp: str, secret: bytes, tolerance: int = 300) -> bool:
    if abs(time.time() - int(timestamp)) > tolerance:
        return False
    expected = hmac.new(secret, timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
```

## SSRF guard (outline)
```python
def fetch_safely(url: str) -> bytes:
    parts = urlparse(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_FETCH_HOSTS:
        raise ValidationError("URL not allowed")
    infos = socket.getaddrinfo(parts.hostname, parts.port or 443, type=socket.SOCK_STREAM)
    for *_, sockaddr in infos:
        ip = ipaddress.ip_address(sockaddr[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValidationError("URL not allowed")
    # connect to the validated IP (keep Host/SNI) so DNS cannot change between check and use
    return requests.get(url, timeout=5, allow_redirects=False, stream=True).raw.read(1_000_000)
```
Allowlists beat deny-lists. Treat parser disagreement (`http://good.com\@evil.com`) as rejection. Normalise IPv4-mapped IPv6.

## Upload validation
```python
def validate_image(f):
    if f.size > 5 * 1024 * 1024:
        raise ValidationError("File too large")
    try:
        img = Image.open(f); img.verify(); f.seek(0)
    except Exception:
        raise ValidationError("Not a valid image")
    if img.format not in {"JPEG", "PNG", "WEBP"} or img.width * img.height > 40_000_000:
        raise ValidationError("Unsupported image")

def upload_to(instance, filename):                 # never the client's name or path
    return f"uploads/{uuid.uuid4().hex}.jpg"       # extension from the VALIDATED/re-encoded format
```

## Generic error handler
See `assets/exceptions.py`: DRF errors keep their status; anything else is logged with the trace and answered with
`{"detail": "Internal server error."}` plus the request id.

## Webhook-only csrf_exempt
```python
@csrf_exempt                      # signed webhook: authenticity comes from the HMAC, not a cookie
@api_view(["POST"]); @authentication_classes([]); @permission_classes([AllowAny]); @throttle_classes([WebhookThrottle])
def provider_webhook(request): ...   # verify signature FIRST, then validate payload with a serializer
```

## CI commands
```powershell
python manage.py check --deploy --fail-level WARNING
pip-audit -r requirements.txt
bandit -r apps config -x tests
semgrep scan --config p/django --config p/python --error
gitleaks dir -v .
python skills/drf-security/scripts/audit.py . --fail-on MEDIUM --format sarif --output audit.sarif
```
