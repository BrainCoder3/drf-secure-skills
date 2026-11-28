"""Reusable DRF permissions. One place to audit; views only compose them.

Usage:  permission_classes = [IsAuthenticated, IsOwner]                (object-level; needs get_object())
        permission_classes = [IsAuthenticated, InGroup("editors")]      (role, function-level)
        permission_classes = [ReadOnly | IsOwner]                       (composition: & | ~)
Remember: has_object_permission runs only from get_object()/check_object_permissions(), never on list or create.
"""
from rest_framework.permissions import SAFE_METHODS, BasePermission


class DenyAll(BasePermission):
    """Fail-closed placeholder for views whose policy is not decided yet."""

    def has_permission(self, request, view):
        return False


class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS


class IsOwner(BasePermission):
    """Object must expose `owner_id` (override `owner_field` on the view to change it)."""

    def has_object_permission(self, request, view, obj):
        field = getattr(view, "owner_field", "owner_id")
        return getattr(obj, field, None) == request.user.pk


class IsSameOrganization(BasePermission):
    """Object and user share `organization_id` (multi-tenant isolation)."""

    def has_object_permission(self, request, view, obj):
        return getattr(obj, "organization_id", None) == getattr(request.user, "organization_id", object())


def InGroup(*names):
    """Factory: user must belong to one of the Django groups."""

    class _InGroup(BasePermission):
        def has_permission(self, request, view):
            u = request.user
            return bool(u and u.is_authenticated and (u.is_superuser or u.groups.filter(name__in=names).exists()))

    _InGroup.__name__ = "InGroup_" + "_".join(names)
    return _InGroup


class ActionPermission(BasePermission):
    """Per-action policy: view.action_permissions = {"list": [IsAuthenticated], "destroy": [IsAdminUser]}.

    Unknown actions are DENIED (deny by default). Use on ViewSets only.
    """

    def _perms(self, view):
        mapping = getattr(view, "action_permissions", {})
        return [p() if isinstance(p, type) else p for p in mapping.get(getattr(view, "action", None), [DenyAll])]

    def has_permission(self, request, view):
        return all(p.has_permission(request, view) for p in self._perms(view))

    def has_object_permission(self, request, view, obj):
        return all(p.has_object_permission(request, view, obj) for p in self._perms(view))
