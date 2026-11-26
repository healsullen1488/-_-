from django.conf import settings
from django.db import models

from catalog.models import Plant


class Order(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing", "Обрабатывается"
        CONFIRMED = "confirmed", "Подтверждён"
        SHIPPING = "shipping", "В пути"
        DELIVERED = "delivered", "Доставлен"
        CANCELLED = "cancelled", "Отменён"

    class Payment(models.TextChoices):
        CARD = "card", "Карта"
        CASH = "cash", "Наличные"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                 related_name="orders", verbose_name="Клиент")
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="handled_orders", verbose_name="Сотрудник")
    created_at = models.DateTimeField("Дата заказа", auto_now_add=True)
    delivery_address = models.CharField("Адрес доставки", max_length=255)
    status = models.CharField("Статус", max_length=12, choices=Status.choices, default=Status.PROCESSING)
    payment_method = models.CharField("Способ оплаты", max_length=10, choices=Payment.choices)

    class Meta:
        verbose_name = "Заказ"
        verbose_name_plural = "Заказы"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Заказ №{self.pk}"

    @property
    def total(self):
        return sum(item.subtotal for item in self.items.all())


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items", verbose_name="Заказ")
    plant = models.ForeignKey(Plant, on_delete=models.PROTECT, verbose_name="Растение")
    quantity = models.PositiveIntegerField("Количество", default=1)
    unit_price = models.DecimalField("Цена на момент заказа", max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "Позиция заказа"
        verbose_name_plural = "Позиции заказа"

    @property
    def subtotal(self):
        return self.unit_price * self.quantity
