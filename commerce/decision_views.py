from heapq import nlargest

from django import forms
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from experience.prices import REGIONS
from experience.geography import COMMUNES, CommuneFormMixin, commune_code, region_code

from .active_procurement import active_notices
from .discovery import buyer_discovery
from .models import WatchSettings
from .opportunity_engine import estimate_pairs, market_pairs
from .plans import limits_for
from .services import opportunities
from .trends_rss import recent_matching_signals


class ScenarioFilter(CommuneFormMixin, forms.Form):
    store_commune_name = False
    region = forms.TypedChoiceField(
        label="Región", coerce=int, choices=[("", "Elige una región"), *REGIONS.items()],
    )
    commune = forms.ChoiceField(required=False)
    category = forms.ChoiceField(label="Grupo ODEPA", required=False, choices=[
        ("", "Todos"), ("frut", "Frutas"), ("hort", "Hortalizas"),
    ])
    q = forms.CharField(label="Producto, servicio o rubro", required=False, max_length=90)
    budget = forms.IntegerField(label="Presupuesto (CLP)", min_value=1, max_value=2_000_000_000)
    lots = forms.IntegerField(label="Presentaciones mayoristas a comprar", min_value=1, max_value=1000, initial=1)
    transport = forms.IntegerField(label="Transporte total (CLP)", min_value=0, max_value=2_000_000_000)
    extra = forms.IntegerField(label="Otros gastos e impuestos (CLP)", min_value=0, max_value=2_000_000_000)
    commission = forms.DecimalField(label="Comisión sobre las ventas (%)", min_value=0, max_value=100,
                                    max_digits=5, decimal_places=2)
    loss = forms.DecimalField(label="Merma o inventario no vendido (%)", min_value=0, max_value=100,
                              max_digits=5, decimal_places=2)


@require_http_methods(["GET", "POST", "HEAD"])
@never_cache
def decision_engine(request):
    initial = {"transport": 0, "extra": 0, "commission": 0, "loss": 0}
    if request.method != "POST" and request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        if profile:
            initial.update(region=profile.region_code, commune=profile.commune)
        preferences = WatchSettings.objects.filter(user=request.user).first()
        if preferences:
            if preferences.budget:
                initial["budget"] = preferences.budget
            if not initial.get("region") and preferences.region in REGIONS:
                initial.update(region=preferences.region, commune=preferences.commune)
    if request.method != "POST" and (selected := region_code(request.GET.get("region", ""))):
        initial.update(region=selected, commune=commune_code(selected, request.GET.get("commune", "")))
    form = ScenarioFilter(request.POST if request.method == "POST" else None, initial=initial)
    plan = limits_for(request.user)
    valid = form.is_valid()
    location = form.cleaned_data if valid else initial
    region = location.get("region")
    commune = commune_code(region, location.get("commune") or "")
    local_pairs = [row for row in market_pairs() if row[0].region_code == region and (
        not commune or commune_code(region, row[0].sector) == commune
    )]
    results, count = estimate_pairs(form.cleaned_data, plan.opportunities) if valid and local_pairs else ([], 0)
    private = []
    if valid and request.user.is_authenticated and not form.cleaned_data["category"]:
        criteria = {
            "budget": form.cleaned_data["budget"], "region": region, "commune": COMMUNES.get(commune, ""),
            "q": form.cleaned_data["q"], "category": "",
            "min_profit": 1, "min_margin": 0, "max_risk": 100,
        }
        private = nlargest(plan.opportunities, opportunities(request.user, criteria), key=lambda item: item[1]["profit"])
    return render(request, "commerce/decision_engine.html", {
        "form": form, "results": results, "total": count, "plan": plan,
        "paired_count": len(local_pairs),
        "uncovered": bool(region and not local_pairs),
        "selected_region": region,
        "selected_commune": commune,
        "location_name": COMMUNES.get(commune) or REGIONS.get(region),
        "discovery": buyer_discovery(region, commune, plan.public_months, location.get("q", "")) if region else None,
        "private": private,
        "tender_notices": active_notices(region, commune, location.get("q", "")) if region else (),
        "agile_notices": active_notices(region, query=location.get("q", ""), agile=True) if region else (),
        "emerging": recent_matching_signals(location.get("q", "")),
        "presets": (10000, 25000, 50000, 100000, 250000),
    })

