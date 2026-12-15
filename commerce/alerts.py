from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from experience.prices import REFERENCES, variation

from .forms import CRITERIA_FIELDS
from .models import Alert
from .services import opportunities, published_trends, recent_weeks, signal


def refresh_alerts(user, settings):
    candidates = []
    today = timezone.localdate()
    if settings.notify_favorites:
        for favorite in user.favorite_set.select_related("reference"):
            reference = favorite.reference
            matching = REFERENCES.filter(
                region_code=reference.region_code, sector=reference.sector, outlet_type=reference.outlet_type,
                product_group=reference.product_group, product=reference.product, unit=reference.unit,
                week_end__lte=today,
            )
            latest = matching.order_by("-week_start", "-pk").first()
            if latest is None or latest.week_end < today - timedelta(days=21):
                continue
            previous = matching.filter(week_end__lt=latest.week_start).order_by("-week_start", "-pk").first()
            if previous is None:
                continue
            change = variation(latest, previous)
            if change is None or change == 0 or (change > 0 and change < settings.price_threshold):
                continue
            kind = "Disminución" if change < 0 else "Aumento relevante"
            formatted = (
                f"{change:+.2f} %".replace(".", ",")
                if abs(change) >= Decimal("0.005") else "Variación menor a 0,01 %"
            )
            candidates.append(Alert(
                user=user, kind=Alert.Kind.PRICE, event_key=f"price:{latest.pk}",
                title=f"{kind} · {latest.product}"[:200],
                text=f"{formatted} frente a la semana observada al {previous.week_end:%d/%m/%Y} · {latest.sector}"[:240],
                target_id=latest.pk,
            ))

    if settings.notify_trends:
        trends = published_trends()
        if settings.region:
            trends = trends.filter(region=settings.region)
        if settings.category:
            trends = trends.filter(category=settings.category)
        for trend in trends:
            weeks = recent_weeks(trend)
            summary = signal(weeks)
            if summary and summary[1] != "Estable":
                candidates.append(Alert(
                    user=user, kind=Alert.Kind.TREND, event_key=f"trend:{trend.pk}:{weeks[0].week_end}",
                    title=f"{summary[1]} · {trend.name}"[:200],
                    text=f"{trend.get_metric_display()} · semana al {weeks[0].week_end:%d/%m/%Y}",
                    target_id=trend.pk,
                ))

    if settings.notify_opportunities:
        filters = {field: getattr(settings, field) for field in CRITERIA_FIELDS}
        for quote, result in opportunities(user, filters):
            candidates.append(Alert(
                user=user, kind=Alert.Kind.MATCH, event_key=f"quote:{quote.pk}",
                title=f"Coincide con tu presupuesto · {quote.product_name}"[:200],
                text="Tu cotización privada coincide con los criterios y supuestos guardados.",
                target_id=quote.pk,
            ))

    Alert.objects.bulk_create(candidates, ignore_conflicts=True, batch_size=250)

