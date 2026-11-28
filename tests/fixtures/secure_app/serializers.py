"""Clean fixture."""
from rest_framework import serializers


class AccountOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = ["id", "email", "display_name"]
        read_only_fields = fields


class AccountInputSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=80)
