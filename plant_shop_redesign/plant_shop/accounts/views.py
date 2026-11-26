from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CabinetForm, EmployeeForm, LoginForm, RegisterForm
from .models import Profile
from .permissions import ADMIN, CUSTOMER, SELLER, get_role, role_required

User = get_user_model()


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


class SiteLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    if request.user.is_authenticated:
        return redirect("catalog:list")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Регистрация успешна!")
        return redirect("catalog:list")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def cabinet(request):
    form = CabinetForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные сохранены.")
        return redirect("accounts:cabinet")
    return render(request, "accounts/cabinet.html", {
        "form": form,
        "can_delete": get_role(request.user) == CUSTOMER,
    })


@login_required
@require_POST
def delete_account(request):
    """Деактивация учетной записи (только для клиентов)."""
    if get_role(request.user) != CUSTOMER:
        messages.error(request, "Удалить учетную запись сотрудника может только администратор.")
        return redirect("accounts:cabinet")
    user = request.user
    logout(request)
    user.is_active = False
    user.save(update_fields=["is_active"])
    messages.success(request, "Учетная запись деактивирована.")
    return redirect("catalog:list")


# ---------- Управление сотрудниками (администратор) ----------

EMPLOYEE_SORTS = {
    "last_name": ("Фамилия (А–Я)", "user__last_name"),
    "-last_name": ("Фамилия (Я–А)", "-user__last_name"),
    "position": ("Должность", "position"),
    "-salary": ("Зарплата (по убыванию)", "-salary"),
    "salary": ("Зарплата (по возрастанию)", "salary"),
}

CUSTOMER_SORTS = {
    "last_name": ("Фамилия (А–Я)", "user__last_name"),
    "-last_name": ("Фамилия (Я–А)", "-user__last_name"),
    "-birth_date": ("Дата рождения (новые)", "-birth_date"),
    "birth_date": ("Дата рождения (старые)", "birth_date"),
}


def _contains(query, *values):
    """Поиск подстроки без учета регистра (SQLite не умеет это для кириллицы)."""
    query = query.casefold()
    return any(query in (str(v) if v is not None else "").casefold() for v in values)


@role_required(ADMIN)
def employees(request):
    sort = request.GET.get("sort", "last_name")
    if sort not in EMPLOYEE_SORTS:
        sort = "last_name"
    q = request.GET.get("q", "").strip()
    profiles = (Profile.objects.filter(role__in=[SELLER, ADMIN])
                .select_related("user").order_by(EMPLOYEE_SORTS[sort][1]))
    if q:
        profiles = [p for p in profiles if _contains(
            q, p.user.last_name, p.user.first_name, p.middle_name, p.position, p.phone, p.user.username)]
    return render(request, "accounts/employees.html", {
        "profiles": profiles, "q": q, "sort": sort,
        "sorts": [(k, v[0]) for k, v in EMPLOYEE_SORTS.items()],
    })


@role_required(ADMIN)
def employee_form(request, pk=None):
    user = None
    if pk is not None:
        user = get_object_or_404(User, pk=pk, profile__role__in=[SELLER, ADMIN])
    form = EmployeeForm(request.POST or None, user=user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные сотрудника обновлены!" if user else "Сотрудник добавлен.")
        return redirect("accounts:employees")
    return render(request, "form.html", {
        "form": form,
        "title": "Изменение сотрудника" if user else "Добавление сотрудника",
        "cancel_url": "accounts:employees",
    })


@role_required(ADMIN)
def employee_delete(request, pk):
    user = get_object_or_404(User, pk=pk, profile__role__in=[SELLER, ADMIN])
    if user == request.user:
        messages.error(request, "Нельзя удалить собственную учетную запись.")
        return redirect("accounts:employees")
    if request.method == "POST":
        try:
            user.delete()
            messages.success(request, "Сотрудник удален.")
        except ProtectedError:
            user.is_active = False
            user.save(update_fields=["is_active"])
            messages.warning(request, "Сотрудник связан с данными и был деактивирован.")
        return redirect("accounts:employees")
    return render(request, "confirm_delete.html", {
        "object_title": user.get_full_name() or user.username,
        "cancel_url": "accounts:employees",
    })


# ---------- Управление клиентами (администратор) ----------

@role_required(ADMIN)
def customers(request):
    sort = request.GET.get("sort", "last_name")
    if sort not in CUSTOMER_SORTS:
        sort = "last_name"
    q = request.GET.get("q", "").strip()
    profiles = (Profile.objects.filter(role=CUSTOMER)
                .select_related("user").order_by(CUSTOMER_SORTS[sort][1]))
    if q:
        profiles = [p for p in profiles if _contains(
            q, p.user.last_name, p.user.first_name, p.middle_name, p.phone, p.user.email)]
    return render(request, "accounts/customers.html", {
        "profiles": profiles, "q": q, "sort": sort,
        "sorts": [(k, v[0]) for k, v in CUSTOMER_SORTS.items()],
    })


@role_required(ADMIN)
def customer_edit(request, pk):
    user = get_object_or_404(User, pk=pk, profile__role=CUSTOMER)
    form = CabinetForm(request.POST or None, user=user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Данные клиента обновлены.")
        return redirect("accounts:customers")
    return render(request, "form.html", {
        "form": form, "title": "Изменение клиента", "cancel_url": "accounts:customers",
    })


@role_required(ADMIN)
def customer_delete(request, pk):
    user = get_object_or_404(User, pk=pk, profile__role=CUSTOMER)
    if request.method == "POST":
        if user.orders.exists():
            user.is_active = False
            user.save(update_fields=["is_active"])
            messages.warning(request, "У клиента есть заказы, поэтому учетная запись деактивирована.")
        else:
            user.delete()
            messages.success(request, "Клиент удален.")
        return redirect("accounts:customers")
    return render(request, "confirm_delete.html", {
        "object_title": user.get_full_name() or user.username,
        "cancel_url": "accounts:customers",
    })
