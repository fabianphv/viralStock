from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Prefetch
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.cache import add_never_cache_headers
from django.views.decorators.http import require_POST, require_http_methods, require_safe

from commerce.briefing import public_brief
from commerce.models import Alert, WatchSettings
from commerce.services import active_prices
from commerce.models import CATEGORIES

from .business import estimate
from .forms import (
    PrivateComparisonForm, ProfileForm, QuantityForm, ScenarioForm, SearchForm, ShoppingItemForm, ShoppingListForm, SignupForm,
)
from .models import Favorite, Profile, ShoppingItem, ShoppingList
from .geography import COMMUNES
from .prices import REFERENCES, REGIONS, chart_data, market_summary, series, variation


@require_safe
def home(request):
    summary = market_summary()
    featured = REFERENCES.filter(week_end=summary["latest"]).order_by("pk").first()
    history = list(series(featured).order_by("-week_start")[:12]) if featured else []
    alerts, budget = [], None
    favorites, locality = [], ""
    if request.user.is_authenticated:
        profile = getattr(request.user, "profile", None)
        if profile:
            locality = COMMUNES.get(profile.commune) or REGIONS.get(profile.region_code, "")
        alerts = list(Alert.objects.filter(user=request.user, read=False).order_by("-created_at")[:3])
        favorites = list(Favorite.objects.filter(user=request.user).select_related("reference").order_by("-pk")[:3])
        budget = WatchSettings.objects.filter(user=request.user).values_list("budget", flat=True).first()
    response = render(request, "experience/home.html", {
        "summary": summary, "featured": featured, "chart": chart_data(history),
        "brief": public_brief(), "alerts": alerts, "budget": budget,
        "favorites": favorites, "locality": locality,
        "categories": [(key, name) for key, name in CATEGORIES
                       if key in {"food", "tech", "phones", "perfume", "pets", "home", "care", "gaming", "fashion"}],
    })
    if request.user.is_authenticated:
        add_never_cache_headers(response)
    return response


@require_safe
def savings(request):
    params = request.GET.copy()
    preference = getattr(request.user, "profile", None) if request.user.is_authenticated else None
    if "region" not in params and request.user.is_authenticated:
        if preference and preference.region_code:
            params["region"] = str(preference.region_code)
    form = SearchForm(params)
    results = REFERENCES.none()
    week = None
    if form.is_valid():
        results = REFERENCES
        for field, column in (("q", "product__icontains"), ("region", "region_code"),
                              ("sector", "sector"), ("outlet", "outlet_type")):
            if value := form.cleaned_data[field]:
                results = results.filter(**{column: value})
        week = results.order_by("-week_start").values_list("week_start", flat=True).first()
        results = results.filter(week_start=week).order_by(
            "product", "unit", "region_code", "sector", "outlet_type", "pk",
        )
    page = Paginator(results, 18).get_page(request.GET.get("page"))
    params.pop("page", None)
    return render(request, "experience/savings.html", {
        "form": form, "page": page, "week": week, "filters": params.urlencode(),
        "region": REGIONS.get(form.cleaned_data.get("region")) if form.is_valid() else None,
        "uncovered": bool(form.is_valid() and form.cleaned_data["region"]
                          and not REFERENCES.filter(region_code=form.cleaned_data["region"]).exists()),
        "local_commune": preference.commune if preference and str(preference.region_code) == params.get("region") else "",
        "has_live_prices": active_prices().exists(),
    })


@require_safe
def detail(request, pk):
    reference = get_object_or_404(REFERENCES.select_related("source"), pk=pk)
    observations = series(reference)
    if request.GET.get("latest") == "1":
        return redirect("price", pk=observations.order_by("-week_start").first().pk)
    history = list(observations.filter(week_start__lte=reference.week_start).order_by("-week_start")[:52])
    compatible = REFERENCES.filter(
        source_id=reference.source_id, product=reference.product, product_group=reference.product_group,
        unit=reference.unit, week_start=reference.week_start, week_end=reference.week_end,
    ).exclude(pk=pk).order_by("average_clp", "region_code", "sector", "outlet_type", "pk")
    selected = request.GET.get("compare", "")
    target = compatible.filter(pk=int(selected)).first() if selected.isascii() and selected.isdecimal() and len(selected) <= 18 else None
    calculator = QuantityForm(request.GET) if "quantity" in request.GET else QuantityForm(initial={"quantity": 1})
    savings_total = None
    if target and calculator.is_valid():
        savings_total = (reference.average_clp - target.average_clp) * calculator.cleaned_data["quantity"]

    item_form = None
    favorite = False
    if request.user.is_authenticated:
        anchor = observations.order_by("week_start").values_list("pk", flat=True).first()
        favorite = Favorite.objects.filter(user=request.user, reference_id=anchor).exists()
        item_form = ShoppingItemForm(request.user, initial={"quantity": 1})
    return render(request, "experience/detail.html", {
        "reference": reference, "history": history, "chart": chart_data(history),
        "change": variation(reference, history[1] if len(history) > 1 else None),
        "previous": history[1] if len(history) > 1 else None,
        "compatible": compatible[:200], "calculator": calculator, "target": target,
        "savings_total": savings_total, "item_form": item_form, "favorite": favorite,
    })


@require_http_methods(["GET", "POST"])
def businesses(request):
    first = ScenarioForm(request.POST if request.method == "POST" else None, prefix="a")
    compare = request.method == "POST" and request.POST.get("compare") == "1"
    second = ScenarioForm(request.POST if compare else None, prefix="b", use_required_attribute=False)
    results = []
    if request.method == "POST":
        if first.is_valid():
            results.append(("Escenario A", estimate(first.cleaned_data)))
        if compare and second.is_valid():
            results.append(("Escenario B", estimate(second.cleaned_data)))
    difference = results[1][1]["profit"] - results[0][1]["profit"] if len(results) == 2 else None
    return render(request, "experience/business.html", {
        "first": first, "second": second, "compare": compare, "results": results, "difference": difference,
    })


@login_required
@require_http_methods(["GET", "POST"])
def private_comparison(request):
    preference = getattr(request.user, "profile", None)
    initial = {"region": preference.region_code, "commune": preference.commune} if preference else {}
    form = PrivateComparisonForm(request.POST if request.method == "POST" else None, initial=initial)
    result = None
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        first = data["first_price"] / data["first_amount"]
        second = data["second_price"] / data["second_amount"]
        result = {"first": first, "second": second, "difference": abs(first - second)}
    return render(request, "experience/private_comparison.html", {"form": form, "result": result})


@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = form.save()
            Profile.objects.create(user=user)
        login(request, user)
        return redirect("profile")
    return render(request, "experience/signup.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def profile(request):
    preferences = getattr(request.user, "profile", None)
    user = request.user
    form = ProfileForm(request.POST if request.method == "POST" else None, initial={
        "first_name": user.first_name, "last_name": user.last_name, "email": user.email,
        "region_code": preferences.region_code if preferences else None,
        "commune": preferences.commune if preferences else "",
        "theme": preferences.theme if preferences else "system",
    })
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            for field in ("first_name", "last_name", "email"):
                setattr(user, field, form.cleaned_data[field])
            user.save(update_fields=["first_name", "last_name", "email"])
            Profile.objects.update_or_create(user=user, defaults={
                "theme": form.cleaned_data["theme"], "region_code": form.cleaned_data["region_code"],
                "commune": form.cleaned_data["commune"],
            })
        messages.success(request, "Guardamos tus preferencias.")
        return redirect("profile")
    return render(request, "experience/profile.html", {"form": form})


@login_required
@require_POST
def favorite(request, pk):
    reference = get_object_or_404(REFERENCES, pk=pk)
    anchor = series(reference).order_by("week_start").values_list("pk", flat=True).first()
    if request.POST.get("action") == "remove":
        Favorite.objects.filter(user=request.user, reference_id=anchor).delete()
    else:
        Favorite.objects.get_or_create(user=request.user, reference_id=anchor)
    return redirect("price", pk=pk)


@login_required
@require_http_methods(["GET", "POST"])
def shopping(request):
    form = ShoppingListForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        ShoppingList.objects.create(user=request.user, **form.cleaned_data)
        return redirect("shopping")
    lists = request.user.shoppinglist_set.order_by("-created_at").prefetch_related(
        Prefetch("items", queryset=ShoppingItem.objects.select_related("reference").order_by("pk")),
    )
    totals = [
        (shopping_list, sum(
            (item.reference.average_clp * item.quantity for item in shopping_list.items.all()), Decimal(0),
        ))
        for shopping_list in lists
    ]
    favorites = Favorite.objects.filter(user=request.user).select_related("reference").order_by("reference__product")
    return render(request, "experience/shopping.html", {"form": form, "lists": totals, "favorites": favorites})


@login_required
@require_POST
def add_item(request, pk):
    reference = get_object_or_404(REFERENCES, pk=pk)
    form = ShoppingItemForm(request.user, request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest("Selecciona una lista propia y una cantidad válida.")
    ShoppingItem.objects.update_or_create(
        shopping_list=form.cleaned_data["shopping_list"], reference=reference,
        defaults={"quantity": form.cleaned_data["quantity"]},
    )
    messages.success(request, "Producto guardado en tu lista.")
    return redirect("shopping")


@login_required
@require_POST
def update_item(request, pk):
    item = get_object_or_404(ShoppingItem, pk=pk, shopping_list__user=request.user)
    if request.POST.get("action") == "remove":
        item.delete()
    else:
        form = QuantityForm(request.POST)
        if not form.is_valid():
            return HttpResponseBadRequest("Ingresa una cantidad válida.")
        ShoppingItem.objects.filter(pk=item.pk).update(quantity=form.cleaned_data["quantity"])
    return redirect("shopping")

