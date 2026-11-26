"""Бизнес-логика заказов: создание и отмена с учетом складских остатков."""
from django.db import transaction

from catalog.models import Plant
from stock.models import StockMovement

from .models import Order, OrderItem


class OrderError(Exception):
    """Ошибка оформления или изменения заказа (текст показывается пользователю)."""


@transaction.atomic
def create_order(*, customer, employee, address, payment_method, items):
    """Создает заказ. items — словарь {id растения: количество}."""
    if not items:
        raise OrderError("Корзина пуста.")
    plants = {p.pk: p for p in Plant.objects.select_for_update().filter(pk__in=items.keys(), is_active=True)}
    for plant_id, qty in items.items():
        plant = plants.get(plant_id)
        if plant is None:
            raise OrderError("Одно из растений больше недоступно для заказа.")
        if qty < 1:
            raise OrderError("Количество должно быть не меньше 1.")
        if qty > plant.quantity:
            raise OrderError(f"Недостаточно «{plant.name}» на складе: доступно {plant.quantity} шт.")

    order = Order.objects.create(
        customer=customer, employee=employee, delivery_address=address, payment_method=payment_method,
    )
    for plant_id, qty in items.items():
        plant = plants[plant_id]
        OrderItem.objects.create(order=order, plant=plant, quantity=qty, unit_price=plant.price)
        StockMovement.objects.create(
            plant=plant, kind=StockMovement.Kind.SALE, quantity=qty,
            employee=employee, comment=f"Заказ №{order.pk}",
        )
    return order


@transaction.atomic
def cancel_order(order, employee=None):
    """Отменяет заказ и возвращает товар на склад."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status in (Order.Status.CANCELLED, Order.Status.DELIVERED):
        raise OrderError("Этот заказ уже нельзя отменить.")
    for item in order.items.select_related("plant"):
        StockMovement.objects.create(
            plant=item.plant, kind=StockMovement.Kind.RETURN, quantity=item.quantity,
            employee=employee, comment=f"Отмена заказа №{order.pk}",
        )
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status"])
    return order
