from django.contrib import admin

from .models import StockMovement


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("plant", "kind", "quantity", "employee", "created_at")
    list_filter = ("kind",)
