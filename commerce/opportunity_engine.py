import re
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from experience.geography import commune_code
from experience.prices import REFERENCES, series, variation

from .models import WholesaleReference

MARKETS = {
    (5, "Femacal de La Calera"): "Calera",
    (15, "Agrícola del Norte S.A. de Arica"): "Arica",
    (10, "Feria Lagunitas de Puerto Montt"): "Puerto Montt",
    (7, "Macroferia Regional de Talca"): "Talca",
    (4, "Terminal La Palmera de La Serena"): "La Serena",
}
PACK = re.compile(r"\$/(?:caja|malla|bolsa|saco|bandeja) ([0-9]+(?:[.,][0-9]+)?) kilos?")
MAX_AGE = timedelta(days=14)


def kilograms(unit):
    if unit == "$/kilo":
        return Decimal(1)
    match = PACK.fullmatch(unit)
    if match:
        weight = Decimal(match[1].replace(",", "."))
        return weight if weight > 0 else None
    return None


def market_pairs():
    return cache.get_or_set("recent-odepa-market-pairs-v1", build_pairs, timeout=600)


def build_pairs():
    today = timezone.localdate()
    cutoff = today - MAX_AGE
    newest = REFERENCES.filter(week_end__range=(cutoff, today)).order_by("-week_end").values_list("week_end", flat=True).first()
    if newest is None:
        return []
    locations = Q()
    for (region, market), sector in MARKETS.items():
        locations |= Q(region_code=region, sector=sector)
    retail = REFERENCES.filter(
        locations, week_end=newest, unit="$/kilo", outlet_type__in=["Feria libre", "Supermercado", "Mercado Minorista"],
        average_clp__gt=0,
    ).select_related("source").order_by("pk")
    daily = WholesaleReference.objects.filter(
        day__range=(max(cutoff, newest - timedelta(days=7)), newest),
        market__in=[market for _, market in MARKETS], average__gt=0,
    ).order_by("-day", "pk")
    lookup = defaultdict(list)
    for amount in daily:
        sector = MARKETS.get((amount.region, amount.market))
        weight = kilograms(amount.unit)
        if sector and weight:
            product = "|".join((amount.product, amount.variety, amount.quality))
            key = amount.region, sector, product
            lookup[key].append((amount, weight))
    pairs = []
    for retail_price in retail:
        matches = lookup[(retail_price.region_code, retail_price.sector, retail_price.product)]
        matches = [(amount, weight) for amount, weight in matches if retail_price.week_start <= amount.day]
        if not matches:
            continue
        # Una observación por formato y origen de la fecha mayorista más reciente.
        first_day = matches[0][0].day
        seen = set()
        for amount, weight in matches:
            basis = amount.unit, amount.origin
            if amount.day != first_day or basis in seen:
                continue
            seen.add(basis)
            pairs.append((retail_price, amount, weight))
    return pairs


def estimate_pairs(values, limit):
    results = []
    for retail, wholesale, weight in market_pairs():
        if retail.region_code != values["region"]:
            continue
        if values.get("commune") and commune_code(retail.region_code, retail.sector) != values["commune"]:
            continue
        category = values["category"]
        if category and not retail.product_group.casefold().startswith(category):
            continue
        if values["q"] and values["q"].casefold() not in retail.product.casefold():
            continue
        capital = wholesale.average * values["lots"] + values["transport"] + values["extra"]
        if capital > values["budget"]:
            continue
        net_weight = weight * values["lots"] * (100 - values["loss"]) / 100
        sales = retail.average_clp * net_weight
        commission = sales * values["commission"] / 100
        profit = sales - commission - capital
        if profit <= 0:
            continue
        downside_sales = retail.minimum_clp * net_weight
        downside_capital = wholesale.maximum * values["lots"] + values["transport"] + values["extra"]
        downside = downside_sales * (100 - values["commission"]) / 100 - downside_capital
        revenue_per_kilo = retail.average_clp * (100 - values["commission"]) / 100
        results.append({
            "retail": retail, "wholesale": wholesale, "weight": weight,
            "sale_weight": net_weight, "capital": capital, "profit": profit,
            "commission": commission, "margin": profit / sales * 100 if sales else None,
            "downside": downside, "break_even_kg": capital / revenue_per_kilo,
        })
    results.sort(key=lambda row: (-row["profit"], row["retail"].pk, row["wholesale"].pk))
    count = len(results)
    results = results[:limit]
    for result in results:
        retail = result["retail"]
        previous = series(retail).filter(week_end__lt=retail.week_start).order_by("-week_start").first()
        result["change"] = variation(retail, previous)
    return results, count

