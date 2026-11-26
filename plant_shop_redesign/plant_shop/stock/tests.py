from django.test import TestCase
from django.urls import reverse

from accounts.test_utils import make_user
from catalog.tests import make_plant

from .models import StockMovement


class StockTests(TestCase):
    def setUp(self):
        self.user = make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        self.plant = make_plant(quantity=5)

    def _post(self, kind, qty):
        return self.client.post(reverse("stock:movement_add"), {
            "plant": self.plant.pk, "kind": kind, "quantity": qty, "comment": "тест"})

    def test_income_increases_stock(self):
        self._post("income", 10)
        self.plant.refresh_from_db()
        self.assertEqual(self.plant.quantity, 15)

    def test_writeoff_decreases_stock(self):
        self._post("writeoff", 2)
        self.plant.refresh_from_db()
        self.assertEqual(self.plant.quantity, 3)

    def test_writeoff_more_than_stock_rejected(self):
        resp = self._post("writeoff", 99)
        self.assertEqual(resp.status_code, 200)
        self.plant.refresh_from_db()
        self.assertEqual(self.plant.quantity, 5)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_sale_kind_not_available_manually(self):
        resp = self._post("sale", 1)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_dashboard_for_staff_only(self):
        self.assertEqual(self.client.get(reverse("stock:dashboard")).status_code, 200)
        self.client.logout()
        make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.assertEqual(self.client.get(reverse("stock:dashboard")).status_code, 403)
