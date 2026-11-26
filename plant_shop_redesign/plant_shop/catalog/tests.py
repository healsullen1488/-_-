from django.test import TestCase
from django.urls import reverse

from accounts.test_utils import make_user

from .models import Category, Plant


def make_plant(name="Фикус", price=1000, quantity=5, **kw):
    category, _ = Category.objects.get_or_create(name="Комнатные")
    return Plant.objects.create(name=name, category=category, price=price, quantity=quantity, **kw)


class CatalogTests(TestCase):
    def test_search_is_case_insensitive_for_cyrillic(self):
        make_plant("Фикус Бенджамина")
        make_plant("Монстера")
        resp = self.client.get(reverse("catalog:list"), {"q": "фикус"})
        self.assertEqual([p.name for p in resp.context["plants"]], ["Фикус Бенджамина"])

    def test_inactive_plants_hidden(self):
        make_plant("Скрытое", is_active=False)
        resp = self.client.get(reverse("catalog:list"))
        self.assertEqual(len(resp.context["plants"]), 0)

    def test_price_filter(self):
        make_plant("Дешёвое", price=300)
        make_plant("Дорогое", price=3000)
        resp = self.client.get(reverse("catalog:list"), {"price_max": "500"})
        self.assertEqual([p.name for p in resp.context["plants"]], ["Дешёвое"])

    def test_low_stock_flag(self):
        self.assertTrue(make_plant("Мало", quantity=2, min_quantity=3).is_low_stock)
        self.assertFalse(make_plant("Много", quantity=10, min_quantity=3).is_low_stock)

    def test_customer_cannot_manage_plants(self):
        make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.assertEqual(self.client.get(reverse("catalog:manage")).status_code, 403)

    def test_seller_adds_plant(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        category = Category.objects.create(name="Суккуленты")
        resp = self.client.post(reverse("catalog:plant_add"), {
            "name": "Алоэ", "category": category.pk, "price": "590", "quantity": 4, "min_quantity": 2,
            "light": "sun", "watering": "rare", "is_active": "on",
        })
        self.assertRedirects(resp, reverse("catalog:manage"))
        self.assertTrue(Plant.objects.filter(name="Алоэ").exists())

    def test_negative_price_rejected(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        category = Category.objects.create(name="Суккуленты")
        resp = self.client.post(reverse("catalog:plant_add"), {
            "name": "Алоэ", "category": category.pk, "price": "-5", "quantity": 4, "min_quantity": 2,
            "light": "sun", "watering": "rare",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Plant.objects.filter(name="Алоэ").exists())


# ---------- галерея фотографий ----------
import io
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image

from .management.commands.fetch_photos import pick_images
from .models import PlantImage


def png_file(name="a.png", size=(40, 40)):
    buf = io.BytesIO()
    Image.new("RGB", size, (30, 120, 60)).save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class GalleryTests(TestCase):
    def setUp(self):
        self.plant = make_plant("Фикус")

    def test_gallery_urls_empty_without_photos(self):
        self.assertEqual(self.plant.gallery_urls, [])
        self.assertIsNone(self.plant.cover_url)

    def test_staff_uploads_several_photos(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        resp = self.client.post(reverse("catalog:plant_photos", args=[self.plant.pk]),
                                {"action": "upload", "images": [png_file("1.png"), png_file("2.png")]})
        self.assertRedirects(resp, reverse("catalog:plant_photos", args=[self.plant.pk]))
        self.assertEqual(self.plant.images.count(), 2)
        self.assertEqual(len(Plant.objects.get(pk=self.plant.pk).gallery_urls), 2)

    def test_non_image_rejected(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        self.client.post(reverse("catalog:plant_photos", args=[self.plant.pk]), {"action": "upload", "images": [bad]})
        self.assertEqual(self.plant.images.count(), 0)

    def test_limit_of_photos(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        files = [png_file(f"{i}.png") for i in range(9)]
        self.client.post(reverse("catalog:plant_photos", args=[self.plant.pk]), {"action": "upload", "images": files})
        self.assertEqual(self.plant.images.count(), 0)

    def test_make_cover_and_delete(self):
        make_user("sel", "seller")
        self.client.login(username="sel", password="Test12345!")
        url = reverse("catalog:plant_photos", args=[self.plant.pk])
        self.client.post(url, {"action": "upload", "images": [png_file("1.png"), png_file("2.png")]})
        second = self.plant.images.all()[1]
        self.client.post(url, {"action": "cover", "image_id": second.pk})
        self.assertEqual(self.plant.images.first().pk, second.pk)
        self.client.post(url, {"action": "delete", "image_id": second.pk})
        self.assertEqual(self.plant.images.count(), 1)

    def test_customer_cannot_manage_photos(self):
        make_user("cust", "customer")
        self.client.login(username="cust", password="Test12345!")
        self.assertEqual(self.client.get(reverse("catalog:plant_photos", args=[self.plant.pk])).status_code, 403)

    def test_catalog_card_renders_all_slides(self):
        PlantImage.objects.create(plant=self.plant, image=png_file("1.png"), sort_order=0)
        PlantImage.objects.create(plant=self.plant, image=png_file("2.png"), sort_order=1)
        html = self.client.get(reverse("catalog:list")).content.decode()
        self.assertEqual(html.count('class="pc-slide'), 2)

    def test_favorites_page_lists_plants(self):
        resp = self.client.get(reverse("catalog:favorites"), {"ids": f"{self.plant.pk},abc"})
        self.assertEqual([p.pk for p in resp.context["plants"]], [self.plant.pk])


class FetchPhotosParserTests(TestCase):
    @staticmethod
    def page(index, title, mime="image/jpeg", w=1200, h=900, lic="CC BY-SA 4.0"):
        return {"index": index, "title": title, "imageinfo": [{
            "mime": mime, "width": w, "height": h, "thumburl": f"https://x/{index}.jpg",
            "descriptionurl": f"https://c/{index}",
            "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": "<a>Ivan</a>"}}}]}

    def test_filters_and_orders(self):
        data = {"query": {"pages": {
            "1": self.page(2, "File:Ficus benjamina.jpg"),
            "2": self.page(1, "File:Ficus map.jpg"),                    # карта – отбрасывается
            "3": self.page(3, "File:Ficus small.jpg", w=300, h=300),    # слишком маленькое
            "4": self.page(4, "File:Ficus nc.jpg", lic="CC BY-NC 4.0"), # некоммерческая лицензия
            "5": self.page(5, "File:Ficus svg.svg", mime="image/svg+xml"),
            "6": self.page(6, "File:Ficus pot.jpg", lic="CC0"),
        }}}
        picked = pick_images(data, limit=5)
        self.assertEqual([p["url"] for p in picked], ["https://x/2.jpg", "https://x/6.jpg"])
        self.assertIn("Ivan", picked[0]["credit"])

    def test_limit(self):
        data = {"query": {"pages": {str(i): self.page(i, f"File:p{i}.jpg") for i in range(1, 8)}}}
        self.assertEqual(len(pick_images(data, limit=3)), 3)
