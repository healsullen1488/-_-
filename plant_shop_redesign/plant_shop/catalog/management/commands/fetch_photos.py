"""Добавление фотографий растений.

Режим 1 (по умолчанию, нужен интернет): скачивает свободные фото с Wikimedia Commons
по латинскому названию растения и сохраняет автора и лицензию:

    python manage.py fetch_photos                 # по 4 фото для растений без фото
    python manage.py fetch_photos --per-plant 5 --only Фикус
    python manage.py fetch_photos --force         # заменить уже загруженные фото

Режим 2 (без интернета): взять свои файлы из папки, где подпапка = название растения:

    python manage.py fetch_photos --dir photos    # photos/Фикус Бенджамина/1.jpg, 2.jpg ...
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from catalog.models import Plant, PlantImage

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "PlantShopCourseProject/1.0 (educational project)"
BAD_WORDS = ("map", "distribution", "herbarium", "illustration", "drawing", "diagram", "plate", "logo",
             "icon", "stamp", "painting", "engraving", "lithograph", "scan", "book", "pdf")
LICENSE_OK = re.compile(r"^(CC BY|CC BY-SA|CC0|Public domain|PD)", re.IGNORECASE)
LICENSE_BAD = re.compile(r"\b(NC|ND)\b", re.IGNORECASE)


def strip_html(value):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value or "")).strip()


def pick_images(data, limit=4, exclude_urls=()):
    """Выбирает подходящие снимки из ответа API Commons (чистая функция, покрыта тестами)."""
    pages = (data.get("query") or {}).get("pages") or {}
    result = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [None])[0]
        if not info:
            continue
        title = page.get("title", "").lower()
        if any(word in title for word in BAD_WORDS):
            continue
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if info.get("width", 0) < 600 or info.get("height", 0) < 450:
            continue
        meta = info.get("extmetadata") or {}
        license_name = strip_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not LICENSE_OK.match(license_name) or LICENSE_BAD.search(license_name):
            continue
        url = info.get("thumburl") or info.get("url")
        if not url or url in exclude_urls:
            continue
        artist = strip_html((meta.get("Artist") or {}).get("value", "")) or "Wikimedia Commons"
        result.append({
            "url": url,
            "credit": f"{artist[:150]} · {license_name} · Wikimedia Commons",
            "source": info.get("descriptionurl", ""),
        })
        if len(result) >= limit:
            break
    return result


def commons_search(query):
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": 30,
        "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata", "iiurlwidth": 900,
    }
    request = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


class Command(BaseCommand):
    help = "Добавляет фотографии растениям (Wikimedia Commons или локальная папка)"

    def add_arguments(self, parser):
        parser.add_argument("--per-plant", type=int, default=4, help="Сколько фото на растение (по умолчанию 4)")
        parser.add_argument("--only", default="", help="Только растения, в названии которых есть эта строка")
        parser.add_argument("--force", action="store_true", help="Заменить уже загруженные фото")
        parser.add_argument("--dir", default="", help="Папка со своими фото (подпапка = название растения)")

    def handle(self, *args, **opts):
        plants = Plant.objects.all()
        if opts["only"]:
            needle = opts["only"].casefold()
            plants = [p for p in plants if needle in p.name.casefold()]
        if opts["dir"]:
            return self.from_directory(Path(opts["dir"]), plants)
        return self.from_commons(plants, opts["per_plant"], opts["force"])

    # ----- локальная папка -----
    def from_directory(self, root, plants):
        if not root.is_dir():
            self.stderr.write(self.style.ERROR(f"Папка не найдена: {root}"))
            return
        by_name = {p.name.casefold(): p for p in plants}
        by_id = {str(p.pk): p for p in plants}
        total = 0
        for folder in sorted(x for x in root.iterdir() if x.is_dir()):
            plant = by_name.get(folder.name.casefold()) or by_id.get(folder.name)
            if plant is None:
                self.stdout.write(f"Пропущена папка без растения: {folder.name}")
                continue
            files = sorted(f for f in folder.iterdir() if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"))
            start = plant.images.count()
            for i, f in enumerate(files):
                PlantImage.objects.create(plant=plant, sort_order=start + i, credit="Загружено вручную",
                                          image=ContentFile(f.read_bytes(), name=f"plant{plant.pk}_{start + i}{f.suffix.lower()}"))
                total += 1
            self.stdout.write(f"{plant.name}: добавлено {len(files)}")
        self.stdout.write(self.style.SUCCESS(f"Готово. Загружено фото: {total}."))

    # ----- Wikimedia Commons -----
    def from_commons(self, plants, per_plant, force):
        total = failed = 0
        for plant in plants:
            if plant.images.exists() and not force:
                self.stdout.write(f"{plant.name}: фото уже есть (используйте --force, чтобы заменить)")
                continue
            term = plant.latin_name or plant.name
            found, seen = [], set()
            try:
                for query in (f'"{term}"', f"{term} in pot", f"{term} plant"):
                    for item in pick_images(commons_search(query), per_plant - len(found), seen):
                        found.append(item)
                        seen.add(item["url"])
                    if len(found) >= per_plant:
                        break
                    time.sleep(1)
                downloaded = [(item, download(item["url"])) for item in found]
            except (urllib.error.URLError, OSError, ValueError) as exc:
                failed += 1
                self.stderr.write(self.style.WARNING(f"{plant.name}: не удалось скачать ({exc}). Проверьте интернет."))
                continue
            if not downloaded:
                self.stdout.write(self.style.WARNING(f"{plant.name}: подходящих свободных фото не найдено"))
                continue
            if force:
                for old in plant.images.all():
                    old.image.delete(save=False)
                    old.delete()
            for i, (item, content) in enumerate(downloaded):
                ext = Path(urllib.parse.urlparse(item["url"]).path).suffix.lower()
                ext = ext if ext in (".jpg", ".jpeg", ".png") else ".jpg"
                PlantImage.objects.create(plant=plant, sort_order=i, credit=item["credit"], source_url=item["source"],
                                          image=ContentFile(content, name=f"plant{plant.pk}_{i}{ext}"))
                total += 1
            self.stdout.write(self.style.SUCCESS(f"{plant.name}: добавлено {len(downloaded)}"))
            time.sleep(1)
        self.stdout.write(self.style.SUCCESS(f"Готово. Загружено фото: {total}.") + (f" Ошибок сети: {failed}." if failed else ""))
