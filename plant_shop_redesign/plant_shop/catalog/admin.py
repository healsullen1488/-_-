from django.contrib import admin

from .models import Category, Plant, PlantImage, Supplier


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "city", "phone", "email")


class PlantImageInline(admin.TabularInline):
    model = PlantImage
    extra = 1


@admin.register(Plant)
class PlantAdmin(admin.ModelAdmin):
    inlines = [PlantImageInline]
    list_display = ("name", "category", "price", "quantity", "is_active")
    list_filter = ("category", "light", "is_active")
    search_fields = ("name", "latin_name")
