"""Разграничение прав доступа по ролям."""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied

CUSTOMER = "customer"
SELLER = "seller"
ADMIN = "admin"
STAFF_ROLES = (SELLER, ADMIN)


def get_role(user):
    """Возвращает роль пользователя или None для анонимного."""
    if not getattr(user, "is_authenticated", False):
        return None
    if user.is_superuser:
        return ADMIN
    try:
        return user.profile.role
    except ObjectDoesNotExist:
        return None


def role_required(*roles):
    """Декоратор: пропускает только пользователей с указанными ролями."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if get_role(request.user) not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


class RoleRequiredMixin:
    """Миксин для классовых представлений."""

    allowed_roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if get_role(request.user) not in self.allowed_roles:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
