from datetime import timedelta

from django.core.cache import cache
from django.db.models import F, FloatField, OuterRef, Subquery, Sum
from django.db.models.functions import Cast
from django.utils import timezone

from experience.prices import REFERENCES, market_summary

from .models import HistoricalRetailPrice, ProcurementArchive, ProcurementMetric, RssTrend, SourceRun, WholesaleReference
from .opportunity_engine import market_pairs
from .services import approved_sources, published_trends, recent_weeks, signal


def public_brief():
    return cache.get_or_set("public-commercial-brief-v2", build_brief, timeout=300)


def build_brief():
    rss_run = SourceRun.objects.filter(provider="google-rss", status="ok").order_by("-finished_at").first()
    rss = None
    if rss_run and rss_run.finished_at >= timezone.now() - timedelta(days=1):
        rss = RssTrend.objects.filter(checked_at__range=(rss_run.started_at, rss_run.finished_at)).order_by(
            F("traffic_floor").desc(nulls_last=True), "pk",
        ).first()
    history = HistoricalRetailPrice.objects.filter(source__in=approved_sources()).order_by("-checked_on").values_list("checked_on", flat=True).first()
    wholesale = WholesaleReference.objects.order_by("-day").values_list("day", flat=True).first()
    weekly = market_summary()["latest"]
    previous = REFERENCES.filter(
        source_id=OuterRef("source_id"), region_code=OuterRef("region_code"), sector=OuterRef("sector"),
        outlet_type=OuterRef("outlet_type"), product_group=OuterRef("product_group"),
        product=OuterRef("product"), unit=OuterRef("unit"), week_end__lt=OuterRef("week_start"),
    ).order_by("-week_start")
    drops = list(REFERENCES.filter(week_end=weekly, average_clp__gt=0).annotate(
        baseline=Subquery(previous.values("average_clp")[:1]),
    ).filter(baseline__gt=F("average_clp")).annotate(
        change=100 * (Cast("average_clp", FloatField()) / Cast("baseline", FloatField()) - 1),
    ).order_by("change", "pk")[:3]) if weekly else []
    archive = ProcurementArchive.objects.filter(kind="oc").order_by("-month").first()
    categories = list(ProcurementMetric.objects.filter(archive=archive, stage="received", commune="").values("category")
                      .annotate(lines_total=Sum("lines")).order_by("-lines_total", "category")[:3]) if archive else []
    history_signal = None
    for candidate in published_trends().filter(metric="search").order_by("-pk")[:12]:
        observations = recent_weeks(candidate)
        movement = signal(observations)
        if movement and movement[0] > 0:
            history_signal = (candidate, movement[0], observations[0].week_end)
            break
    return {
        "pairs": len(market_pairs()), "rss": rss, "rss_run": rss_run, "bacan_date": history,
        "wholesale_date": wholesale, "weekly_date": weekly, "archive": archive,
        "categories": categories, "history_signal": history_signal, "drops": drops,
    }

