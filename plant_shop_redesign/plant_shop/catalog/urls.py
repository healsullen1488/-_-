from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.PlantListView.as_view(), name="list"),
    path("plant/<int:pk>/", views.PlantDetailView.as_view(), name="detail"),
    path("favorites/", views.favorites, name="favorites"),
    path("manage/plants/<int:pk>/photos/", views.plant_photos, name="plant_photos"),
    path("manage/plants/", views.PlantManageView.as_view(), name="manage"),
    path("manage/plants/add/", views.PlantCreateView.as_view(), name="plant_add"),
    path("manage/plants/<int:pk>/edit/", views.PlantUpdateView.as_view(), name="plant_edit"),
    path("manage/plants/<int:pk>/delete/", views.PlantDeleteView.as_view(), name="plant_delete"),
    path("manage/categories/", views.CategoryListView.as_view(), name="categories"),
    path("manage/categories/add/", views.CategoryCreateView.as_view(), name="category_add"),
    path("manage/categories/<int:pk>/edit/", views.CategoryUpdateView.as_view(), name="category_edit"),
    path("manage/categories/<int:pk>/delete/", views.CategoryDeleteView.as_view(), name="category_delete"),
    path("manage/suppliers/", views.SupplierListView.as_view(), name="suppliers"),
    path("manage/suppliers/add/", views.SupplierCreateView.as_view(), name="supplier_add"),
    path("manage/suppliers/<int:pk>/edit/", views.SupplierUpdateView.as_view(), name="supplier_edit"),
    path("manage/suppliers/<int:pk>/delete/", views.SupplierDeleteView.as_view(), name="supplier_delete"),
]
