from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("cart/", views.cart_detail, name="cart"),
    path("cart/add/<int:plant_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:plant_id>/", views.cart_update, name="cart_update"),
    path("cart/remove/<int:plant_id>/", views.cart_remove, name="cart_remove"),
    path("cart/clear/", views.cart_clear, name="cart_clear"),
    path("checkout/", views.checkout, name="checkout"),
    path("my/", views.my_orders, name="my_orders"),
    path("manage/", views.orders_manage, name="manage"),
    path("<int:pk>/", views.order_detail, name="detail"),
    path("<int:pk>/receipt/", views.order_receipt, name="receipt"),
    path("<int:pk>/cancel/", views.order_cancel, name="cancel"),
    path("<int:pk>/status/", views.order_set_status, name="set_status"),
]
