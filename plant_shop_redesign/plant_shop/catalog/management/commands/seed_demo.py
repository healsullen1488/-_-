"""Заполнение базы демонстрационными данными: python manage.py seed_demo"""
from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from accounts.models import Profile
from catalog.models import Category, Plant, Supplier
from stock.models import StockMovement

User = get_user_model()

CATEGORIES = ["Комнатные растения", "Цветущие растения", "Суккуленты и кактусы",
              "Садовые кустарники", "Пальмы и фикусы"]

SUPPLIERS = [
    ("Флора-Опт", "Москва", "+74951112233", "opt@flora.example"),
    ("Зелёный мир", "Краснодар", "+78612223344", "sales@greenworld.example"),
    ("Питомник «Северный сад»", "Санкт-Петербург", "+78123334455", "info@sever-sad.example"),
]

# название, латинское, категория, поставщик (индекс), цена, остаток, порог, свет, полив, высота, безопасно для животных, описание
PLANTS = [
    ("Фикус Бенджамина", "Ficus benjamina", 4, 0, 1290, 14, 4, "partial", "moderate", 70, False, "Классическое комнатное дерево с глянцевой листвой. Не любит перестановок и сквозняков."),
    ("Монстера деликатесная", "Monstera deliciosa", 0, 0, 1890, 9, 3, "partial", "moderate", 60, False, "Эффектное растение с крупными резными листьями. Хорошо растёт в рассеянном свете."),
    ("Хлорофитум хохлатый", "Chlorophytum comosum", 0, 1, 390, 30, 8, "partial", "moderate", 30, True, "Неприхотливое растение, очищающее воздух. Подходит для начинающих."),
    ("Замиокулькас", "Zamioculcas zamiifolia", 0, 1, 1590, 12, 4, "shade", "rare", 55, False, "«Долларовое дерево». Переносит тень и редкий полив."),
    ("Сансевиерия «Щучий хвост»", "Sansevieria trifasciata", 2, 1, 790, 20, 5, "shade", "rare", 50, False, "Очень выносливое растение, подходит для офиса и спальни."),
    ("Орхидея фаленопсис", "Phalaenopsis", 1, 0, 1490, 18, 5, "partial", "moderate", 45, True, "Крупноцветковая орхидея. Цветёт несколько месяцев в году."),
    ("Фиалка узамбарская", "Saintpaulia ionantha", 1, 1, 290, 40, 10, "partial", "moderate", 15, True, "Компактное цветущее растение для подоконника."),
    ("Герань (пеларгония)", "Pelargonium zonale", 1, 2, 450, 25, 6, "sun", "moderate", 35, False, "Яркое цветущее растение, любит солнце и свежий воздух."),
    ("Алоэ вера", "Aloe vera", 2, 1, 590, 22, 5, "sun", "rare", 40, False, "Лекарственный суккулент. Требует яркого света и редкого полива."),
    ("Хавортия полосатая", "Haworthiopsis attenuata", 2, 1, 350, 28, 6, "partial", "rare", 12, True, "Миниатюрный суккулент с полосатыми листьями."),
    ("Эхеверия", "Echeveria elegans", 2, 1, 320, 3, 5, "sun", "rare", 10, True, "Розеточный суккулент. Остаток ниже критического — пример для отчёта."),
    ("Арека (пальма)", "Dypsis lutescens", 4, 0, 2990, 7, 3, "partial", "abundant", 120, True, "Пышная пальма с перистыми листьями. Безопасна для кошек и собак."),
    ("Калатея Макоя", "Calathea makoyana", 0, 0, 990, 11, 4, "shade", "abundant", 40, True, "Растение с узорчатыми листьями; любит влажный воздух."),
    ("Гортензия метельчатая", "Hydrangea paniculata", 3, 2, 1790, 16, 4, "partial", "abundant", 90, False, "Садовый кустарник с крупными соцветиями."),
    ("Лаванда узколистная", "Lavandula angustifolia", 3, 2, 650, 35, 8, "sun", "rare", 50, False, "Ароматный кустарник, любит солнце и лёгкие почвы."),
]


class Command(BaseCommand):
    help = "Создает категории, поставщиков, растения и тестовых пользователей"

    def handle(self, *args, **options):
        cats = [Category.objects.get_or_create(name=n)[0] for n in CATEGORIES]
        sups = [Supplier.objects.get_or_create(name=n, defaults={"city": c, "phone": p, "email": e})[0]
                for n, c, p, e in SUPPLIERS]

        admin = self._user("admin", "Admin12345!", "Иванов", "Сергей", Profile.Role.ADMIN,
                           "+79160000001", position="Администратор", salary=75000, superuser=True)
        seller = self._user("seller", "Seller12345!", "Петрова", "Анна", Profile.Role.SELLER,
                            "+79160000002", position="Продавец-консультант", salary=45000)
        self._user("customer", "Customer12345!", "Смирнова", "Мария", Profile.Role.CUSTOMER,
                   "+79160000003", birth=date(1998, 5, 14), address="г. Москва, ул. Садовая, д. 5, кв. 12")

        created = 0
        for (name, latin, cat, sup, price, qty, min_q, light, water, height, pet, desc) in PLANTS:
            plant, is_new = Plant.objects.get_or_create(name=name, defaults=dict(
                latin_name=latin, category=cats[cat], supplier=sups[sup], price=price,
                quantity=0, min_quantity=min_q, light=light, watering=water,
                height_cm=height, pet_safe=pet, description=desc))
            if is_new:
                # начальный остаток вносится приходной операцией, как в реальном учете
                StockMovement.objects.create(plant=plant, kind=StockMovement.Kind.INCOME, quantity=qty,
                                             supplier=sups[sup], employee=admin, comment="Начальный остаток")
                created += 1
        self.stdout.write(self.style.SUCCESS(f"Готово. Добавлено растений: {created}."))
        self.stdout.write("Чтобы добавить фото растений: python manage.py fetch_photos")
        self.stdout.write("Тестовые учетные записи: admin / Admin12345!, seller / Seller12345!, customer / Customer12345!")

    def _user(self, username, password, last, first, role, phone, position="", salary=None,
              birth=None, address="", superuser=False):
        user, created = User.objects.get_or_create(username=username, defaults={
            "last_name": last, "first_name": first, "email": f"{username}@example.com"})
        if created:
            user.set_password(password)
            if superuser:
                user.is_superuser = user.is_staff = True
            user.save()
        profile = user.profile
        profile.role, profile.phone, profile.position = role, phone, position
        profile.salary, profile.birth_date, profile.address = salary, birth, address
        profile.save()
        return user
