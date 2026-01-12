from rest_framework import permissions


class HasPermission(permissions.BasePermission):
    permission_code = None

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        code = getattr(view, "permission_code", self.permission_code)
        if not code:
            return False
        return request.user.has_permission(code)


class IsAdminRole(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return bool(request.user.role and request.user.role.name == "admin")
