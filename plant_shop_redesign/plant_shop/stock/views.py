from django.contrib import messages
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView

from accounts.permissions import STAFF_ROLES, RoleRequiredMixin, role_required
from catalog.models import Plant
from orders.models import Order, OrderItem

from .forms import StockMovementForm
from .models import StockMovement


@role_required(*STAFF_ROLES)
def dashboard(request):
    """Сводка для сотрудников: заказы, критические остатки, продажи."""
    revenue_expr = ExpressionWrapper(F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=14, decimal_places=2))
    sold = OrderItem.objects.exclude(order__status=Order.Status.CANCELLED)
    top = (sold.values("plant__name")
           .annotate(total_qty=Sum("quantity"), revenue=Sum(revenue_expr))
           .order_by("-total_qty")[:5])
    revenue = sold.aggregate(total=Sum(revenue_expr))["total"] or 0
    low_stock = [p for p in Plant.objects.filter(is_active=True).order_by("quantity") if p.is_low_stock]
    return render(request, "stock/dashboard.html", {
        "new_orders": Order.objects.filter(status=Order.Status.PROCESSING).count(),
        "orders_total": Order.objects.count(),
        "plants_total": Plant.objects.filter(is_active=True).count(),
        "low_stock": low_stock,
        "top": top,
        "revenue": revenue,
    })


class MovementListView(RoleRequiredMixin, ListView):
    allowed_roles = STAFF_ROLES
    model = StockMovement
    template_name = "stock/movements.html"
    context_object_name = "movements"
    paginate_by = 30

    def get_queryset(self):
        qs = StockMovement.objects.select_related("plant", "supplier", "employee")
        kind = self.request.GET.get("kind")
        if kind in dict(StockMovement.Kind.choices):
            qs = qs.filter(kind=kind)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx.update(kinds=StockMovement.Kind.choices, current_kind=self.request.GET.get("kind", ""),
                   querystring=params.urlencode())
        return ctx


class MovementCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = STAFF_ROLES
    model = StockMovement
    form_class = StockMovementForm
    template_name = "form.html"
    success_url = reverse_lazy("stock:movements")
    extra_context = {"title": "Новая складская операция", "cancel_url": "stock:movements"}

    def get_initial(self):
        initial = super().get_initial()
        plant = self.request.GET.get("plant")
        if plant and plant.isdigit():
            initial["plant"] = int(plant)
        return initial

    def form_valid(self, form):
        form.instance.employee = self.request.user
        messages.success(self.request, "Операция проведена, остаток обновлен.")
        return super().form_valid(form)


@role_required(*STAFF_ROLES)
def low_stock(request):
    plants = [p for p in Plant.objects.select_related("category", "supplier").order_by("quantity") if p.is_low_stock]
    return render(request, "stock/low_stock.html", {"plants": plants})
