from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, URLValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


CATEGORIES = [
    ("food", "Alimentos y bebidas"), ("home", "Hogar y limpieza"), ("tech", "Tecnología"),
    ("fashion", "Moda y accesorios"), ("care", "Cuidado personal"), ("other", "Otros"),
    ("phones", "Accesorios para celulares"), ("beauty", "Belleza"), ("perfume", "Perfumes"),
    ("pets", "Mascotas"), ("gaming", "Videojuegos"), ("viral", "Artículos virales"),
]
REGION_RANGE = [MinValueValidator(1), MaxValueValidator(16)]
PERCENT_RANGE = [MinValueValidator(0), MaxValueValidator(100)]
HTTPS = URLValidator(schemes=["https"])


def validate_gtin(value):
    if len(value) not in (8, 12, 13, 14) or not value.isascii() or not value.isdigit() or not value.strip("0"):
        raise ValidationError("Ingresa un código GTIN de 8, 12, 13 o 14 dígitos.")
    weighted = sum(int(digit) * (3 if index % 2 == 0 else 1)
                   for index, digit in enumerate(reversed(value[:-1])))
    if (weighted + int(value[-1])) % 10:
        raise ValidationError("El dígito de control del GTIN es inválido.")


def normalize_gtin(value):
    return value.zfill(14) if value else ""


class CommercialSource(models.Model):
    integration_key = models.SlugField(max_length=20, unique=True, null=True, blank=True)
    license_url = models.URLField(blank=True, validators=[HTTPS])
    cache_minutes = models.PositiveSmallIntegerField(
        default=0, validators=[MaxValueValidator(30)],
        help_text="Pricto: minutos permitidos por las condiciones documentadas. Cero desactiva la caché.",
    )
    name = models.CharField(max_length=100)
    terms_url = models.URLField(validators=[HTTPS])
    rights_evidence = models.TextField(
        help_text="Documenta los permisos de uso comercial, almacenamiento, procesamiento y publicación, y sus límites.",
    )
    attribution = models.CharField(max_length=200)
    reviewed_on = models.DateField()
    authorized = models.BooleanField(default=False)
    valid_until = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.name

    @classmethod
    def approved(cls, today):
        return Q(authorized=True, reviewed_on__lte=today) & (
            Q(valid_until__isnull=True) | Q(valid_until__gte=today)
        ) & ~Q(rights_evidence="")

    @property
    def usable(self):
        today = timezone.localdate()
        return (self.authorized and bool(self.rights_evidence.strip()) and self.reviewed_on <= today
                and (self.valid_until is None or self.valid_until >= today))


class RetailProduct(models.Model):
    gtin = models.CharField(max_length=14, unique=True, validators=[validate_gtin])
    name = models.CharField(max_length=160)
    brand = models.CharField(max_length=100)
    pack_size = models.DecimalField(max_digits=10, decimal_places=3, validators=[MinValueValidator(Decimal("0.001"))])
    unit = models.CharField(max_length=5, choices=[("g", "Gramos"), ("ml", "Mililitros"), ("un", "Unidades")])

    def clean(self):
        self.gtin = normalize_gtin(self.gtin)

    def save(self, *args, **kwargs):
        self.gtin = normalize_gtin(self.gtin)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} · {self.brand} · {self.gtin}"


class RetailPrice(models.Model):
    class Store(models.TextChoices):
        LIDER = "lider", "Líder"
        JUMBO = "jumbo", "Jumbo"
        SANTA_ISABEL = "santa_isabel", "Santa Isabel"
        UNIMARC = "unimarc", "Unimarc"
        TOTTUS = "tottus", "Tottus"
        ACUENTA = "acuenta", "aCuenta"
        ALVI = "alvi", "Alvi"
        MAYORISTA_10 = "mayorista_10", "Mayorista 10"

    product = models.ForeignKey(RetailProduct, on_delete=models.PROTECT)
    source = models.ForeignKey(CommercialSource, on_delete=models.PROTECT)
    store = models.CharField(max_length=20, choices=Store.choices)
    region = models.PositiveSmallIntegerField(validators=REGION_RANGE)
    commune = models.CharField(max_length=90)
    branch = models.CharField(max_length=120, help_text="Sucursal verificada o zona de despacho documentada.")
    channel = models.CharField(max_length=8, choices=[("online", "En línea"), ("store", "Tienda")])
    normal_clp = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    offer_clp = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    offer_conditions = models.CharField(max_length=240, blank=True)
    observed_at = models.DateTimeField()
    valid_until = models.DateTimeField()
    original_url = models.URLField(validators=[HTTPS])

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product", "source", "store", "region", "commune", "branch", "channel", "observed_at"],
                name="commerce_unique_retail_price",
            ),
            models.CheckConstraint(
                condition=Q(offer_clp__isnull=True) | Q(offer_clp__lte=F("normal_clp")),
                name="commerce_offer_under_normal",
            ),
            models.CheckConstraint(condition=Q(valid_until__gte=F("observed_at")), name="commerce_retail_period"),
        ]

    def clean(self):
        if self.source_id and not self.source.usable:
            raise ValidationError({"source": "Documenta y verifica los permisos antes de registrar un precio."})
        if self.offer_clp is not None and not self.offer_conditions.strip():
            raise ValidationError({"offer_conditions": "Indica las condiciones o declara que la oferta es general."})
        if self.observed_at and self.observed_at > timezone.now():
            raise ValidationError({"observed_at": "La observación no puede tener una fecha futura."})

    @property
    def unit_price(self):
        return self.normal_clp / self.product.pack_size

    @property
    def offer_unit_price(self):
        if self.offer_clp is not None:
            return self.offer_clp / self.product.pack_size


class TrendSeries(models.Model):
    class Metric(models.TextChoices):
        SEARCH = "search", "Interés de búsqueda (índice 0–100)"
        SALES = "sales", "Unidades vendidas verificadas"

    source = models.ForeignKey(CommercialSource, on_delete=models.PROTECT)
    name = models.CharField(max_length=140)
    category = models.CharField(max_length=12, choices=CATEGORIES)
    region = models.PositiveSmallIntegerField(null=True, blank=True, validators=REGION_RANGE)
    product = models.ForeignKey(RetailProduct, on_delete=models.PROTECT, null=True, blank=True)
    metric = models.CharField(max_length=8, choices=Metric.choices)
    methodology = models.TextField(help_text="Población, unidad, frecuencia semanal y alcance. Para competencia, explica el universo de anuncios activos.")
    original_url = models.URLField(validators=[HTTPS])
    comparison_key = models.CharField(max_length=64, blank=True, db_index=True, editable=False)

    def clean(self):
        if self.source_id and not self.source.usable:
            raise ValidationError({"source": "Documenta los permisos antes de crear la serie."})

    def __str__(self):
        return self.name


class TrendObservation(models.Model):
    series = models.ForeignKey(TrendSeries, on_delete=models.PROTECT, related_name="observations")
    week_end = models.DateField()
    value = models.DecimalField(max_digits=13, decimal_places=3, validators=[MinValueValidator(0)])
    active_listings = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["series", "week_end"], name="commerce_unique_trend_week"),
            models.CheckConstraint(condition=Q(value__gte=0), name="commerce_nonnegative_signal"),
        ]

    def clean(self):
        if self.week_end and self.week_end > timezone.localdate():
            raise ValidationError({"week_end": "La observación no puede tener una fecha futura."})
        if not self.series_id:
            return
        if not self.series.source.usable:
            raise ValidationError({"series": "El origen de esta serie requiere permisos vigentes."})
        if self.series.metric == TrendSeries.Metric.SEARCH and (
            self.active_listings is not None or (self.value is not None and self.value > 100)
        ):
            raise ValidationError("El índice de búsqueda debe estar entre 0 y 100 y carece de conteo de competencia.")
        if self.series.metric == TrendSeries.Metric.SALES and self.value is not None and self.value % 1:
            raise ValidationError({"value": "Las unidades vendidas deben ser enteras."})


class PrivateQuote(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product_name = models.CharField(max_length=140)
    gtin = models.CharField(max_length=14, blank=True, validators=[validate_gtin])
    category = models.CharField(max_length=12, choices=CATEGORIES)
    region = models.PositiveSmallIntegerField(validators=REGION_RANGE)
    commune = models.CharField(max_length=90)
    acquisition_note = models.CharField(max_length=220, help_text="Proveedor, fecha, presentación y condiciones de la cotización.")
    sale_note = models.CharField(max_length=220, help_text="Origen y presentación de la referencia de venta para el mismo producto.")
    purchase_clp = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    sale_clp = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    units = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(100000)])
    transport_clp = models.PositiveIntegerField(default=0)
    extra_clp = models.PositiveIntegerField(default=0)
    tax_clp = models.PositiveIntegerField(default=0)
    commission = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENT_RANGE, default=0)
    sell_through = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENT_RANGE)
    risk_limit = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENT_RANGE)
    valid_until = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    retail_price = models.ForeignKey(RetailPrice, on_delete=models.PROTECT, null=True, blank=True)
    odepa_reference = models.ForeignKey(
        "marketdata.WeeklyReferencePrice", on_delete=models.PROTECT, null=True, blank=True,
    )


class WatchSettings(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    budget = models.PositiveIntegerField(default=0)
    category = models.CharField(max_length=12, choices=CATEGORIES, blank=True)
    region = models.PositiveSmallIntegerField(null=True, blank=True, validators=REGION_RANGE)
    commune = models.CharField(max_length=90, blank=True)
    min_profit = models.PositiveIntegerField(default=0)
    min_margin = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENT_RANGE, default=0)
    max_risk = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENT_RANGE, default=100)
    notify_opportunities = models.BooleanField(default=False)
    notify_trends = models.BooleanField(default=False)
    notify_favorites = models.BooleanField(default=True)
    price_threshold = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENT_RANGE, default=5)


class Alert(models.Model):
    class Kind(models.TextChoices):
        PRICE = "price", "Cambio de precio de referencia"
        TREND = "trend", "Tendencia verificada"
        RSS = "rss", "Búsqueda favorita reaparecida"
        MATCH = "match", "Coincidencia con tu presupuesto"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    event_key = models.CharField(max_length=100)
    title = models.CharField(max_length=200)
    text = models.CharField(max_length=240)
    target_id = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "event_key"], name="commerce_alert_once")]
        indexes = [models.Index(fields=["user", "-created_at"], name="commerce_alert_recent")]


class HistoricalRetailPrice(models.Model):
    source = models.ForeignKey(CommercialSource, on_delete=models.PROTECT)
    chain = models.CharField(max_length=24)
    sku = models.CharField(max_length=40)
    name = models.CharField(max_length=250)
    brand = models.CharField(max_length=100, blank=True)
    category = models.CharField(max_length=120, blank=True)
    gtin = models.CharField(max_length=14, blank=True, validators=[validate_gtin])
    barcode_origin = models.CharField(max_length=10, blank=True)
    price_clp = models.PositiveIntegerField()
    regular_clp = models.PositiveIntegerField(null=True)
    kilograms = models.DecimalField(max_digits=8, decimal_places=3, null=True)
    pack_units = models.PositiveSmallIntegerField(null=True)
    available = models.BooleanField(null=True)
    broken_link = models.BooleanField(default=False)
    wholesale = models.BooleanField(default=False)
    checked_on = models.DateField()
    original_url = models.URLField(validators=[HTTPS])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "chain", "sku", "checked_on"], name="commerce_history_identity"),
            models.CheckConstraint(condition=Q(price_clp__gt=0), name="commerce_history_positive"),
        ]
        indexes = [models.Index(fields=["gtin", "wholesale", "checked_on"], name="commerce_history_gtin")]


class SourceRun(models.Model):
    provider = models.CharField(max_length=20)
    mode = models.CharField(max_length=8, default="live")
    operation = models.CharField(max_length=30)
    status = models.CharField(max_length=12, default="pending")
    reference = models.CharField(max_length=64, blank=True)
    detail = models.CharField(max_length=300, blank=True)
    count = models.PositiveIntegerField(default=0)
    credits_reserved = models.PositiveSmallIntegerField(default=0)
    credits_used = models.PositiveSmallIntegerField(null=True)
    remaining = models.PositiveIntegerField(null=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["provider", "mode", "-started_at"], name="commerce_source_runs")]


class RssTrend(models.Model):
    term = models.CharField(max_length=180)
    normalized = models.CharField(max_length=180, unique=True)
    category = models.CharField(max_length=12, choices=CATEGORIES)
    published_at = models.DateTimeField()
    checked_at = models.DateTimeField(db_index=True)
    traffic_floor = models.PositiveIntegerField(null=True)


class RssFavorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    trend = models.ForeignKey(RssTrend, on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "trend"], name="commerce_rss_favorite_once"),
        ]


class WholesaleReference(models.Model):
    identity = models.CharField(max_length=64, unique=True)
    resource = models.UUIDField()
    day = models.DateField()
    region = models.PositiveSmallIntegerField()
    market = models.CharField(max_length=150)
    product = models.CharField(max_length=150)
    variety = models.CharField(max_length=120)
    quality = models.CharField(max_length=120)
    unit = models.CharField(max_length=150)
    origin = models.CharField(max_length=170)
    volume = models.PositiveBigIntegerField()
    minimum = models.DecimalField(max_digits=16, decimal_places=4)
    maximum = models.DecimalField(max_digits=16, decimal_places=4)
    average = models.DecimalField(max_digits=16, decimal_places=4)

    class Meta:
        indexes = [models.Index(fields=["-day", "market", "product"], name="commerce_wholesale_day")]
        constraints = [models.CheckConstraint(
            condition=Q(minimum__gte=0, average__gte=F("minimum"), average__lte=F("maximum")),
            name="commerce_wholesale_bounds",
        )]

    @property
    def source_url(self):
        return f"https://datos.odepa.gob.cl/dataset/precios-mayoristas-de-frutas-y-hortalizas/resource/{self.resource}"


class WholesaleSnapshot(models.Model):
    resource = models.UUIDField(unique=True)
    fingerprint = models.CharField(max_length=160)
    last_checked = models.DateTimeField(auto_now=True)


class PublicAward(models.Model):
    ocid = models.CharField(max_length=90)
    award_id = models.CharField(max_length=90)
    title = models.CharField(max_length=240)
    day = models.DateField()
    amount_clp = models.PositiveBigIntegerField(null=True)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ocid", "award_id"], name="commerce_public_award_identity"),
        ]
        indexes = [models.Index(fields=["active", "-day"], name="commerce_public_award_date")]

    @property
    def source_url(self):
        return "https://api.mercadopublico.cl/APISOCDS/OCDS/award/" + self.ocid.removeprefix("ocds-70d2nz-")


class ProcurementCursor(models.Model):
    month = models.DateField(unique=True)
    next_offset = models.PositiveIntegerField(default=1)
    total = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


class ProcurementArchive(models.Model):
    kind = models.CharField(max_length=3)
    month = models.DateField()
    version = models.CharField(max_length=100)
    observed_at = models.DateTimeField()
    checked_at = models.DateTimeField(auto_now=True)
    line_count = models.PositiveIntegerField()
    has_local_projection = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "month"], name="commerce_archive_month")]


class ProcurementMetric(models.Model):
    archive = models.ForeignKey(ProcurementArchive, on_delete=models.CASCADE)
    stage = models.CharField(max_length=10, choices=[
        ("ordered", "Orden emitida o aceptada"), ("received", "Recepción conforme"),
        ("awarded", "Línea adjudicada"),
    ])
    region = models.CharField(max_length=100)
    commune = models.CharField(max_length=5, blank=True)
    category = models.CharField(max_length=160)
    product_code = models.CharField(max_length=8)
    product = models.CharField(max_length=180)
    unit = models.CharField(max_length=80)
    lines = models.PositiveIntegerField()
    quantity = models.DecimalField(max_digits=23, decimal_places=4, null=True)
    amount = models.DecimalField(max_digits=23, decimal_places=2, null=True)

    class Meta:
        indexes = [
            models.Index(fields=["archive", "stage", "product_code"], name="commerce_metric_product"),
            models.Index(fields=["stage", "region", "category"], name="commerce_metric_regions"),
            models.Index(fields=["commune", "stage", "archive"], name="commerce_metric_commune"),
        ]


class PublicTender(models.Model):
    archive = models.ForeignKey(ProcurementArchive, on_delete=models.CASCADE)
    code = models.CharField(max_length=40, unique=True)
    title = models.CharField(max_length=240)
    region = models.CharField(max_length=100)
    closing_day = models.DateField(db_index=True)

    @property
    def source_url(self):
        return "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=" + self.code


class ActivePublicNotice(models.Model):
    code = models.CharField(max_length=40, primary_key=True)
    agile = models.BooleanField(default=False)
    title = models.CharField(max_length=240)
    region = models.PositiveSmallIntegerField(null=True)
    commune = models.CharField(max_length=5, blank=True)
    closing_at = models.DateTimeField()
    checked_at = models.DateTimeField()
    published_at = models.DateTimeField(null=True)
    amount = models.DecimalField(max_digits=17, decimal_places=2, null=True)
    currency = models.CharField(max_length=3, blank=True)
    call = models.PositiveSmallIntegerField(null=True)

    class Meta:
        indexes = [models.Index(fields=["region", "commune", "closing_at"])]

    @property
    def source_url(self):
        if self.agile:
            return "https://buscador.mercadopublico.cl/ficha?code=" + self.code
        return "https://www.mercadopublico.cl/Procurement/Modules/RFB/DetailsAcquisition.aspx?idlicitacion=" + self.code


class TrialPlan(models.Model):
    class Plan(models.TextChoices):
        FREE = "free", "Gratuito"
        SAVINGS = "savings", "Ahorro Premium"
        BUSINESS = "business", "Negocios Premium"
        FULL = "full", "Premium completo"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    plan = models.CharField(max_length=8, choices=Plan.choices, default=Plan.FREE)
    expires = models.DateTimeField(help_text="Al vencer, vuelven a aplicarse los límites gratuitos.")

