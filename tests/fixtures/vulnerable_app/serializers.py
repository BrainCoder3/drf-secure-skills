"""DELIBERATELY INSECURE fixture used by the scanner tests. Never copy."""
from rest_framework import serializers


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = "__all__"                                    # SER003


class AccountSerializer(serializers.ModelSerializer):
    folder = serializers.PrimaryKeyRelatedField(queryset=Folder.objects.all())     # SER002

    class Meta:
        model = Account
        fields = ["id", "email", "is_staff", "role"]          # SER001 (is_staff, role writable)
