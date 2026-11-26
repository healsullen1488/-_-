from django.test import TestCase
from django.urls import reverse

from accounts.test_utils import make_user
from catalog.tests import make_plant

from .models import Order
from .services import OrderError, cancel_order, create_order


class CartTests(TestCase):
    def setUp(self):
        self.user = make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.plant = make_plant(price=500, quantity=5)

    def test_add_to_cart_and_total(self):
        self.client.post(reverse("orders:cart_add", args=[self.plant.pk]), {"quantity": 2})
        resp = self.client.get(reverse("orders:cart"))
        self.assertEqual(resp.context["total"], 1000)

    def test_cannot_add_more_than_stock(self):
        self.client.post(reverse("orders:cart_add", args=[self.plant.pk]), {"quantity": 9})
        resp = self.client.get(reverse("orders:cart"))
        self.assertEqual(len(resp.context["items"]), 0)

    def test_update_quantity_clamped_to_stock(self):
        self.client.post(reverse("orders:cart_add", args=[self.plant.pk]), {"quantity": 1})
        self.client.post(reverse("orders:cart_update", args=[self.plant.pk]), {"quantity": 50})
        resp = self.client.get(reverse("orders:cart"))
        self.assertEqual(resp.context["items"][0]["quantity"], 5)

    def test_remove_and_clear(self):
        self.client.post(reverse("orders:cart_add", args=[self.plant.pk]), {"quantity": 1})
        self.client.post(reverse("orders:cart_remove", args=[self.plant.pk]))
        self.assertEqual(len(self.client.get(reverse("orders:cart")).context["items"]), 0)

    def test_empty_cart_checkout_redirects(self):
        resp = self.client.get(reverse("orders:checkout"))
        self.assertRedirects(resp, reverse("orders:cart"))

    def test_admin_cannot_use_cart(self):
        self.client.logout()
        make_user("adm", "admin")
        self.client.login(username="adm", password="Test12345!")
        self.assertEqual(self.client.get(reverse("orders:cart")).status_code, 403)


class OrderTests(TestCase):
    def setUp(self):
        self.user = make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.plant = make_plant(price=500, quantity=5)

    def _checkout(self, qty=2):
        self.client.post(reverse("orders:cart_add", args=[self.plant.pk]), {"quantity": qty})
        return self.client.post(reverse("orders:checkout"), {
            "delivery_address": "Москва, ул. Садовая, 1", "payment_method": "card"})

    def test_checkout_creates_order_and_decrements_stock(self):
        resp = self._checkout(2)
        order = Order.objects.get()
        self.assertRedirects(resp, reverse("orders:detail", args=[order.pk]))
        self.plant.refresh_from_db()
        self.assertEqual(self.plant.quantity, 3)
        self.assertEqual(order.total, 1000)
        self.assertEqual(order.status, Order.Status.PROCESSING)

    def test_unit_price_is_frozen(self):
        self._checkout(1)
        self.plant.price = 9999
        self.plant.save()
        self.assertEqual(Order.objects.get().total, 500)

    def test_customer_cancel_returns_stock(self):
        self._checkout(2)
        order = Order.objects.get()
        self.client.post(reverse("orders:cancel", args=[order.pk]))
        order.refresh_from_db()
        self.plant.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.plant.quantity, 5)

    def test_cannot_cancel_twice(self):
        self._checkout(1)
        order = Order.objects.get()
        cancel_order(order)
        with self.assertRaises(OrderError):
            cancel_order(order)

    def test_create_order_rejects_oversell(self):
        with self.assertRaises(OrderError):
            create_order(customer=self.user, employee=None, address="x", payment_method="cash",
                         items={self.plant.pk: 99})
        self.assertEqual(Order.objects.count(), 0)

    def test_customer_cannot_view_foreign_order(self):
        self._checkout(1)
        order = Order.objects.get()
        self.client.logout()
        make_user("other", "customer")
        self.client.login(username="other", password="Test12345!")
        self.assertEqual(self.client.get(reverse("orders:detail", args=[order.pk])).status_code, 404)

    def test_seller_creates_order_for_customer(self):
        seller = make_user("sel", "seller")
        self.client.logout()
        self.client.login(username="sel", password="Test12345!")
        self.client.post(reverse("orders:cart_add", args=[self.plant.pk]), {"quantity": 1})
        self.client.post(reverse("orders:checkout"), {
            "customer": self.user.pk, "delivery_address": "Тверь", "payment_method": "cash"})
        order = Order.objects.get()
        self.assertEqual(order.customer, self.user)
        self.assertEqual(order.employee, seller)

    def test_staff_changes_status(self):
        self._checkout(1)
        order = Order.objects.get()
        make_user("sel", "seller")
        self.client.logout()
        self.client.login(username="sel", password="Test12345!")
        self.client.post(reverse("orders:set_status", args=[order.pk]), {"status": "confirmed"})
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CONFIRMED)

    def test_receipt_download(self):
        self._checkout(1)
        order = Order.objects.get()
        resp = self.client.get(reverse("orders:receipt", args=[order.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("attachment", resp["Content-Disposition"])
