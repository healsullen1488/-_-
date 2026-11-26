from django import forms

from accounts.forms import BootstrapMixin

from .models import Category, Plant, Supplier

MAX_PHOTO_MB = 8


class PlantForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Plant
        fields = [
            "name", "latin_name", "category", "supplier", "description", "price",
            "quantity", "min_quantity", "light", "watering", "height_cm",
            "pet_safe", "photo", "is_active",
        ]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price <= 0:
            raise forms.ValidationError("Цена должна быть больше нуля.")
        return price


class CategoryForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name"]


class SupplierForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["name", "phone", "email", "city"]


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """Поле загрузки нескольких изображений; каждое файл проверяется как картинка."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data]
        cleaned = []
        for f in files:
            if f is None:
                continue
            if f.size > MAX_PHOTO_MB * 1024 * 1024:
                raise forms.ValidationError(f"Файл «{f.name}» больше {MAX_PHOTO_MB} МБ.")
            cleaned.append(super().clean(f, initial))
        if not cleaned and self.required:
            raise forms.ValidationError("Выберите хотя бы один файл.")
        return cleaned


class PhotoUploadForm(BootstrapMixin, forms.Form):
    images = MultipleImageField(label="Фотографии (можно выбрать несколько)")
    credit = forms.CharField(label="Автор / источник (необязательно)", max_length=255, required=False)
