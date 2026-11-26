from django.db import models


class Category(models.Model):
    name = models.CharField("Название", max_length=100, unique=True)

    class Meta:
        verbose_name = "Категория"
        verbose_name_plural = "Категории"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Supplier(models.Model):
    name = models.CharField("Название", max_length=150)
    phone = models.CharField("Телефон", max_length=20, blank=True)
    email = models.EmailField("Почта", blank=True)
    city = models.CharField("Город", max_length=100, blank=True)

    class Meta:
        verbose_name = "Поставщик"
        verbose_name_plural = "Поставщики"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Plant(models.Model):
    class Light(models.TextChoices):
        SHADE = "shade", "Тень"
        PARTIAL = "partial", "Рассеянный свет"
        SUN = "sun", "Яркое солнце"

    class Watering(models.TextChoices):
        RARE = "rare", "Редкий"
        MODERATE = "moderate", "Умеренный"
        ABUNDANT = "abundant", "Обильный"

    name = models.CharField("Название", max_length=100)
    latin_name = models.CharField("Латинское название", max_length=100, blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="plants", verbose_name="Категория")
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True,
                                 related_name="plants", verbose_name="Основной поставщик")
    description = models.TextField("Описание", blank=True)
    price = models.DecimalField("Цена", max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField("Остаток на складе", default=0)
    min_quantity = models.PositiveIntegerField("Критический остаток", default=3)
    light = models.CharField("Освещение", max_length=10, choices=Light.choices, default=Light.PARTIAL)
    watering = models.CharField("Полив", max_length=10, choices=Watering.choices, default=Watering.MODERATE)
    height_cm = models.PositiveIntegerField("Высота, см", null=True, blank=True)
    pet_safe = models.BooleanField("Безопасно для животных", default=False)
    photo = models.ImageField("Фото", upload_to="plants/", blank=True)
    is_active = models.BooleanField("Показывать в каталоге", default=True)
    created_at = models.DateTimeField("Добавлено", auto_now_add=True)
    # Служебное поле для поиска без учета регистра (SQLite не умеет это для кириллицы)
    search_text = models.CharField(max_length=255, editable=False, blank=True)

    class Meta:
        verbose_name = "Растение"
        verbose_name_plural = "Растения"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.search_text = f"{self.name} {self.latin_name}".casefold()
        super().save(*args, **kwargs)

    @property
    def is_low_stock(self):
        return self.quantity <= self.min_quantity

    @property
    def gallery_urls(self):
        """Адреса всех фотографий (учитывает prefetch_related('images')); запасной вариант – поле photo."""
        urls = [img.image.url for img in self.images.all()]
        if not urls and self.photo:
            urls = [self.photo.url]
        return urls

    @property
    def cover_url(self):
        urls = self.gallery_urls
        return urls[0] if urls else None


class PlantImage(models.Model):
    """Фотография растения. У одного растения может быть несколько фото (разные ракурсы)."""

    plant = models.ForeignKey(Plant, on_delete=models.CASCADE, related_name="images", verbose_name="Растение")
    image = models.ImageField("Фото", upload_to="plants/")
    credit = models.CharField("Автор и лицензия", max_length=255, blank=True)
    source_url = models.URLField("Источник", max_length=500, blank=True)
    sort_order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "Фото растения"
        verbose_name_plural = "Фото растений"
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"Фото {self.pk} – {self.plant}"
