"""Illustrative single-file feature showing the layering (split into models/selectors/services/apis modules in a real app).

Feature: an organization's staff create and list invoices. Shows: scoping in a selector, business rules + transaction in a
service, a thin API with explicit input/output serializers, central permissions, domain exceptions, and an isolation test.
This file is an example to copy patterns from; it is not meant to be imported as-is.
"""
import logging

from django.db import models, transaction
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------- models (data + constraints only)
class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft"
        SENT = "sent"
        PAID = "paid"

    organization = models.ForeignKey("orgs.Organization", on_delete=models.PROTECT, related_name="invoices")
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT, related_name="+")
    number = models.CharField(max_length=32)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["organization", "number"], name="invoice_number_unique_per_org"),
            # Django >= 5.1: condition=...; Django 4.2-5.0: check=...
            models.CheckConstraint(condition=models.Q(total__gte=0), name="invoice_total_non_negative"),
        ]


# ---------------------------------------------------------------- domain exceptions (stable codes)
class DomainError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "domain_error"


class InvoiceAlreadyPaid(DomainError):
    code = "invoice_already_paid"


# ---------------------------------------------------------------- selectors (reads; scoping lives here)
def invoice_list(*, user) -> "models.QuerySet[Invoice]":
    """Only the caller's organization. The ONLY way views obtain invoices."""
    return Invoice.objects.filter(organization=user.organization).select_related("created_by").order_by("-created_at")


def invoice_get_for_user(*, user, invoice_id: int) -> Invoice:
    return invoice_list(user=user).get(pk=invoice_id)          # DoesNotExist -> 404 via the central handler


# ---------------------------------------------------------------- services (writes + business rules)
@transaction.atomic
def invoice_create(*, user, number: str, total) -> Invoice:
    invoice = Invoice(organization=user.organization, created_by=user, number=number, total=total)
    invoice.full_clean()                                        # includes constraint validation (Django >= 4.1)
    invoice.save()
    logger.info("invoice created id=%s org=%s by=%s", invoice.pk, user.organization_id, user.pk)
    return invoice


@transaction.atomic
def invoice_mark_paid(*, user, invoice_id: int) -> Invoice:
    invoice = Invoice.objects.select_for_update().get(pk=invoice_get_for_user(user=user, invoice_id=invoice_id).pk)
    if invoice.status == Invoice.Status.PAID:
        raise InvoiceAlreadyPaid()
    invoice.status = Invoice.Status.PAID
    invoice.save(update_fields=["status"])
    logger.info("invoice paid id=%s by=%s", invoice.pk, user.pk)
    return invoice


# ---------------------------------------------------------------- APIs (thin: permit, validate, call, shape)
class InvoiceCreateApi(APIView):
    permission_classes = [IsAuthenticated]                     # + a role permission from core/permissions.py in a real app

    class InputSerializer(serializers.Serializer):
        number = serializers.CharField(max_length=32)
        total = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)

    class OutputSerializer(serializers.Serializer):
        id = serializers.IntegerField()
        number = serializers.CharField()
        total = serializers.DecimalField(max_digits=12, decimal_places=2)
        status = serializers.CharField()

    def post(self, request):
        data = self.InputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoice = invoice_create(user=request.user, **data.validated_data)       # org/creator come from the server
        return Response(self.OutputSerializer(invoice).data, status=status.HTTP_201_CREATED)


class InvoiceListApi(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "invoice_list"

    class OutputSerializer(InvoiceCreateApi.OutputSerializer):
        pass

    def get(self, request):
        qs = invoice_list(user=request.user)                                      # scoped, optimised, paginated by the caller
        return Response(self.OutputSerializer(qs[:100], many=True).data)


# ---------------------------------------------------------------- the isolation test that goes with it
#
# class InvoiceIsolationTests(TestCase):
#     def test_user_of_org_a_cannot_see_org_b_invoices(self):
#         a, b = UserFactory(), UserFactory()
#         invoice_b = invoice_create(user=b, number="B-1", total=10)
#         client = APIClient(); client.force_authenticate(a)
#         ids = [i["id"] for i in client.get("/api/invoices/").json()]
#         self.assertNotIn(invoice_b.pk, ids)
