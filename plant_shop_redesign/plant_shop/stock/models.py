from django.conf import settings
from django.db import models, transaction
from django.db.models import F

from catalog.models import Plant, Supplier


class StockMovement(models.Model):
    """Складской учет: приход, списание, продажа, возврат."""

    class Kind(models.TextChoices):
        INCOME = "income", "Поступление"
        WRITEOFF = "writeoff", "Списание"
        SALE = "sale", "Продажа"
        RETURN = "return", "Возврат"

    # знак изменения остатка для каждого типа операции
    SIGN = {"income": 1, "return": 1, "writeoff": -1, "sale": -1}

    plant = models.ForeignKey(Plant, on_delete=models.PROTECT, related_name="movements", verbose_name="Растение")
    kind = models.CharField("Тип операции", max_length=10, choices=Kind.choices)
    quantity = models.PositiveIntegerField("Количество")
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Поставщик")
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True,
                                 related_name="stock_operations", verbose_name="Сотрудник")
    comment = models.CharField("Комментарий", max_length=255, blank=True)
    created_at = models.DateTimeField("Дата операции", auto_now_add=True)

    class Meta:
        verbose_name = "Складская операция"
        verbose_name_plural = "Складские операции"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.plant} x{self.quantity}"

    def save(self, *args, **kwargs):
        # остаток меняется только при создании операции
        is_new = self.pk is None
        with transaction.atomic():
            super().save(*args, **kwargs)
            if is_new:
                delta = self.SIGN[self.kind] * self.quantity
                Plant.objects.filter(pk=self.plant_id).update(quantity=F("quantity") + delta)
