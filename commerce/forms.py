from django import forms
from django.utils import timezone
from experience.geography import CommuneFormMixin, commune_code

from experience.prices import REGIONS

from .models import CATEGORIES, PrivateQuote, RetailPrice, WatchSettings, normalize_gtin, validate_gtin

REGION_CHOICES = list(REGIONS.items())
CRITERIA_FIELDS = ("budget", "category", "region", "commune", "min_profit", "min_margin", "max_risk")


class QuoteForm(CommuneFormMixin, forms.ModelForm):
    region = forms.TypedChoiceField(label="Región", choices=[("", "Elige una región"), *REGION_CHOICES], coerce=int)
    same_product = forms.BooleanField(label="Confirmo que compra y venta corresponden al mismo producto y presentación")

    class Meta:
        model = PrivateQuote
        exclude = ("user", "retail_price", "odepa_reference")
        labels = {
            "product_name": "Producto", "gtin": "Código de barras (opcional)", "category": "Categoría",
            "commune": "Comuna", "acquisition_note": "Referencia de compra", "sale_note": "Referencia de venta",
            "purchase_clp": "Compra por unidad (CLP)", "sale_clp": "Venta por unidad (CLP)",
            "units": "Unidades a comprar", "transport_clp": "Transporte total (CLP)",
            "extra_clp": "Otros gastos totales (CLP)", "tax_clp": "Impuestos aplicables al lote (CLP)",
            "commission": "Comisión sobre ventas (%)", "sell_through": "Inventario que esperas vender (%)",
            "risk_limit": "Máximo de inventario sin vender que aceptas (%)", "valid_until": "Vigente hasta",
        }
        widgets = {"valid_until": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def __init__(self, *args, retail=None, **kwargs):
        self.retail = retail
        super().__init__(*args, **kwargs)
        if retail:
            values = {
                "product_name": retail.product.name, "gtin": retail.product.gtin, "region": retail.region,
                "commune": commune_code(retail.region, retail.commune), "purchase_clp": retail.normal_clp,
                "acquisition_note": f"{retail.get_store_display()} · {retail.branch} · {retail.product.pack_size:g} {retail.product.unit}",
            }
            for key, value in values.items():
                self.initial[key] = value
                self.fields[key].disabled = True

    def clean_gtin(self):
        return normalize_gtin(self.cleaned_data["gtin"])

    def clean_valid_until(self):
        value = self.cleaned_data["valid_until"]
        if value < timezone.localdate():
            raise forms.ValidationError("La vigencia debe ser hoy o una fecha futura.")
        return value


class CriteriaForm(CommuneFormMixin, forms.ModelForm):
    region = forms.TypedChoiceField(label="Región", required=False, choices=[("", "Cualquier región"), *REGION_CHOICES],
                                    coerce=int, empty_value=None)

    class Meta:
        model = WatchSettings
        fields = CRITERIA_FIELDS
        labels = {"budget": "Presupuesto (CLP)", "category": "Categoría", "commune": "Comuna",
                  "min_profit": "Ganancia mínima estimada (CLP)", "min_margin": "Margen mínimo (%)",
                  "max_risk": "Máximo de inventario sin vender (%)"}


class AlertSettingsForm(forms.ModelForm):
    class Meta:
        model = WatchSettings
        fields = ("notify_favorites", "price_threshold", "notify_trends", "notify_opportunities")
        labels = {"notify_favorites": "Cambios de referencias favoritas", "price_threshold": "Umbral de cambio relevante (%)",
                  "notify_trends": "Nuevas señales verificadas", "notify_opportunities": "Cotizaciones compatibles con mi presupuesto guardado"}


class RadarForm(forms.Form):
    q = forms.CharField(label="Buscar tendencia", max_length=100, required=False)
    category = forms.ChoiceField(label="Categoría", choices=[("", "Todas"), *CATEGORIES], required=False)
    region = forms.TypedChoiceField(label="Región", choices=[("", "Todas, incluidas series nacionales"), *REGION_CHOICES],
                                    coerce=int, empty_value=None, required=False)


class RetailForm(CommuneFormMixin, forms.Form):
    gtin = forms.CharField(label="Código de barras", max_length=14, validators=[validate_gtin])
    region = forms.TypedChoiceField(label="Región", choices=[("", "Elige una región"), *REGION_CHOICES], coerce=int)
    commune = forms.CharField(label="Comuna", max_length=90)
    channel = forms.ChoiceField(label="Canal", choices=RetailPrice._meta.get_field("channel").choices)

    def clean_gtin(self):
        return normalize_gtin(self.cleaned_data["gtin"])

