from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator

from .models import Profile

User = get_user_model()

phone_validator = RegexValidator(
    r"^\+?\d{10,15}$", "Введите телефон в формате +79991234567 (10–15 цифр)."
)
DATE_WIDGET = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class BootstrapMixin:
    """Добавляет CSS-классы Bootstrap всем виджетам формы."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css = "form-select"
            else:
                css = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {css}".strip()


class LoginForm(BootstrapMixin, AuthenticationForm):
    username = forms.CharField(label="Логин")
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput)


class RegisterForm(BootstrapMixin, UserCreationForm):
    middle_name = forms.CharField(label="Отчество", max_length=50, required=False)
    phone = forms.CharField(label="Телефон", max_length=20, validators=[phone_validator])
    birth_date = forms.DateField(label="Дата рождения", required=False, widget=DATE_WIDGET)

    field_order = [
        "last_name", "first_name", "middle_name", "birth_date",
        "phone", "email", "username", "password1", "password2",
    ]

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "last_name", "first_name", "email")
        labels = {"username": "Логин", "last_name": "Фамилия", "first_name": "Имя", "email": "Почта"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("last_name", "first_name", "email"):
            self.fields[name].required = True
        self.fields["password1"].label = "Пароль"
        self.fields["password2"].label = "Повтор пароля"

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if Profile.objects.filter(phone=phone).exists():
            raise forms.ValidationError("Номер телефона уже зарегистрирован.")
        return phone

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Почта уже зарегистрирована.")
        return email

    def save(self, commit=True):
        user = super().save(commit=True)
        profile = user.profile  # создан сигналом post_save
        profile.role = Profile.Role.CUSTOMER
        profile.middle_name = self.cleaned_data["middle_name"]
        profile.phone = self.cleaned_data["phone"]
        profile.birth_date = self.cleaned_data["birth_date"]
        profile.save()
        return user


class CabinetForm(BootstrapMixin, forms.Form):
    """Редактирование личных данных (личный кабинет и правка клиента администратором)."""

    last_name = forms.CharField(label="Фамилия", max_length=150)
    first_name = forms.CharField(label="Имя", max_length=150)
    middle_name = forms.CharField(label="Отчество", max_length=50, required=False)
    email = forms.EmailField(label="Почта")
    phone = forms.CharField(label="Телефон", max_length=20, validators=[phone_validator])
    birth_date = forms.DateField(label="Дата рождения", required=False, widget=DATE_WIDGET)
    address = forms.CharField(label="Адрес", max_length=255, required=False)

    def __init__(self, *args, user, **kwargs):
        self.user = user
        profile = user.profile
        kwargs.setdefault("initial", {
            "last_name": user.last_name,
            "first_name": user.first_name,
            "middle_name": profile.middle_name,
            "email": user.email,
            "phone": profile.phone,
            "birth_date": profile.birth_date,
            "address": profile.address,
        })
        super().__init__(*args, **kwargs)

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if Profile.objects.filter(phone=phone).exclude(user=self.user).exists():
            raise forms.ValidationError("Номер телефона уже используется.")
        return phone

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError("Почта уже используется.")
        return email

    def save(self):
        data = self.cleaned_data
        user = self.user
        user.last_name = data["last_name"]
        user.first_name = data["first_name"]
        user.email = data["email"]
        user.save()
        profile = user.profile
        profile.middle_name = data["middle_name"]
        profile.phone = data["phone"]
        profile.birth_date = data["birth_date"]
        profile.address = data["address"]
        profile.save()
        return user


class EmployeeForm(BootstrapMixin, forms.Form):
    """Добавление и редактирование сотрудников (только для администратора)."""

    ROLE_CHOICES = [
        (Profile.Role.SELLER, "Продавец-консультант"),
        (Profile.Role.ADMIN, "Администратор"),
    ]

    last_name = forms.CharField(label="Фамилия", max_length=150)
    first_name = forms.CharField(label="Имя", max_length=150)
    middle_name = forms.CharField(label="Отчество", max_length=50, required=False)
    birth_date = forms.DateField(label="Дата рождения", required=False, widget=DATE_WIDGET)
    phone = forms.CharField(label="Телефон", max_length=20, validators=[phone_validator])
    email = forms.EmailField(label="Почта", required=False)
    role = forms.ChoiceField(label="Роль", choices=ROLE_CHOICES)
    position = forms.CharField(label="Должность", max_length=50)
    salary = forms.DecimalField(label="Зарплата, руб.", max_digits=10, decimal_places=2, min_value=0)
    username = forms.CharField(label="Логин", max_length=150)
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput, required=False)

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        if user is not None:
            p = user.profile
            kwargs.setdefault("initial", {
                "last_name": user.last_name, "first_name": user.first_name,
                "middle_name": p.middle_name, "birth_date": p.birth_date,
                "phone": p.phone, "email": user.email, "role": p.role,
                "position": p.position, "salary": p.salary, "username": user.username,
            })
        super().__init__(*args, **kwargs)
        if user is None:
            self.fields["password"].required = True
        else:
            self.fields["password"].help_text = "Оставьте пустым, чтобы не менять пароль."

    def clean_username(self):
        username = self.cleaned_data["username"]
        qs = User.objects.filter(username=username)
        if self.user is not None:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("Логин уже существует.")
        return username

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        qs = Profile.objects.filter(phone=phone)
        if self.user is not None:
            qs = qs.exclude(user=self.user)
        if qs.exists():
            raise forms.ValidationError("Номер телефона уже используется.")
        return phone

    def clean_password(self):
        password = self.cleaned_data["password"]
        if password:
            validate_password(password)
        return password

    def save(self):
        d = self.cleaned_data
        if self.user is None:
            user = User.objects.create_user(username=d["username"], password=d["password"])
        else:
            user = self.user
            user.username = d["username"]
            if d["password"]:
                user.set_password(d["password"])
        user.last_name, user.first_name, user.email = d["last_name"], d["first_name"], d["email"]
        user.save()
        p = user.profile
        p.role = d["role"]
        p.middle_name = d["middle_name"]
        p.birth_date = d["birth_date"]
        p.phone = d["phone"]
        p.position = d["position"]
        p.salary = d["salary"]
        p.save()
        return user
