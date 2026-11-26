from django import forms
from django.contrib.auth import get_user_model

from accounts.forms import BootstrapMixin
from accounts.models import Profile

from .models import Order

User = get_user_model()


class CustomerChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, user):
        phone = user.profile.phone or "без телефона"
        return f"{user.last_name} {user.first_name} ({phone})"


class CheckoutForm(BootstrapMixin, forms.Form):
    delivery_address = forms.CharField(label="Адрес доставки", max_length=255)
    payment_method = forms.ChoiceField(label="Способ оплаты", choices=Order.Payment.choices)

    def __init__(self, *args, is_seller=False, **kwargs):
        super().__init__(*args, **kwargs)
        if is_seller:
            # продавец оформляет заказ от имени выбранного клиента
            self.fields["customer"] = CustomerChoiceField(
                label="Клиент",
                queryset=User.objects.filter(profile__role=Profile.Role.CUSTOMER, is_active=True)
                .select_related("profile").order_by("last_name"),
            )
            self.order_fields(["customer", "delivery_address", "payment_method"])
            self.fields["customer"].widget.attrs["class"] = "form-select"
