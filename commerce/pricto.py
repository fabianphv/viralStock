import hashlib
import os
import time
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

from django.core.cache.backends.locmem import LocMemCache
from django.db import transaction
from django.db.models import F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.debug import sensitive_variables

from .models import CommercialSource, SourceRun, normalize_gtin, validate_gtin
from .provider_http import ProviderError, get_json

BASE = "https://pricto.dev/v1"
TEST_KEY = "sk_test_sandbox"
LIMIT = 100
PER_CALL = 5
PRODUCT_CACHE = LocMemCache("pricto-owner-only", {})


def credits_committed(now):
    return SourceRun.objects.filter(
        provider="pricto", mode="live", started_at__gte=now - timedelta(days=31),
    ).aggregate(total=Sum(Coalesce("credits_used", "credits_reserved")))["total"] or 0


@transaction.atomic
def reserve(source, reference, mode):
    # La actualización sin cambio obtiene el bloqueo de escritura también en SQLite.
    CommercialSource.objects.filter(pk=source.pk).update(authorized=F("authorized"))
    source.refresh_from_db()
    if mode == "live" and not source.usable:
        raise ProviderError("Pricto requiere una revisión vigente de permisos.")
    now = timezone.now()
    recent = SourceRun.objects.filter(provider="pricto", mode=mode)
    if recent.filter(started_at__gte=now - timedelta(seconds=3)).exists():
        raise ProviderError("Espera tres segundos entre operaciones de Pricto.")
    if recent.filter(reference=reference, started_at__gte=now - timedelta(hours=24)).exclude(
        status="error", credits_used=0,
    ).exists():
        raise ProviderError("La consulta ya se procesó o intentó en las últimas 24 horas.")
    amount = PER_CALL if mode == "test" else min(PER_CALL, LIMIT - credits_committed(now))
    if amount <= 0:
        raise ProviderError("Se alcanzó el límite local de 100 créditos.")
    return SourceRun.objects.create(
        provider="pricto", mode=mode, operation="precios", reference=reference,
        credits_reserved=0 if mode == "test" else amount,
    ), amount


def parse_prices(payload, test):
    meta = payload["meta"]
    warnings = meta.get("warnings") or []
    if not test and any("synthetic" in str(warning).lower() for warning in warnings):
        raise ProviderError("La respuesta contiene una marca de datos sintéticos.")
    attribution = meta.get("attribution", {}).get("text")
    if not attribution:
        raise ProviderError("La respuesta carece de la atribución requerida.")
    rows = []
    for price in payload["data"]["prices"]:
        address = urlsplit(price["url"])
        observed = parse_datetime(price["observed_at"])
        amount = price["price"]
        if (address.scheme != "https" or not address.hostname or address.username or not observed
                or timezone.is_naive(observed) or observed > timezone.now() or price["currency"] != "CLP"
                or type(amount) is not int or amount <= 0 or price["match"]["kind"] != "identical"
                or price["match"].get("method") != "gtin"):
            continue
        rows.append({
            "retailer": price["retailer"]["name"], "url": price["url"], "observed_at": observed,
            "price": amount, "store_id": price.get("store_id"), "attribution": attribution,
        })
    return rows


@sensitive_variables("key", "headers", "payload", "account")
def lookup(gtin, *, test=False):
    validate_gtin(gtin)
    mode = "test" if test else "live"
    key = TEST_KEY if test else os.environ.get("VIRALSTOCK_PRICTO_API_KEY", "")
    if not key or (not test and key.startswith("sk_test_")):
        raise ProviderError("Configura una clave real del plan gratuito fuera del código.")
    if test:
        source, _ = CommercialSource.objects.get_or_create(integration_key="pricto", defaults={
            "name": "Pricto", "terms_url": "https://pricto.dev/terminos", "attribution": "Pricto",
            "rights_evidence": "Prueba de sandbox pública. Pendiente revisión para el entorno real.",
            "reviewed_on": timezone.localdate(),
        })
    else:
        source = CommercialSource.objects.filter(integration_key="pricto").first()
        if not source or not source.usable:
            raise ProviderError("Aprueba primero los términos de Pricto para este uso.")
    identity = hashlib.sha256(normalize_gtin(gtin).encode()).hexdigest()
    cache_key = f"{mode}:{identity}"
    if not test and source.cache_minutes:
        cached = PRODUCT_CACHE.get(cache_key)
        if cached and cached[0] >= timezone.now() - timedelta(minutes=source.cache_minutes):
            return cached[1]
    run, cap = reserve(source, identity, mode)
    sent = False
    try:
        headers = {"Authorization": f"Bearer {key}"}
        account = get_json(f"{BASE}/account", headers)["data"]
        if account["environment"] != mode:
            raise ProviderError("La clave corresponde al entorno incorrecto.")
        if not test:
            credits = account["credits"]
            balance = credits["balance"]
            if (account["plan"].lower() != "free" or credits["included_monthly"] != LIMIT
                    or type(balance) is not int or not 0 <= balance <= LIMIT):
                raise ProviderError("La cuenta no coincide con el plan Free de 100 créditos.")
            run.remaining = balance
            cap = min(balance, cap)
            if cap < 1:
                raise ProviderError("La cuenta gratuita no tiene créditos disponibles.")
        time.sleep(1.1)
        source.refresh_from_db()
        if not test and not source.usable:
            raise ProviderError("La autorización de Pricto cambió antes de la consulta.")
        query = urlencode({"max_credits": cap, "match_kinds": "identical", "min_confidence": "0.99"})
        sent = True
        payload = get_json(f"{BASE}/products/{gtin}/prices?{query}", headers)
        meta = payload["meta"]
        charged = meta["credits_charged"]
        if type(charged) is not int or not 0 <= charged <= cap:
            raise ProviderError("El proveedor no confirmó un consumo dentro del límite.")
        run.credits_used = 0 if test else charged
        if not test:
            remaining = meta.get("credits_remaining")
            if type(remaining) is int and 0 <= remaining <= LIMIT:
                run.remaining = remaining
        rows = parse_prices(payload, test)
        run.status = "ok"
        run.count = len(rows)
        if not test and source.cache_minutes:
            PRODUCT_CACHE.set(cache_key, (timezone.now(), rows), min(source.cache_minutes, 30) * 60)
        return rows
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        run.status = "error"
        run.detail = str(error)[:300] if isinstance(error, ProviderError) else "Respuesta inesperada de Pricto."
        if not sent or test:
            run.credits_used = 0
        raise ProviderError(run.detail) from None
    finally:
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "detail", "count", "credits_used", "remaining", "finished_at"])

