from decimal import Decimal
from hashlib import sha256

from django import forms
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from django.views.decorators.http import require_safe

from .bacan import CHAINS
from .models import HistoricalRetailPrice, normalize_gtin
from .services import approved_sources


class HistorySearch(forms.Form):
    q = forms.CharField(label="Producto, marca o código de barras", max_length=120, required=False)
    chain = forms.ChoiceField(
        label="Cadena", required=False, choices=[("", "Todas"), *((chain, chain) for chain in CHAINS)],
    )
    channel = forms.ChoiceField(
        label="Segmento", required=False,
        choices=[("", "Todos"), ("retail", "Minorista"), ("wholesale", "Mayorista")],
    )


@require_safe
def history(request):
    filters = HistorySearch(request.GET)
    allowed = tuple(approved_sources().order_by("pk").values_list("pk", flat=True))
    observations = HistoricalRetailPrice.objects.filter(source__in=allowed).select_related("source")
    comparisons = []
    if filters.is_valid():
        params = filters.cleaned_data
        term = params["q"]
        if term:
            if term.isascii() and term.isdecimal() and len(term) in {8, 12, 13, 14}:
                observations = observations.filter(gtin=normalize_gtin(term))
                eligible = observations.filter(
                    barcode_origin="chain", broken_link=False, kilograms__isnull=True, pack_units__isnull=True,
                    price_clp__gt=0,
                ).exclude(available=False).order_by("wholesale", "-checked_on", "chain", "pk")
                groups = {}
                for row in eligible:
                    groups.setdefault((row.source_id, row.wholesale, row.checked_on), {}).setdefault(row.chain, row)
                shown = set()
                for (source, wholesale, _), chains in groups.items():
                    if len(chains) < 2:
                        continue
                    if (source, wholesale) in shown:
                        continue
                    shown.add((source, wholesale))
                    ranked = sorted(chains.values(), key=lambda row: row.price_clp)
                    baseline = ranked[0].price_clp
                    comparisons.append((wholesale, [
                        (row, (Decimal(row.price_clp) / baseline - 1) * 100) for row in ranked
                    ]))
            else:
                observations = observations.filter(Q(name__icontains=term) | Q(brand__icontains=term))
        if params["chain"]:
            observations = observations.filter(chain=params["chain"])
        if params["channel"]:
            observations = observations.filter(wholesale=params["channel"] == "wholesale")
            comparisons = [group for group in comparisons if group[0] == (params["channel"] == "wholesale")]
    else:
        observations = observations.none()
    paginator = Paginator(observations.order_by("-checked_on", "pk"), 30)
    if filters.is_valid():
        key = sha256(repr((allowed, filters.cleaned_data)).encode()).hexdigest()
        paginator.count = cache.get_or_set(f"bacan-search-count:{key}", observations.count, timeout=300)
    page = paginator.get_page(request.GET.get("page"))
    if filters.is_valid() and page.number <= 10:
        page.object_list = cache.get_or_set(
            f"bacan-search-page:{key}:{page.number}", lambda: list(page.object_list), timeout=300,
        )
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "commerce/history.html", {
        "form": filters, "page": page, "filters": query.urlencode(), "comparisons": comparisons,
    })

