from .permissions import STAFF_ROLES, get_role


def role(request):
    user_role = get_role(request.user)
    return {"user_role": user_role, "is_staff_role": user_role in STAFF_ROLES}
