from django.test import TestCase
from django.urls import reverse

from .models import Profile
from .test_utils import make_user

REG_DATA = {
    "last_name": "Орлова", "first_name": "Ольга", "middle_name": "", "birth_date": "1999-01-02",
    "phone": "+79991234567", "email": "olga@example.com", "username": "olga",
    "password1": "Str0ng!Pass77", "password2": "Str0ng!Pass77",
}


class AuthTests(TestCase):
    def test_register_creates_customer_profile(self):
        resp = self.client.post(reverse("accounts:register"), REG_DATA)
        self.assertRedirects(resp, reverse("catalog:list"))
        profile = Profile.objects.get(user__username="olga")
        self.assertEqual(profile.role, Profile.Role.CUSTOMER)
        self.assertEqual(profile.phone, "+79991234567")

    def test_register_rejects_duplicate_phone(self):
        make_user("first", phone="+79991234567")
        resp = self.client.post(reverse("accounts:register"), REG_DATA)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Profile.objects.filter(user__username="olga").exists())

    def test_register_rejects_bad_phone_format(self):
        resp = self.client.post(reverse("accounts:register"), {**REG_DATA, "phone": "abc"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Profile.objects.filter(user__username="olga").exists())

    def test_login_wrong_password(self):
        make_user("bob")
        resp = self.client.post(reverse("accounts:login"), {"username": "bob", "password": "wrong"})
        self.assertEqual(resp.status_code, 200)
        self.assertFalse("_auth_user_id" in self.client.session)

    def test_login_ok(self):
        make_user("bob")
        resp = self.client.post(reverse("accounts:login"), {"username": "bob", "password": "Test12345!"})
        self.assertEqual(resp.status_code, 302)
        self.assertTrue("_auth_user_id" in self.client.session)


class RoleAccessTests(TestCase):
    def test_anonymous_redirected_to_login(self):
        resp = self.client.get(reverse("accounts:employees"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(reverse("accounts:login"), resp["Location"])

    def test_customer_gets_403_on_employees(self):
        make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.assertEqual(self.client.get(reverse("accounts:employees")).status_code, 403)

    def test_seller_gets_403_on_customers_admin_page(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        self.assertEqual(self.client.get(reverse("accounts:customers")).status_code, 403)

    def test_admin_can_open_employees(self):
        make_user("adm", "admin")
        self.client.login(username="adm", password="Test12345!")
        self.assertEqual(self.client.get(reverse("accounts:employees")).status_code, 200)

    def test_admin_adds_employee(self):
        make_user("adm", "admin")
        self.client.login(username="adm", password="Test12345!")
        resp = self.client.post(reverse("accounts:employee_add"), {
            "last_name": "Новый", "first_name": "Сотрудник", "phone": "+79990001122", "role": "seller",
            "position": "Продавец-консультант", "salary": "40000", "username": "newseller",
            "password": "Str0ng!Pass77",
        })
        self.assertRedirects(resp, reverse("accounts:employees"))
        self.assertEqual(Profile.objects.get(user__username="newseller").role, "seller")

    def test_customer_deactivates_account(self):
        user = make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.client.post(reverse("accounts:delete_account"))
        user.refresh_from_db()
        self.assertFalse(user.is_active)
