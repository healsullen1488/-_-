# Учет растений — программный модуль (Django)

Веб-приложение для магазина/питомника растений: каталог, корзина, заказы,
складской учет, три роли (клиент, продавец-консультант, администратор).

**Стек:** Python 3.10+, Django 5, Bootstrap 5 (CDN), SQLite.

## Запуск

```bash
python -m venv venv
venv\Scripts\activate          # Windows   (Linux/macOS: source venv/bin/activate)
pip install -r requirements.txt

python manage.py makemigrations accounts catalog stock orders
python manage.py migrate
python manage.py seed_demo          # демо-данные и тестовые пользователи
python manage.py fetch_photos       # фото растений с Wikimedia Commons (нужен интернет)
python manage.py runserver
```
Открыть: http://127.0.0.1:8000/

Тесты: `python manage.py test`

## Тестовые учетные записи (создает seed_demo)

| Роль | Логин | Пароль |
|---|---|---|
| Администратор | admin | Admin12345! |
| Продавец-консультант | seller | Seller12345! |
| Клиент | customer | Customer12345! |

Для просмотра с телефона в той же сети: `python manage.py runserver 0.0.0.0:8000`
и добавить IP компьютера в переменную `DJANGO_ALLOWED_HOSTS`.

## Фотографии растений

* `python manage.py fetch_photos` скачивает по 4 свободных фото на растение с Wikimedia Commons
  (по латинскому названию), сохраняет автора и лицензию; они показываются на странице растения.
  Параметры: `--per-plant 5`, `--only Фикус`, `--force` (заменить загруженные).
* Свои фото без интернета: папка `photos/<Название растения>/1.jpg, 2.jpg ...`, затем
  `python manage.py fetch_photos --dir photos`.
* Сотрудники могут загружать, удалять и выбирать главное фото на странице «Растения» → «Фото».
* В карточке каталога фото переключаются наведением мыши (на телефоне – свайпом), на странице
  растения – карусель со стрелками и миниатюрами. Значок ♡ добавляет в «Избранное» (хранится в браузере).
