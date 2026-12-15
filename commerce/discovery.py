from django.core.cache import cache
from django.db.models import Count, Max, Q, Sum
from django.utils import timezone

from .models import ProcurementArchive, ProcurementMetric
from .public_market_views import buyer_region_labels


def buyer_discovery(region, commune, plan_months, query=""):
    # Cache only public, bounded geographic keys. The budget stays outside this query.
    months = min(plan_months, 12)
    if query:
        return build_discovery(region, commune, months, query)
    return cache.get_or_set(
        f"buyer-discovery:{region}:{commune}:{months}", lambda: build_discovery(region, commune, months),
        timeout=300,
    )


def build_discovery(region, commune, months, query=""):
    archives = ProcurementArchive.objects.filter(kind="oc", month__lt=timezone.localdate().replace(day=1))
    if commune:
        archives = archives.filter(has_local_projection=True)
    recent = list(archives.order_by("-month").values("pk", "month", "observed_at")[:months])
    metrics = ProcurementMetric.objects.filter(
        archive_id__in=[archive["pk"] for archive in recent], stage="received",
        commune=commune,
    )
    if not commune:
        metrics = metrics.filter(region__in=buyer_region_labels(region))
    if query:
        metrics = metrics.filter(Q(product__icontains=query) | Q(category__icontains=query) | Q(product_code=query))
    counts = {"lines_total": Sum("lines"), "months": Count("archive_id", distinct=True)}
    if len(recent) >= 2:
        latest, previous = recent[:2]
        if (latest["month"].year - previous["month"].year) * 12 + latest["month"].month - previous["month"].month == 1:
            counts.update(current=Sum("lines", filter=Q(archive_id=latest["pk"])),
                          previous=Sum("lines", filter=Q(archive_id=previous["pk"])))
    products = list(metrics.exclude(product_code="").values("product_code", "category")
                    .annotate(product_name=Max("product"), **counts)
                    .order_by("-months", "-lines_total", "product_code", "category")[:6])
    categories = list(metrics.exclude(category__iexact="NA").exclude(category="Sin categoría informada")
                      .values("category").annotate(**counts).order_by("-lines_total", "category")[:4])
    for row in products + categories:
        row["change"] = None
        if row.get("current") is not None and row.get("previous"):
            row["change"] = 100 * (row["current"] - row["previous"]) / row["previous"]
    for row in products:
        category = row["category"].casefold()
        row["art"] = next((art for word, art in (
            ("alimento", "food"), ("tecnolog", "tech"), ("limpieza", "home"),
            ("vestuario", "fashion"), ("animal", "pets"),
        ) if word in category), "other")
    return {"products": products, "categories": categories, "archives": recent,
            "total": metrics.aggregate(total=Sum("lines"))["total"]}
