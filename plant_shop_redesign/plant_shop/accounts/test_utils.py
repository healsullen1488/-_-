"""Вспомогательные функции для автотестов."""
from django.contrib.auth import get_user_model

User = get_user_model()
_counter = {"n": 0}


def make_user(username, role="customer", password="Test12345!", **extra):
    _counter["n"] += 1
    user = User.objects.create_user(
        username=username,
        password=password,
        last_name=extra.pop("last_name", "Тестов"),
        first_name=extra.pop("first_name", "Тест"),
    )
    profile = user.profile
    profile.role = role
    profile.phone = extra.pop("phone", f"+7900000{_counter['n']:04d}")
    profile.save()
    return user
