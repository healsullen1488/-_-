from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "phone", "position")
    list_filter = ("role",)
    search_fields = ("user__last_name", "user__username", "phone")
