from .cart import CART_SESSION_KEY


def cart(request):
    data = request.session.get(CART_SESSION_KEY, {}) if hasattr(request, "session") else {}
    return {"cart_count": sum(data.values())}
