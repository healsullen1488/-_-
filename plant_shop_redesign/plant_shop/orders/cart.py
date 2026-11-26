"""Корзина покупателя, хранится в сессии (отдельной таблицы БД нет)."""
from decimal import Decimal

from catalog.models import Plant

CART_SESSION_KEY = "cart"


class Cart:
    def __init__(self, request):
        self.session = request.session
        self.data = self.session.setdefault(CART_SESSION_KEY, {})

    def _save(self):
        self.session.modified = True

    def quantity_of(self, plant_id):
        return self.data.get(str(plant_id), 0)

    def add(self, plant_id, quantity=1):
        key = str(plant_id)
        self.data[key] = self.data.get(key, 0) + quantity
        self._save()

    def set(self, plant_id, quantity):
        key = str(plant_id)
        if quantity <= 0:
            self.data.pop(key, None)
        else:
            self.data[key] = quantity
        self._save()

    def remove(self, plant_id):
        self.data.pop(str(plant_id), None)
        self._save()

    def clear(self):
        self.session[CART_SESSION_KEY] = {}
        self.data = self.session[CART_SESSION_KEY]
        self._save()

    def items(self):
        """Список позиций корзины: растение, количество, цена, сумма."""
        ids = [int(k) for k in self.data]
        plants = Plant.objects.filter(pk__in=ids, is_active=True).select_related("category")
        result = []
        for plant in plants:
            qty = self.data[str(plant.pk)]
            result.append({"plant": plant, "quantity": qty, "price": plant.price, "subtotal": plant.price * qty})
        return result

    def as_dict(self):
        return {int(k): v for k, v in self.data.items()}

    def __len__(self):
        return sum(self.data.values())

    def total(self):
        return sum((i["subtotal"] for i in self.items()), Decimal("0"))
