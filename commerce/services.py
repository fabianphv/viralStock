from datetime import timedelta
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP

from django.db.models import F, Window
from django.db.models.functions import RowNumber, Trim
from django.utils import timezone

from experience.business import estimate

from .models import CommercialSource, RetailPrice, TrendSeries


ZERO = Decimal(0)
HUNDRED = Decimal(100)
WEIGHTS = {
    "demanda": 20, "evolución": 15, "competencia": 15, "margen": 15,
    "capital": 10, "riesgo": 10, "calidad y vigencia": 10, "estacionalidad": 5,
}


def approved_sources():
    return CommercialSource.objects.alias(terms_evidence=Trim("rights_evidence")).filter(
        CommercialSource.approved(timezone.localdate()),
    ).exclude(terms_evidence="")


def active_prices():
    now = timezone.now()
    return RetailPrice.objects.filter(
        source__in=approved_sources(), observed_at__gte=now - timedelta(days=7),
        observed_at__lte=now, valid_until__gte=now,
    ).select_related("product", "source")


def comparable_prices(gtin, region, commune, channel):
    return active_prices().filter(
        product__gtin=gtin, region=region, commune__iexact=commune, channel=channel,
    ).annotate(rank=Window(
        expression=RowNumber(), partition_by=[F("store"), F("branch")],
        order_by=[F("observed_at").desc(), F("pk").desc()],
    )).filter(rank=1).order_by("normal_clp", "store", "branch")


def published_trends():
    return TrendSeries.objects.filter(source__in=approved_sources()).select_related("source", "product")


def recent_weeks(series, limit=4):
    today = timezone.localdate()
    return list(series.observations.filter(week_end__lte=today).order_by("-week_end")[:limit])


def consecutive(rows, count=4):
    return len(rows) >= count and all(
        (new.week_end - old.week_end).days == 7 for new, old in zip(rows[:count], rows[1:count])
    )


def signal(rows):
    if not consecutive(rows) or rows[0].week_end < timezone.localdate() - timedelta(days=21):
        return None
    baseline = sum((row.value for row in rows[1:4]), ZERO) / 3
    if baseline <= 0:
        return None
    current = rows[0].value
    shift = (current - baseline) / baseline * HUNDRED
    direction = "Estable"
    if shift >= 10:
        direction = "Creciente"
        early = (rows[2].value + rows[3].value) / 2
        if early > 0 and shift >= 25 and min(rows[0].value, rows[1].value) >= early * Decimal("1.25"):
            direction = "Emergente"
    elif shift <= -10:
        direction = "Decreciente"
    return shift, direction


def saturation(series, rows, summary):
    return bool(
        series.metric == TrendSeries.Metric.SALES and summary and summary[0] <= -10
        and consecutive(rows) and any(row.value > 0 for row in rows[:4])
        and all(row.active_listings is not None and row.active_listings >= 2 * row.value for row in rows[:4])
        and all(row.active_listings > 0 for row in rows[:4])
    )


def clamp(value):
    return max(ZERO, min(HUNDRED, value))


def resale(quote, budget=None):
    investment_budget = quote.purchase_clp * quote.units if budget is None else budget
    all_sold = estimate({
        "budget": investment_budget, "units": quote.units, "purchase": quote.purchase_clp,
        "sale": quote.sale_clp, "transport": quote.transport_clp, "commission": quote.commission,
        "extra": quote.extra_clp + quote.tax_clp,
    })
    sold_units = int((quote.units * quote.sell_through / HUNDRED).to_integral_value(rounding=ROUND_FLOOR))
    revenue = quote.sale_clp * sold_units
    commission = revenue * quote.commission / HUNDRED
    profit = revenue - commission - all_sold["investment"]
    net_unit_price = quote.sale_clp * (1 - quote.commission / HUNDRED)
    return {
        "investment": all_sold["investment"], "all_sold_profit": all_sold["profit"],
        "sold_units": sold_units, "inventory": quote.units - sold_units, "revenue": revenue,
        "profit": profit, "margin": profit / revenue * HUNDRED if revenue else None,
        "risk": HUNDRED - quote.sell_through, "commission": commission,
        "unsold_loss": -all_sold["investment"], "net_unit_price": net_unit_price,
    }


def score(quote, budget, result):
    if not quote_is_current(quote):
        return None, "La cotización o su precio de compra dejó de estar vigente."
    if not quote.gtin or not budget or result["margin"] is None:
        return None, "Se requieren GTIN, presupuesto y un margen estimable."
    candidates = published_trends().filter(
        product__gtin=quote.gtin, region=quote.region, category=quote.category,
        metric=TrendSeries.Metric.SALES,
    )
    if candidates.count() != 1:
        return None, "Se necesita una fuente inequívoca de ventas verificadas para ese producto y región."
    series = candidates.get()
    rows = recent_weeks(series, 58)
    movement = signal(rows)
    if (
        not consecutive(rows, 6) or movement is None or rows[0].value <= 0
        or any(row.active_listings is None for row in rows[:4])
    ):
        return None, "Se requieren seis semanas consecutivas, ventas recientes y competencia verificable."
    comparison = sum((row.value for row in rows[3:6]), ZERO)
    if comparison <= 0:
        return None, "El período base requiere ventas positivas."
    age = (timezone.localdate() - rows[0].week_end).days
    competitor_ratio = Decimal(sum(row.active_listings for row in rows[:4])) / sum(row.value for row in rows[:4])
    changes = sum(new.value > old.value for new, old in zip(rows[:5], rows[1:6]))
    factors = {
        "demanda": clamp(50 + HUNDRED * (sum(row.value for row in rows[:3]) / comparison - 1)),
        "evolución": Decimal(changes * 20),
        "competencia": HUNDRED / (1 + competitor_ratio),
        "margen": clamp(result["margin"] * 2),
        "capital": clamp(HUNDRED * (1 - Decimal(result["investment"]) / budget)),
        "riesgo": HUNDRED - result["risk"],
        "calidad y vigencia": HUNDRED - Decimal(age) * 3,
    }
    prior = {row.week_end: row.value for row in rows}
    historical = [prior.get(rows[0].week_end - timedelta(weeks=weeks)) for weeks in range(52, 56)]
    if all(value is not None for value in historical) and sum(historical[1:]) > 0:
        factors["estacionalidad"] = clamp(50 + HUNDRED * (historical[0] * 3 / sum(historical[1:]) - 1))
    total = sum(factors[key] * WEIGHTS[key] for key in factors) / sum(WEIGHTS[key] for key in factors)
    return {
        "value": int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
        "factors": factors, "series": series, "date": rows[0].week_end,
    }, ""


def quote_is_current(quote):
    if quote.valid_until < timezone.localdate():
        return False
    if not quote.retail_price_id:
        return True
    price = quote.retail_price
    now = timezone.now()
    return (price.source.usable and price.observed_at <= now <= price.valid_until
            and price.observed_at >= now - timedelta(days=7) and quote.purchase_clp == price.normal_clp)


def opportunities(user, criteria):
    today = timezone.localdate()
    quotes = user.privatequote_set.filter(valid_until__gte=today).select_related("retail_price__source")
    for field in ("category", "region"):
        if value := criteria[field]:
            quotes = quotes.filter(**{field: value})
    if criteria["commune"]:
        quotes = quotes.filter(commune__iexact=criteria["commune"])
    if product := criteria.get("q"):
        quotes = quotes.filter(product_name__icontains=product)
    for quote in quotes.order_by("-created_at", "-pk").iterator(chunk_size=100):
        if not quote_is_current(quote):
            continue
        result = resale(quote, criteria["budget"])
        if (
            result["investment"] <= criteria["budget"] and result["profit"] >= criteria["min_profit"]
            and result["margin"] is not None and result["margin"] >= criteria["min_margin"]
            and result["risk"] <= min(criteria["max_risk"], quote.risk_limit)
        ):
            yield quote, result

