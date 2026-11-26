from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from accounts.permissions import STAFF_ROLES, RoleRequiredMixin

from django.shortcuts import get_object_or_404, render

from accounts.permissions import role_required

from .forms import CategoryForm, PhotoUploadForm, PlantForm, SupplierForm
from .models import Category, Plant, PlantImage, Supplier

MAX_PHOTOS = 8


# ---------- Публичный каталог ----------

class PlantListView(ListView):
    model = Plant
    template_name = "catalog/list.html"
    context_object_name = "plants"
    paginate_by = 9
    SORTS = {"name": "name", "-name": "-name", "price": "price", "-price": "-price", "new": "-created_at"}

    @staticmethod
    def _decimal(value):
        try:
            number = Decimal(value)
        except (InvalidOperation, TypeError):
            return None
        return number if number.is_finite() else None

    def get_queryset(self):
        g = self.request.GET
        qs = Plant.objects.filter(is_active=True).select_related("category").prefetch_related("images")
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(search_text__contains=q.casefold())
        if g.get("category", "").isdigit():
            qs = qs.filter(category_id=int(g["category"]))
        if g.get("light") in dict(Plant.Light.choices):
            qs = qs.filter(light=g["light"])
        if g.get("pet_safe") == "1":
            qs = qs.filter(pet_safe=True)
        if g.get("in_stock") == "1":
            qs = qs.filter(quantity__gt=0)
        price_min, price_max = self._decimal(g.get("price_min")), self._decimal(g.get("price_max"))
        if price_min is not None:
            qs = qs.filter(price__gte=price_min)
        if price_max is not None:
            qs = qs.filter(price__lte=price_max)
        return qs.order_by(self.SORTS.get(g.get("sort", "name"), "name"))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx.update(
            categories=Category.objects.all(),
            light_choices=Plant.Light.choices,
            querystring=params.urlencode(),
            filters=self.request.GET,
        )
        return ctx


class PlantDetailView(DetailView):
    model = Plant
    template_name = "catalog/detail.html"
    context_object_name = "plant"

    def get_queryset(self):
        return Plant.objects.filter(is_active=True).select_related("category", "supplier").prefetch_related("images")


# ---------- Управление растениями (персонал) ----------

class SafeDeleteMixin:
    """Если объект связан с другими данными, вместо удаления скрывает его (is_active=False)."""

    protected_message = "Нельзя удалить: объект используется в других данных."

    def form_valid(self, form):
        obj = self.get_object()
        try:
            response = super().form_valid(form)
        except ProtectedError:
            if hasattr(obj, "is_active"):
                obj.is_active = False
                obj.save(update_fields=["is_active"])
                messages.warning(self.request, "Растение есть в заказах или складском учете, поэтому оно скрыто из каталога.")
            else:
                messages.error(self.request, self.protected_message)
            return redirect(self.success_url)
        messages.success(self.request, "Запись удалена.")
        return response


class StaffMixin(RoleRequiredMixin):
    allowed_roles = STAFF_ROLES


class PlantManageView(StaffMixin, ListView):
    model = Plant
    template_name = "catalog/manage.html"
    context_object_name = "plants"
    paginate_by = 20

    def get_queryset(self):
        g = self.request.GET
        qs = Plant.objects.select_related("category").prefetch_related("images").order_by("name")
        q = g.get("q", "").strip()
        if q:
            qs = qs.filter(search_text__contains=q.casefold())
        if g.get("category", "").isdigit():
            qs = qs.filter(category_id=int(g["category"]))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx.update(categories=Category.objects.all(), querystring=params.urlencode(), filters=self.request.GET)
        return ctx


class PlantCreateView(StaffMixin, CreateView):
    model = Plant
    form_class = PlantForm
    template_name = "form.html"
    success_url = reverse_lazy("catalog:manage")
    extra_context = {"title": "Добавление растения", "cancel_url": "catalog:manage"}

    def form_valid(self, form):
        messages.success(self.request, "Растение добавлено.")
        return super().form_valid(form)


class PlantUpdateView(StaffMixin, UpdateView):
    model = Plant
    form_class = PlantForm
    template_name = "form.html"
    success_url = reverse_lazy("catalog:manage")
    extra_context = {"title": "Изменение растения", "cancel_url": "catalog:manage"}

    def form_valid(self, form):
        messages.success(self.request, "Данные растения обновлены.")
        return super().form_valid(form)


class PlantDeleteView(StaffMixin, SafeDeleteMixin, DeleteView):
    model = Plant
    template_name = "confirm_delete.html"
    success_url = reverse_lazy("catalog:manage")
    extra_context = {"cancel_url": "catalog:manage"}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["object_title"] = self.object.name
        return ctx


# ---------- Справочники: категории и поставщики ----------

class DictionaryListView(StaffMixin, ListView):
    template_name = "catalog/dictionary_list.html"
    title = ""
    headers = ()
    add_name = edit_name = delete_name = ""

    def row(self, obj):
        raise NotImplementedError

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            title=self.title, headers=self.headers,
            add_name=self.add_name, edit_name=self.edit_name, delete_name=self.delete_name,
            rows=[(o, self.row(o)) for o in ctx["object_list"]],
        )
        return ctx


class CategoryListView(DictionaryListView):
    model = Category
    title = "Категории растений"
    headers = ("Название", "Растений")
    add_name, edit_name, delete_name = "catalog:category_add", "catalog:category_edit", "catalog:category_delete"

    def row(self, obj):
        return [obj.name, obj.plants.count()]


class SupplierListView(DictionaryListView):
    model = Supplier
    title = "Поставщики"
    headers = ("Название", "Город", "Телефон", "Почта")
    add_name, edit_name, delete_name = "catalog:supplier_add", "catalog:supplier_edit", "catalog:supplier_delete"

    def row(self, obj):
        return [obj.name, obj.city, obj.phone, obj.email]


class CategoryCreateView(StaffMixin, CreateView):
    model, form_class, template_name = Category, CategoryForm, "form.html"
    success_url = reverse_lazy("catalog:categories")
    extra_context = {"title": "Добавление категории", "cancel_url": "catalog:categories"}


class CategoryUpdateView(StaffMixin, UpdateView):
    model, form_class, template_name = Category, CategoryForm, "form.html"
    success_url = reverse_lazy("catalog:categories")
    extra_context = {"title": "Изменение категории", "cancel_url": "catalog:categories"}


class CategoryDeleteView(StaffMixin, SafeDeleteMixin, DeleteView):
    model, template_name = Category, "confirm_delete.html"
    success_url = reverse_lazy("catalog:categories")
    protected_message = "Нельзя удалить категорию, в которой есть растения."
    extra_context = {"cancel_url": "catalog:categories"}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["object_title"] = self.object.name
        return ctx


class SupplierCreateView(StaffMixin, CreateView):
    model, form_class, template_name = Supplier, SupplierForm, "form.html"
    success_url = reverse_lazy("catalog:suppliers")
    extra_context = {"title": "Добавление поставщика", "cancel_url": "catalog:suppliers"}


class SupplierUpdateView(StaffMixin, UpdateView):
    model, form_class, template_name = Supplier, SupplierForm, "form.html"
    success_url = reverse_lazy("catalog:suppliers")
    extra_context = {"title": "Изменение поставщика", "cancel_url": "catalog:suppliers"}


class SupplierDeleteView(StaffMixin, SafeDeleteMixin, DeleteView):
    model, template_name = Supplier, "confirm_delete.html"
    success_url = reverse_lazy("catalog:suppliers")
    extra_context = {"cancel_url": "catalog:suppliers"}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["object_title"] = self.object.name
        return ctx


# ---------- Избранное (список идентификаторов хранится в браузере) ----------

def favorites(request):
    ids = [int(x) for x in request.GET.get("ids", "").split(",") if x.strip().isdigit()][:100]
    plants = (Plant.objects.filter(pk__in=ids, is_active=True)
              .select_related("category").prefetch_related("images")) if ids else []
    return render(request, "catalog/favorites.html", {"plants": plants, "has_ids": bool(ids)})


# ---------- Фотографии растения (персонал) ----------

def _renumber(plant, first_id=None):
    """Нумерует фотографии заново; выбранная ставится первой (главное фото)."""
    images = list(plant.images.all())
    if first_id is not None:
        images.sort(key=lambda i: i.pk != first_id)
    for index, img in enumerate(images):
        if img.sort_order != index:
            img.sort_order = index
            img.save(update_fields=["sort_order"])


@role_required(*STAFF_ROLES)
def plant_photos(request, pk):
    plant = get_object_or_404(Plant, pk=pk)
    form = PhotoUploadForm()
    if request.method == "POST":
        action = request.POST.get("action")
        image_id = request.POST.get("image_id", "")
        if action in ("delete", "cover") and image_id.isdigit():
            img = get_object_or_404(PlantImage, pk=int(image_id), plant=plant)
            if action == "delete":
                img.image.delete(save=False)
                img.delete()
                _renumber(plant)
                messages.success(request, "Фото удалено.")
            else:
                _renumber(plant, first_id=img.pk)
                messages.success(request, "Фото назначено главным.")
            return redirect("catalog:plant_photos", pk=plant.pk)
        if action == "upload":
            form = PhotoUploadForm(request.POST, request.FILES)
            if form.is_valid():
                files = form.cleaned_data["images"]
                current = plant.images.count()
                if current + len(files) > MAX_PHOTOS:
                    form.add_error("images", f"Всего у растения может быть не более {MAX_PHOTOS} фото (сейчас {current}).")
                else:
                    for offset, f in enumerate(files):
                        PlantImage.objects.create(plant=plant, image=f, sort_order=current + offset,
                                                  credit=form.cleaned_data["credit"])
                    messages.success(request, f"Загружено фото: {len(files)}.")
                    return redirect("catalog:plant_photos", pk=plant.pk)
    return render(request, "catalog/plant_photos.html", {
        "plant": plant, "images": plant.images.all(), "form": form, "max_photos": MAX_PHOTOS,
    })
