from collections import defaultdict
from datetime import date, timedelta

from django import forms
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from experience.prices import REGIONS
from experience.geography import COMMUNES, CommuneFormMixin, region_code

from .models import ProcurementArchive, ProcurementCursor, ProcurementMetric, PublicAward, PublicTender, WholesaleReference
from .opportunity_engine import market_pairs
from .plans import limits_for


class WholesaleFilter(forms.Form):
    q = forms.CharField(label="Producto o variedad", max_length=100, required=False)
    origin = forms.ChoiceField(label="Origen declarado", required=False, choices=[
        ("", "Todos"), ("ohiggins", "Región de O’Higgins"),
    ])
    region = forms.TypedChoiceField(label="Región del mercado", coerce=int, required=False)
    day = forms.DateField(label="Fecha", required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, region_choices, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["region"].choices = [("", "Todas las regiones cubiertas"), *[
            (code, name if code in region_choices else f"{name} (sin referencias mayoristas)")
            for code, name in REGIONS.items()
        ]]


class AwardFilter(forms.Form):
    q = forms.CharField(label="Buscar en el título de la adjudicación", max_length=120, required=False)


class DemandFilter(CommuneFormMixin, forms.Form):
    store_commune_name = False
    product = forms.CharField(label="Producto o código ONU", max_length=100, required=False)
    category = forms.CharField(label="Categoría (rubro)", max_length=100, required=False)
    region = forms.TypedChoiceField(label="Región de la unidad compradora", coerce=int, required=False,
                                    choices=[("", "Todas las regiones"), *REGIONS.items()])
    commune = forms.ChoiceField(required=False)
    stage = forms.ChoiceField(label="Etapa", choices=ProcurementMetric._meta.get_field("stage").choices)


def query_params(request):
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


def seasonal_shares(rows, current_month):
    by_year = defaultdict(dict)
    for row in rows:
        month = row["archive__month"]
        if month < current_month:
            by_year[month.year][month.month] = row["lines_total"]
    complete = [values for values in by_year.values() if len(values) == 12]
    if len(complete) < 2:
        return []
    return [
        (date(2000, month, 1), 100 * sum(values[month] / sum(values.values()) for values in complete) / len(complete))
        for month in range(1, 13)
    ]


def summarize_metrics(metrics):
    columns = {"lines_total": Sum("lines"), "amount_clp": Sum("amount")}
    return {
        "by_month": list(metrics.values("archive__month").annotate(**columns).order_by("archive__month")),
        "products": list(metrics.exclude(product_code="").values("product_code", "product", "unit").annotate(
            **columns, quantity_total=Sum("quantity"), months_count=Count("archive__month", distinct=True),
        ).order_by("-months_count", "-lines_total", "product_code", "unit")[:30]),
        "region_totals": list(metrics.values("region").annotate(**columns).order_by("-lines_total", "region")[:5]),
    }


def buyer_region_labels(region):
    labels = cache.get_or_set("public-demand-region-labels", lambda: list(
        ProcurementMetric.objects.order_by().values_list("region", flat=True).distinct()
    ), timeout=300)
    return [label for label in labels if region_code(label) == region]


@require_safe
def wholesale_prices(request):
    market = WholesaleReference.objects.all()
    region_codes = cache.get_or_set(
        "odepa-wholesale-regions",
        lambda: list(market.order_by("region").values_list("region", flat=True).distinct()),
        timeout=300,
    )
    form = WholesaleFilter(request.GET, region_choices=region_codes)
    day = None
    if form.is_valid():
        values = form.cleaned_data
        if values["region"]:
            market = market.filter(region=values["region"])
        if values["q"]:
            term = values["q"]
            market = market.filter(Q(product__icontains=term) | Q(variety__icontains=term))
        if values["origin"] == "ohiggins":
            labels = cache.get_or_set("odepa-wholesale-origin-ohiggins", lambda: [
                label for label in WholesaleReference.objects.order_by().values_list("origin", flat=True).distinct()
                if region_code(label.replace("’", "'")) == 6
            ], timeout=300)
            market = market.filter(origin__in=labels)
        day = values["day"] or market.order_by("-day").values_list("day", flat=True).first()
        market = market.filter(day=day)
    else:
        market = market.none()
    page = Paginator(market.order_by("product", "market", "pk"), 30).get_page(request.GET.get("page"))
    plan = limits_for(request.user)
    pairs = market_pairs()
    if form.is_valid() and form.cleaned_data["region"]:
        pairs = [pair for pair in pairs if pair[0].region_code == form.cleaned_data["region"]]
    return render(request, "commerce/wholesale.html", {
        "form": form, "page": page, "day": day, "filters": query_params(request),
        "pairs": pairs[:plan.market_pairs], "pair_count": len(pairs), "plan": plan,
        "uncovered": bool(form.is_valid() and form.cleaned_data["region"] and form.cleaned_data["region"] not in region_codes),
    })


@require_safe
def public_demand(request):
    form = AwardFilter(request.GET)
    awards = PublicAward.objects.filter(active=True).order_by("-day", "-pk")
    if form.is_valid():
        if term := form.cleaned_data["q"]:
            awards = awards.filter(title__icontains=term)
    else:
        awards = awards.none()
    page = Paginator(awards, 24).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.setdefault("stage", "received")
    if params.get("region") and (parsed := region_code(params["region"])):
        params["region"] = str(parsed)
    analytics = DemandFilter(params)
    plan = limits_for(request.user)
    cache_key = None
    location = ""
    if analytics.is_valid():
        options = analytics.cleaned_data
        stage = options["stage"]
        kind = "lic" if stage == "awarded" else "oc"
        archives = ProcurementArchive.objects.filter(kind=kind).order_by("-month")[:plan.public_months]
        commune = options["commune"]
        metrics = ProcurementMetric.objects.filter(archive__in=archives, stage=stage, commune=commune)
        if term := options["product"]:
            metrics = metrics.filter(Q(product__icontains=term) | Q(product_code=term))
        if region := options["region"]:
            metrics = metrics.filter(region__in=buyer_region_labels(region))
            location = COMMUNES[commune] if commune else REGIONS[region]
        if category := options["category"]:
            metrics = metrics.filter(category__icontains=category)
        if not (options["product"] or options["region"] or options["category"] or commune):
            cache_key = f"public-demand-v2:{stage}:{plan.public_months}"
    else:
        metrics = ProcurementMetric.objects.none()
    summary = (
        cache.get_or_set(cache_key, lambda: summarize_metrics(metrics), timeout=300)
        if cache_key else summarize_metrics(metrics)
    )
    today = timezone.localdate()
    start = today.replace(day=1)
    tenders = PublicTender.objects.filter(
        closing_day__gt=today, archive__month=start, archive__observed_at__gte=timezone.now() - timedelta(days=1),
    ).select_related("archive").order_by("closing_day", "code")[:12]
    return render(request, "commerce/public_demand.html", {
        "form": form, "page": page, "filters": query_params(request),
        "coverage": ProcurementCursor.objects.filter(total__gt=0).order_by("-month")[:6],
        "analytics": analytics, "plan": plan, **summary,
        "seasonal": seasonal_shares(summary["by_month"], start),
        "tenders": tenders if not location else [],
        "location": location,
        "archives": ProcurementArchive.objects.order_by("-month", "kind")[:6],
    })

