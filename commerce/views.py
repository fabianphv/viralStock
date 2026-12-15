from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from django.utils import timezone

from experience.prices import REFERENCES

from .alerts import refresh_alerts
from .context import INE_RELEASES
from .forms import AlertSettingsForm, CriteriaForm, QuoteForm, RadarForm, RetailForm
from .models import Alert, RssFavorite, RssTrend, SourceRun, TrendObservation, WatchSettings
from .trends_rss import PROVIDER, normalize
from .services import (
    active_prices, approved_sources, comparable_prices, opportunities, published_trends, quote_is_current,
    recent_weeks, resale, saturation, score, signal,
)


def trend_preview(weeks):
    if len(weeks) < 2:
        return ""
    values = [row.value for row in reversed(weeks)]
    low, high = min(values), max(values)
    points = []
    for index, value in enumerate(values):
        x = index * 120 / (len(values) - 1)
        y = 30 - (value - low) * 24 / (high - low) if high != low else 18
        points.append(f"{x:.2f},{y:.2f}")
    return " ".join(points)


@require_safe
def radar(request):
    form = RadarForm(request.GET)
    entries = published_trends().filter(Exists(TrendObservation.objects.filter(
        series=OuterRef("pk"), week_end__lte=timezone.localdate(),
    ))).order_by("name", "pk")
    if form.is_valid():
        for field in ("category", "region"):
            value = form.cleaned_data[field]
            if value:
                entries = entries.filter(**{field: value})
        if term := form.cleaned_data["q"]:
            entries = entries.filter(name__icontains=term)
    else:
        entries = entries.none()
    page = Paginator(entries, 18).get_page(request.GET.get("page"))
    page.object_list = page.object_list.select_related("source").prefetch_related(Prefetch(
        "observations",
        queryset=TrendObservation.objects.filter(week_end__lte=timezone.localdate()).order_by("-week_end")[:8],
        to_attr="preview_weeks",
    ))
    rows = []
    for entry in page:
        weeks = entry.preview_weeks
        rows.append((entry, weeks[0], signal(weeks), trend_preview(weeks)))
    params = request.GET.copy()
    params.pop("page", None)
    last_rss = SourceRun.objects.filter(provider=PROVIDER, status="ok").order_by("-started_at").first()
    signals = []
    saved = []
    if request.user.is_authenticated:
        saved = list(RssTrend.objects.filter(rssfavorite__user=request.user).order_by("term"))
    saved_ids = {row.pk for row in saved}
    rss_recent = bool(last_rss and last_rss.finished_at and last_rss.finished_at >= timezone.now() - timedelta(days=1))
    if rss_recent and form.is_valid() and not form.cleaned_data["region"]:
        capture = RssTrend.objects.filter(
            checked_at__gte=last_rss.started_at, checked_at__lte=last_rss.finished_at,
        ).order_by("-traffic_floor", "normalized")
        category = form.cleaned_data["category"]
        term = normalize(form.cleaned_data["q"])
        rank = 0
        previous = None
        for row in capture:
            if row.traffic_floor is not None and row.traffic_floor != previous:
                rank += 1
                previous = row.traffic_floor
            if (not category or row.category == category) and term in row.normalized:
                signals.append((row, rank if row.traffic_floor is not None else None, row.pk in saved_ids))
    return render(request, "commerce/radar.html", {
        "form": form, "rows": rows, "page": page, "filters": params.urlencode(), "ine": INE_RELEASES,
        "signals": signals, "last_rss": last_rss, "rss_recent": rss_recent, "saved": saved,
    })


@login_required
@require_POST
def rss_favorite(request, pk):
    trend = get_object_or_404(RssTrend, pk=pk)
    if request.POST.get("action") == "remove":
        RssFavorite.objects.filter(user=request.user, trend=trend).delete()
    else:
        RssFavorite.objects.get_or_create(user=request.user, trend=trend)
    return redirect("radar")


@require_safe
def trend_detail(request, pk):
    entry = get_object_or_404(published_trends(), pk=pk)
    recent = recent_weeks(entry, 26)
    summary = signal(recent)
    chart = [
        {"date": row.week_end.isoformat(), "average": float(row.value)}
        for row in reversed(recent)
    ]
    peers = []
    comparisons = []
    selected = None
    if entry.comparison_key:
        peers = list(published_trends().filter(
            source=entry.source, comparison_key=entry.comparison_key, metric=entry.metric,
            region=entry.region,
        ).exclude(pk=entry.pk).order_by("name"))
        selected = next((other for other in peers if str(other.pk) == request.GET.get("comparar")), None)
        if selected:
            other_values = {row.week_end: row.value for row in recent_weeks(selected, 26)}
            comparisons = [
                (row.week_end, row.value, other_values[row.week_end])
                for row in recent if row.week_end in other_values
            ]
    return render(request, "commerce/trend.html", {
        "entry": entry, "recent": recent, "summary": summary, "chart": chart,
        "saturated": saturation(entry, recent, summary),
        "peers": peers, "other_trend": selected, "comparisons": comparisons,
    })


@require_safe
def supermarkets(request):
    form = RetailForm(request.GET if request.GET else None)
    prices = []
    page = None
    if form.is_bound and form.is_valid():
        matches = comparable_prices(**form.cleaned_data)
        page = Paginator(matches, 24).get_page(request.GET.get("page"))
        prices = page.object_list
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "commerce/supermarkets.html", {
        "form": form, "prices": prices, "page": page, "filters": params.urlencode(),
        "has_live_prices": active_prices().exists(),
    })


@login_required
@require_http_methods(["GET", "POST"])
def quote_new(request, retail_pk=None, reference_pk=None):
    retail = get_object_or_404(active_prices(), pk=retail_pk) if retail_pk else None
    reference = get_object_or_404(REFERENCES, pk=reference_pk) if reference_pk else None
    form = QuoteForm(
        request.POST if request.method == "POST" else None,
        retail=retail, initial={"region": reference.region_code} if reference else {},
    )
    if request.method == "POST" and form.is_valid():
        quote = form.save(commit=False)
        quote.user = request.user
        quote.retail_price = retail
        quote.odepa_reference = reference
        quote.save()
        return redirect("quote-detail", pk=quote.pk)
    return render(request, "commerce/quote_new.html", {"form": form, "retail": retail, "reference": reference})


@login_required
@require_safe
def quote_detail(request, pk):
    quote = get_object_or_404(request.user.privatequote_set.select_related("odepa_reference", "retail_price__source"), pk=pk)
    if quote.retail_price_id and not quote.retail_price.source.usable:
        return render(request, "commerce/quote_restricted.html", status=403)
    saved = WatchSettings.objects.filter(user=request.user).first()
    submitted_budget = request.GET.get("budget")
    budget_form = CriteriaForm({"budget": submitted_budget, "min_profit": 0, "min_margin": 0, "max_risk": 100})
    if submitted_budget is not None and budget_form.is_valid():
        budget = budget_form.cleaned_data["budget"]
    else:
        budget = saved.budget if saved else None
    result = resale(quote, budget)
    rated, reason = score(quote, budget, result)
    return render(request, "commerce/quote_detail.html", {
        "quote": quote, "result": result, "rated": rated, "reason": reason, "budget": budget,
        "current": quote_is_current(quote),
    })


@login_required
@require_http_methods(["GET", "POST"])
def opportunity_search(request):
    settings = WatchSettings.objects.filter(user=request.user).first()
    form = CriteriaForm(request.POST if request.method == "POST" else None, instance=settings)
    matches = []
    if request.method == "POST" and form.is_valid():
        if "save" in request.POST:
            WatchSettings.objects.update_or_create(user=request.user, defaults=form.cleaned_data)
            messages.success(request, "Guardamos estos criterios para tus alertas.")
        matches = sorted(
            opportunities(request.user, form.cleaned_data), key=lambda pair: -pair[1]["profit"],
        )
    quotes = request.user.privatequote_set.filter(
        Q(retail_price__isnull=True) | Q(retail_price__source__in=approved_sources()),
    ).order_by("-created_at", "-pk")
    page = Paginator(quotes, 20).get_page(request.GET.get("page"))
    return render(request, "commerce/opportunities.html", {
        "form": form, "matches": matches, "searched": request.method == "POST" and form.is_valid(),
        "page": page, "quotes": page.object_list, "criteria": form.cleaned_data if form.is_bound else {},
    })


@login_required
@require_http_methods(["GET", "POST"])
def alerts(request):
    settings = WatchSettings.objects.filter(user=request.user).first()
    refresh = request.method == "POST" and "refresh" in request.POST
    form = AlertSettingsForm(request.POST if request.method == "POST" and not refresh else None, instance=settings)
    if refresh:
        if settings is None:
            settings, _ = WatchSettings.objects.get_or_create(user=request.user)
        refresh_alerts(request.user, settings)
        messages.success(request, "Actualizamos tus alertas con la información disponible.")
        return redirect("alerts")
    if request.method == "POST" and form.is_valid():
        WatchSettings.objects.update_or_create(user=request.user, defaults=form.cleaned_data)
        messages.success(request, "Guardamos tus preferencias de alertas.")
        return redirect("alerts")
    entries = Alert.objects.filter(user=request.user).filter(
        ~Q(kind=Alert.Kind.TREND) | Q(target_id__in=published_trends().values("pk")),
        ~Q(kind=Alert.Kind.MATCH) | Q(target_id__in=request.user.privatequote_set.filter(
            Q(retail_price__isnull=True) | Q(retail_price__source__in=approved_sources()),
        ).values("pk")),
    ).order_by("-created_at", "-pk")
    page = Paginator(entries, 24).get_page(request.GET.get("page"))
    return render(request, "commerce/alerts.html", {"form": form, "page": page})


@login_required
@require_POST
def read_alert(request, pk):
    alert = get_object_or_404(Alert, pk=pk, user=request.user)
    Alert.objects.filter(pk=alert.pk).update(read=True)
    return redirect("alerts")

