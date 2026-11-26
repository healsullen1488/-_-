from django.urls import path

from . import views

app_name = "stock"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("movements/", views.MovementListView.as_view(), name="movements"),
    path("movements/add/", views.MovementCreateView.as_view(), name="movement_add"),
    path("low/", views.low_stock, name="low_stock"),
]
