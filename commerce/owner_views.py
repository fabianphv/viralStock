import os
from functools import wraps
from io import StringIO

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db.models import Count, Max, Min
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_variables
from django.views.decorators.http import require_http_methods, require_safe

from experience.prices import REGIONS, REFERENCES

from . import bacan, google_trends, meli, pricto
from .models import CATEGORIES, CommercialSource, HistoricalRetailPrice, SourceRun, TrendObservation, validate_gtin
from .provider_http import ProviderError
from .services import approved_sources
from .source_log import record


def owner_required(view):
    @login_required
    @wraps(view)
    def restricted(request, *args, **kwargs):
        if not (request.user.is_superuser and request.user.is_active):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return restricted


class GoogleUpload(forms.Form):
    file = forms.FileField(label="CSV oficial", widget=forms.FileInput(attrs={"accept": ".csv,text/csv"}))
    category = forms.ChoiceField(label="Categoría", choices=CATEGORIES)
    original_url = forms.URLField(label="Enlace del gráfico oficial en Chile", assume_scheme="https")
    reviewed = forms.BooleanField(label="Verifiqué la procedencia, la escala y las condiciones de reutilización")


class PrictoLookup(forms.Form):
    gtin = forms.CharField(label="GTIN", max_length=14, validators=[validate_gtin])


def panel_context(user):
    odepa = REFERENCES.aggregate(count=Count("pk"), latest=Max("week_end"))
    source_rows = {s.integration_key: s for s in CommercialSource.objects.exclude(integration_key__isnull=True)}
    history = HistoricalRetailPrice.objects.filter(source__in=approved_sources())
    google = TrendObservation.objects.filter(series__source=source_rows.get("google-trends"))
    api_run = SourceRun.objects.filter(
        provider="pricto", mode="live", remaining__isnull=False, status="ok",
    ).order_by("-started_at").first()
    return {
        "odepa": odepa, "regions": [REGIONS[code] for code in REFERENCES.order_by().values_list("region_code", flat=True).distinct()],
        "history": history.aggregate(count=Count("pk"), first=Min("checked_on"), latest=Max("checked_on")),
        "chains": list(history.order_by("chain").values_list("chain", flat=True).distinct()),
        "google": google.aggregate(count=Count("pk"), latest=Max("week_end")),
        "google_form": GoogleUpload(), "pricto_form": PrictoLookup(),
        "meli_configured": meli.configured(), "meli_connected": meli.connected(user.pk),
        "pricto_key": bool(os.environ.get("VIRALSTOCK_PRICTO_API_KEY")),
        "commitment": pricto.credits_committed(timezone.now()),
        "api_run": api_run, "runs": SourceRun.objects.order_by("-started_at")[:25],
        "meli_approved": bool(source_rows.get("meli") and source_rows["meli"].usable),
        "pricto_approved": bool(source_rows.get("pricto") and source_rows["pricto"].usable),
    }


@owner_required
@never_cache
@require_http_methods(["GET", "POST"])
def sources(request):
    if request.method == "GET":
        return render(request, "commerce/sources.html", panel_context(request.user))
    action = request.POST.get("action")
    try:
        if action == "bacan":
            def update_bacan():
                result = bacan.import_snapshot(bacan.download_snapshot())
                result["detail"] = f"{result['read']} filas validadas; {result['duplicates']} ya presentes."
                return result
            result = record("bacan", "importación", update_bacan)
            messages.success(request, f"Bacán: {result['added']} precios históricos nuevos.")
        elif action == "odepa":
            def update_odepa():
                before = REFERENCES.count()
                call_command("import_odepa", stdout=StringIO(), stderr=StringIO())
                return {"added": REFERENCES.count() - before}
            result = record("odepa", "actualización", update_odepa)
            messages.success(request, f"ODEPA: {result['added']} referencias nuevas.")
        elif action == "google":
            form = GoogleUpload(request.POST, request.FILES)
            if not form.is_valid():
                return render(request, "commerce/sources.html", panel_context(request.user) | {"google_form": form})
            parsed = form.cleaned_data
            result = record("google-trends", "importación", lambda: google_trends.import_export(
                parsed["file"].read(google_trends.LIMIT + 1), parsed["category"], parsed["original_url"],
            ))
            messages.success(request, f"{result['added']} puntos de Google Trends nuevos. {result['detail']}")
        elif action in {"pricto_live", "pricto_test"}:
            form = PrictoLookup(request.POST)
            if not form.is_valid():
                return render(request, "commerce/sources.html", panel_context(request.user) | {"pricto_form": form})
            test = action == "pricto_test"
            prices = pricto.lookup(form.cleaned_data["gtin"], test=test)
            return render(request, "commerce/sources.html", panel_context(request.user) | {
                "pricto_form": form, "prices": prices, "test_data": test, "show_prices": True,
            })
        elif action == "meli_link":
            return redirect(meli.start(request.session))
        elif action == "meli_trends":
            result = record("meli", "consulta privada", lambda: {"rows": meli.trends(request.user.pk)})
            return render(request, "commerce/sources.html", panel_context(request.user) | {
                "meli_rows": result["rows"], "show_meli": True,
            })
        else:
            messages.error(request, "Selecciona una operación del panel.")
    except (OSError, CommandError, ValueError) as error:
        messages.error(request, str(error)[:300] if isinstance(error, (CommandError, ValueError)) else "La descarga no pudo completarse.")
    return redirect("sources")


@never_cache
@require_safe
@sensitive_variables()
def meli_callback(request):
    if not (request.user.is_authenticated and request.user.is_active and request.user.is_superuser):
        raise PermissionDenied

    def connect():
        meli.finish(request.user.pk, request.session, request.GET.get("state"), request.GET.get("code"))
        return {}

    try:
        record("meli", "OAuth", connect)
    except ProviderError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Mercado Libre vinculado para consultas privadas.")
    return redirect("sources")

