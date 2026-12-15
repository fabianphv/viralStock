from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Profile
from .geography import CommuneFormMixin
from .prices import REGIONS, filter_options


class SignupForm(UserCreationForm):
    email = forms.EmailField(label="Correo electrónico", max_length=254)

    class Meta(UserCreationForm.Meta):
        fields = ("username", "email")


class ProfileForm(CommuneFormMixin, forms.Form):
    region_field = "region_code"
    store_commune_name = False
    first_name = forms.CharField(label="Nombre", max_length=150, required=False)
    last_name = forms.CharField(label="Apellidos", max_length=150, required=False)
    email = forms.EmailField(label="Correo electrónico", max_length=254, required=False)
    region_code = forms.TypedChoiceField(label="Región preferida", coerce=int, empty_value=None, required=False)
    commune = forms.ChoiceField(required=False)
    theme = forms.ChoiceField(label="Apariencia", choices=Profile._meta.get_field("theme").choices)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["region_code"].choices = [("", "Sin región preferida"), *REGIONS.items()]


class SearchForm(forms.Form):
    q = forms.CharField(label="Producto", max_length=100, required=False)
    region = forms.TypedChoiceField(label="Región", coerce=int, empty_value=None, required=False)
    sector = forms.ChoiceField(label="Zona", required=False)
    outlet = forms.ChoiceField(label="Tipo de comercio", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        raw_region = self.data.get("region")
        region = next((code for code in REGIONS if str(code) == raw_region), None)
        options = filter_options(region)
        supported = options["regions"]
        choices = [(code, name if code in supported else f"{name} (sin cobertura ODEPA)")
                   for code, name in REGIONS.items()]
        self.fields["region"].choices = [("", "Todas las regiones cubiertas"), *choices]
        self.fields["sector"].choices = [("", "Todas las zonas"), *((value, value) for value in options["sectors"])]
        self.fields["outlet"].choices = [("", "Todos los comercios"), *((value, value) for value in options["outlets"])]
        self.fields["region"].widget.attrs["data-region-filter"] = ""


class QuantityForm(forms.Form):
    quantity = forms.DecimalField(label="Cantidad", min_value=Decimal("0.001"), max_digits=9, decimal_places=3)


class PrivateComparisonForm(CommuneFormMixin, forms.Form):
    region = forms.TypedChoiceField(label="Región", choices=[("", "Selecciona una región"), *REGIONS.items()], coerce=int)
    commune = forms.ChoiceField()
    product = forms.CharField(label="Producto de ambas cotizaciones", max_length=100)
    unit = forms.ChoiceField(label="Unidad común", choices=[("kg", "Kilogramo"), ("l", "Litro"), ("un", "Unidad")])
    first_price = forms.IntegerField(label="Precio de la cotización A (CLP)", min_value=1, max_value=10**9)
    first_amount = forms.DecimalField(label="Cantidad incluida en A", min_value=Decimal(".001"), max_digits=9, decimal_places=3)
    second_price = forms.IntegerField(label="Precio de la cotización B (CLP)", min_value=1, max_value=10**9)
    second_amount = forms.DecimalField(label="Cantidad incluida en B", min_value=Decimal(".001"), max_digits=9, decimal_places=3)
    equivalent = forms.BooleanField(label="Confirmo que ambas cotizaciones corresponden al mismo producto y comuna")


class ShoppingListForm(forms.Form):
    name = forms.CharField(label="Nombre de la lista", max_length=80)


class ShoppingItemForm(QuantityForm):
    shopping_list = forms.ModelChoiceField(label="Lista de compras", queryset=None)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["shopping_list"].queryset = user.shoppinglist_set.order_by("name")
        self.fields["shopping_list"].label_from_instance = lambda item: item.name


class ScenarioForm(forms.Form):
    budget = forms.IntegerField(label="Presupuesto disponible (CLP)", min_value=0, max_value=10**12)
    purchase = forms.IntegerField(label="Costo por unidad (CLP)", min_value=0, max_value=10**9)
    sale = forms.IntegerField(label="Precio de venta por unidad (CLP)", min_value=0, max_value=10**9)
    units = forms.IntegerField(label="Unidades a comprar y vender", min_value=1, max_value=10**6)
    transport = forms.IntegerField(label="Transporte total (CLP)", min_value=0, max_value=10**12, initial=0)
    commission = forms.DecimalField(label="Comisión sobre ventas (%)", min_value=0, max_value=100,
                                    max_digits=5, decimal_places=2, initial=0)
    extra = forms.IntegerField(label="Otros gastos totales (CLP)", min_value=0, max_value=10**12, initial=0)

