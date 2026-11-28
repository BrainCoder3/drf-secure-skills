"""Clean fixture: the scanner must report no HIGH/MEDIUM finding here."""
import logging

from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .selectors import invoice_list
from .services import invoice_create

logger = logging.getLogger(__name__)


class InvoiceOutputSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()


class InvoiceListApi(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = InvoiceOutputSerializer

    def get_queryset(self):
        return invoice_list(user=self.request.user)           # scoped selector


class InvoiceCreateApi(APIView):
    permission_classes = [IsAuthenticated]

    class InputSerializer(serializers.Serializer):
        number = serializers.CharField(max_length=32)

    def post(self, request):
        data = self.InputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        invoice = invoice_create(user=request.user, **data.validated_data)
        return Response(InvoiceOutputSerializer(invoice).data, status=201)


class PublicStatusView(APIView):
    """Public on purpose: read-only health information, no data."""

    permission_classes = [AllowAny]
    throttle_scope = "public_status"

    def get(self, request):
        return Response({"status": "ok"})
