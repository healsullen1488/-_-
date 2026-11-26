from django import forms

from accounts.forms import BootstrapMixin

from .models import StockMovement


class StockMovementForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = StockMovement
        fields = ["plant", "kind", "quantity", "supplier", "comment"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # продажи оформляются только через заказы
        self.fields["kind"].choices = [c for c in StockMovement.Kind.choices if c[0] != StockMovement.Kind.SALE]

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity < 1:
            raise forms.ValidationError("Количество должно быть не меньше 1.")
        return quantity

    def clean(self):
        data = super().clean()
        plant, kind, quantity = data.get("plant"), data.get("kind"), data.get("quantity")
        if plant and kind == StockMovement.Kind.WRITEOFF and quantity and quantity > plant.quantity:
            self.add_error("quantity", f"Нельзя списать больше остатка ({plant.quantity} шт.).")
        return data
