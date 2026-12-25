from rest_framework.permissions import BasePermission


class IsStaffUser(BasePermission):
    message = 'Staff access is required to view analytics.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_staff
        )