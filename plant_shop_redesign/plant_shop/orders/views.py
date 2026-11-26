from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.permissions import ADMIN, CUSTOMER, SELLER, STAFF_ROLES, get_role, role_required
from catalog.models import Plant

from .cart import Cart
from .forms import CheckoutForm
from .models import Order
from .services import OrderError, cancel_order, create_order

BUYER_ROLES = (CUSTOMER, SELLER)


def _int(value, default=1):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


# ---------- Корзина ----------

@role_required(*BUYER_ROLES)
def cart_detail(request):
    cart = Cart(request)
    return render(request, "orders/cart.html", {"items": cart.items(), "total": cart.total()})


@role_required(*BUYER_ROLES)
@require_POST
def cart_add(request, plant_id):
    plant = get_object_or_404(Plant, pk=plant_id, is_active=True)
    cart = Cart(request)
    qty = max(_int(request.POST.get("quantity"), 1), 1)
    if cart.quantity_of(plant.pk) + qty > plant.quantity:
        messages.error(request, f"Нельзя добавить больше, чем есть на складе ({plant.quantity} шт.).")
    else:
        cart.add(plant.pk, qty)
        messages.success(request, f"«{plant.name}» добавлено в корзину.")
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("catalog:list")


@role_required(*BUYER_ROLES)
@require_POST
def cart_update(request, plant_id):
    plant = get_object_or_404(Plant, pk=plant_id, is_active=True)
    qty = _int(request.POST.get("quantity"), 1)
    if qty > plant.quantity:
        qty = plant.quantity
        messages.warning(request, f"Количество уменьшено до остатка на складе ({plant.quantity} шт.).")
    Cart(request).set(plant.pk, qty)
    return redirect("orders:cart")


@role_required(*BUYER_ROLES)
@require_POST
def cart_remove(request, plant_id):
    Cart(request).remove(plant_id)
    return redirect("orders:cart")


@role_required(*BUYER_ROLES)
@require_POST
def cart_clear(request):
    Cart(request).clear()
    messages.info(request, "Корзина очищена.")
    return redirect("orders:cart")


# ---------- Оформление и просмотр заказов ----------

@role_required(*BUYER_ROLES)
def checkout(request):
    cart = Cart(request)
    items = cart.items()
    if not items:
        messages.warning(request, "Корзина пуста.")
        return redirect("orders:cart")
    is_seller = get_role(request.user) == SELLER
    initial = {} if is_seller else {"delivery_address": request.user.profile.address}
    form = CheckoutForm(request.POST or None, is_seller=is_seller, initial=initial)
    if request.method == "POST" and form.is_valid():
        customer = form.cleaned_data["customer"] if is_seller else request.user
        try:
            order = create_order(
                customer=customer,
                employee=request.user if is_seller else None,
                address=form.cleaned_data["delivery_address"],
                payment_method=form.cleaned_data["payment_method"],
                items=cart.as_dict(),
            )
        except OrderError as exc:
            messages.error(request, str(exc))
            return redirect("orders:cart")
        cart.clear()
        messages.success(request, f"Заказ №{order.pk} успешно оформлен!")
        return redirect("orders:detail", pk=order.pk)
    return render(request, "orders/checkout.html", {"form": form, "items": items, "total": cart.total()})


def _get_order_for(request, pk):
    order = get_object_or_404(Order.objects.select_related("customer__profile", "employee"), pk=pk)
    role = get_role(request.user)
    if role not in STAFF_ROLES and order.customer_id != request.user.pk:
        raise Http404
    return order


@login_required
def order_detail(request, pk):
    order = _get_order_for(request, pk)
    if get_role(request.user) in STAFF_ROLES:
        can_cancel = order.status in (Order.Status.PROCESSING, Order.Status.CONFIRMED, Order.Status.SHIPPING)
    else:
        can_cancel = order.status == Order.Status.PROCESSING
    return render(request, "orders/order_detail.html", {
        "order": order, "items": order.items.select_related("plant"), "can_cancel": can_cancel,
    })


@login_required
def order_receipt(request, pk):
    """Электронный чек в текстовом виде (скачивание .txt)."""
    order = _get_order_for(request, pk)
    lines = [
        "=" * 46,
        "ЗЕЛЁНЫЙ УГОЛОК — ПИТОМНИК РАСТЕНИЙ".center(46),
        "=" * 46,
        f"Чек заказа №{order.pk}",
        f"Дата: {order.created_at:%d.%m.%Y %H:%M}",
        f"Клиент: {order.customer.last_name} {order.customer.first_name}",
        f"Телефон: {order.customer.profile.phone or '—'}",
        f"Адрес доставки: {order.delivery_address}",
        f"Продавец: {order.employee.get_full_name() if order.employee else '—'}",
        "-" * 46,
        "Товары:",
    ]
    for item in order.items.select_related("plant"):
        lines.append(f"- {item.plant.name}")
        lines.append(f"    {item.quantity} шт. x {item.unit_price:.2f} руб. = {item.subtotal:.2f} руб.")
    lines += [
        "-" * 46,
        f"Общая сумма: {order.total:.2f} руб.",
        f"Способ оплаты: {order.get_payment_method_display()}",
        "=" * 46,
        "Спасибо за покупку!",
    ]
    response = HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="check_{order.pk}.txt"'
    return response


@login_required
def my_orders(request):
    orders = Order.objects.filter(customer=request.user).prefetch_related("items")
    return render(request, "orders/my_orders.html", {"orders": orders})


@login_required
@require_POST
def order_cancel(request, pk):
    order = _get_order_for(request, pk)
    is_staff = get_role(request.user) in STAFF_ROLES
    if not is_staff and order.status != Order.Status.PROCESSING:
        messages.error(request, "Клиент может отменить только заказ в статусе «Обрабатывается».")
        return redirect("orders:detail", pk=order.pk)
    try:
        cancel_order(order, employee=request.user if is_staff else None)
        messages.success(request, f"Заказ №{order.pk} отменён, товар возвращён на склад.")
    except OrderError as exc:
        messages.error(request, str(exc))
    return redirect("orders:detail", pk=order.pk)


# ---------- Управление заказами (персонал) ----------

@role_required(*STAFF_ROLES)
def orders_manage(request):
    status = request.GET.get("status", "")
    orders = Order.objects.select_related("customer", "employee").prefetch_related("items")
    if status in dict(Order.Status.choices):
        orders = orders.filter(status=status)
    return render(request, "orders/manage.html", {
        "orders": orders, "statuses": Order.Status.choices, "current_status": status,
    })


@role_required(*STAFF_ROLES)
@require_POST
def order_set_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    new_status = request.POST.get("status")
    if new_status not in dict(Order.Status.choices):
        messages.error(request, "Неизвестный статус.")
        return redirect("orders:manage")
    if order.status in (Order.Status.CANCELLED, Order.Status.DELIVERED):
        messages.error(request, "Статус завершённого заказа менять нельзя.")
        return redirect("orders:manage")
    try:
        if new_status == Order.Status.CANCELLED:
            cancel_order(order, employee=request.user)
        else:
            order.status = new_status
            if order.employee is None:
                order.employee = request.user
            order.save(update_fields=["status", "employee"])
        messages.success(request, f"Статус заказа №{order.pk} обновлён.")
    except OrderError as exc:
        messages.error(request, str(exc))
    return redirect("orders:manage")
