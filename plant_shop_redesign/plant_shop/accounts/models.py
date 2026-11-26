from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Профиль пользователя: роль и личные данные (клиенты и сотрудники)."""

    class Role(models.TextChoices):
        CUSTOMER = "customer", "Клиент"
        SELLER = "seller", "Продавец-консультант"
        ADMIN = "admin", "Администратор"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    role = models.CharField("Роль", max_length=10, choices=Role.choices, default=Role.CUSTOMER)
    middle_name = models.CharField("Отчество", max_length=50, blank=True)
    phone = models.CharField("Телефон", max_length=20, unique=True, null=True, blank=True)
    birth_date = models.DateField("Дата рождения", null=True, blank=True)
    address = models.CharField("Адрес", max_length=255, blank=True)
    # Поля только для сотрудников
    position = models.CharField("Должность", max_length=50, blank=True)
    salary = models.DecimalField("Зарплата", max_digits=10, decimal_places=2, null=True, blank=True)

    class Meta:
        verbose_name = "Профиль"
        verbose_name_plural = "Профили"

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.get_role_display()})"

    @property
    def is_staff_member(self):
        return self.role in (self.Role.SELLER, self.Role.ADMIN)
