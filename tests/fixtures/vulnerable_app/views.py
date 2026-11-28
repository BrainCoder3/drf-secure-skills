"""DELIBERATELY INSECURE fixture used by the scanner tests. Never copy."""
import pickle
import subprocess

import jwt
import requests
from django.db import connection
from django.views.decorators.csrf import csrf_exempt
from rest_framework import generics, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

AWS_KEY = "AKIAABCDEFGHIJKLMNOP"


class InvoiceViewSet(viewsets.ModelViewSet):
    permission_classes = []                                   # AUTHZ008: empty list = public

    def get_object(self):                                     # AUTHZ004: no object permission check
        return Invoice.objects.get(pk=self.kwargs["pk"])

    def create(self, request):
        Invoice.objects.create(**request.data)                # MASS001
        owner = request.data.get("owner")                     # AUTHZ006
        return Response({"owner": owner})


class ReportView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]

    def get_queryset(self):                                   # AUTHZ005: returns every row
        return Invoice.objects.all()


class ToolsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        with connection.cursor() as cursor:
            cursor.execute(f"select * from t where id={request.data['id']}")      # INJ001
        eval(request.data["expr"])                                                # INJ003
        pickle.loads(request.data["blob"])                                        # INJ004
        subprocess.run(request.data["cmd"], shell=True)                           # INJ005
        requests.get(request.data["url"])                                         # SSRF001 + NET002
        requests.post("https://x.example", verify=False, timeout=3)               # NET001
        jwt.decode(request.data["t"], options={"verify_signature": False})        # CRYPTO003
        open(request.GET["f"])                                                    # PATH001
        Item.objects.filter(**request.query_params)                               # FILTER001 / MASS001
        try:
            pass
        except Exception as e:
            return Response({"detail": str(e)})                                   # ERR001


@csrf_exempt                                                                      # CSRF001
def hook(request):
    return Response({})
