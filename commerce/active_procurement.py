import re
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from time import sleep
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from django.views.decorators.debug import sensitive_variables

from experience.geography import commune_code, region_code

from .models import ActivePublicNotice
from .provider_http import ProviderError, get_json


API = "https://api.mercadopublico.cl/servicios/v1/publico/licitaciones.json"
AGILE_API = "https://api2.mercadopublico.cl/v2/compra-agil"
CODE = re.compile(r"[0-9]+-[0-9]+-[A-Z0-9]+")
FRESHNESS = timedelta(hours=6)
SANTIAGO = ZoneInfo("America/Santiago")


def closing_time(value):
    if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}", value):
        return None
    try:
        stamp = datetime.fromisoformat(value)
    except ValueError:
        return None
    if stamp.tzinfo:
        return stamp
    # An ambiguous or skipped local hour cannot establish a safe deadline.
    early, late = (stamp.replace(tzinfo=SANTIAGO, fold=fold) for fold in (0, 1))
    return early if early.utcoffset() == late.utcoffset() else None


def buyer_location(buyer):
    region = region_code(str(buyer.get("RegionUnidad") or "").replace("’", "'"))
    commune_label = str(buyer.get("ComunaUnidad") or "")
    return region, commune_code(region, commune_label) if region else ""


def estimated_amount(value):
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and 0 < amount < 10**15 and amount == amount.quantize(Decimal(".01")):
            return amount
    except InvalidOperation:
        pass
    return None


@sensitive_variables("ticket")
def tender_rows(ticket, **query):
    payload = get_json(f"{API}?{urlencode(dict(query, ticket=ticket))}", max_bytes=8 * 1024 * 1024)
    if not isinstance(payload, dict) or not isinstance(payload.get("Listado"), list):
        raise ProviderError("ChileCompra no devolvió un listado válido. Revisa el ticket y el estado del servicio.")
    rows = payload["Listado"]
    if payload.get("Cantidad") != len(rows) or any(not isinstance(row, dict) for row in rows):
        raise ProviderError("ChileCompra devolvió un listado incompleto.")
    return rows


def notice_detail(code, row, now):
    if row.get("CodigoExterno") != code:
        raise ProviderError("La ficha de ChileCompra no corresponde al código consultado.")
    dates = row.get("Fechas") or {}
    deadline = closing_time(dates.get("FechaCierre") or row.get("FechaCierre"))
    title = str(row.get("Nombre") or "").strip()
    if str(row.get("CodigoEstado")) != "5" or not deadline or deadline <= now or not title:
        return None
    region, commune = buyer_location(row.get("Comprador") or {})
    currency = row.get("Moneda")
    currency = currency if isinstance(currency, str) and re.fullmatch("[A-Z]{3}", currency) else ""
    return ActivePublicNotice(
        code=code, title=title[:240], region=region, commune=commune, closing_at=deadline,
        checked_at=now, amount=estimated_amount(row.get("MontoEstimado")) if currency else None,
        published_at=closing_time(dates.get("FechaPublicacion")),
        currency=currency,
    )


@sensitive_variables("ticket")
def refresh_tenders(ticket, limit=40):
    now = timezone.now()
    candidates = {}
    for row in tender_rows(ticket, estado="activas"):
        code = row.get("CodigoExterno")
        deadline = closing_time(row.get("FechaCierre"))
        if isinstance(code, str) and len(code) <= 40 and CODE.fullmatch(code) and (
            str(row.get("CodigoEstado")) == "5" and deadline and deadline > now
        ):
            candidates[code] = deadline

    prior = {
        code: (checked_at, region, commune)
        for code, checked_at, region, commune in ActivePublicNotice.objects.filter(
            agile=False, closing_at__gt=now,
        ).values_list("code", "checked_at", "region", "commune")
    }
    epoch = datetime.min.replace(tzinfo=now.tzinfo)
    # Reserve part of the detail quota for known local buyers. New codes have no geography yet.
    local = sorted(
        (code for code in candidates.keys() & prior.keys() if prior[code][1] == 6),
        key=lambda code: (prior[code][2] != "06101", prior[code][0], candidates[code], code),
    )[:limit // 3]
    ordered = sorted(
        candidates.keys() - set(local),
        key=lambda code: (prior.get(code, (epoch,))[0], candidates[code], code),
    )
    missing = sorted(set(prior) - candidates.keys())
    with transaction.atomic():
        for offset in range(0, len(missing), 500):
            ActivePublicNotice.objects.filter(agile=False, pk__in=missing[offset:offset + 500]).update(closing_at=now)
    updated = 0
    for code in local + ordered[:limit - len(local)]:
        sleep(1)
        rows = tender_rows(ticket, codigo=code)
        if len(rows) != 1:
            raise ProviderError("ChileCompra no devolvió una ficha única.")
        notice = notice_detail(code, rows[0], now)
        if notice is None:
            ActivePublicNotice.objects.filter(pk=code, closing_at__gt=now).update(closing_at=now)
        else:
            ActivePublicNotice.objects.bulk_create([notice], update_conflicts=True, unique_fields=["code"],
                update_fields=["title", "region", "commune", "closing_at", "checked_at", "published_at", "amount", "currency"])
            updated += 1
    return {"added": updated, "detail": f"{len(candidates)} códigos activos en el listado nacional. {updated} fichas verificadas."}


@sensitive_variables("ticket")
def agile_payload(ticket, path="", **query):
    url = AGILE_API + path
    if query:
        url += "?" + urlencode(query)
    payload = get_json(url, headers={"ticket": ticket})
    if not isinstance(payload, dict) or payload.get("success") != "OK" or not isinstance(payload.get("payload"), dict):
        raise ProviderError("Compra Ágil no devolvió una respuesta válida.")
    return payload["payload"]


@sensitive_variables("ticket")
def refresh_agile(ticket):
    now = timezone.now()
    verified = {}
    complete_regions = set()
    # The regional pass gives O’Higgins a separate quota from the national pass.
    for region in (6, None):
        query = {"region": region} if region else {}
        for page in range(1, 7 if region else 3):
            payload = agile_payload(ticket, estado="publicada", tamano_pagina=50, numero_pagina=page, **query)
            rows = payload.get("items")
            pagination = payload.get("paginacion") or {}
            pages = pagination.get("total_paginas")
            if (not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows)
                or type(pages) is not int or pagination.get("numero_pagina") != page):
                raise ProviderError("Compra Ágil devolvió una página incompleta.")
            for row in rows:
                code = row.get("codigo")
                deadline = closing_time((row.get("fechas") or {}).get("fecha_cierre"))
                title = row.get("nombre")
                location = region_code(str((row.get("institucion") or {}).get("region", "")))
                if (not isinstance(code, str) or len(code) > 40 or not CODE.fullmatch(code)
                    or not re.fullmatch(r"[0-9]+-[0-9]+-COT[0-9]+", code)
                    or (row.get("estado") or {}).get("codigo") != "publicada"
                    or not deadline or deadline <= now or not isinstance(title, str) or not title.strip()
                    or (region and location != region)):
                    continue
                amounts = row.get("montos") or {}
                currency = amounts.get("moneda")
                currency = currency if isinstance(currency, str) and re.fullmatch("[A-Z]{3}", currency) else ""
                call = (row.get("convocatoria") or {}).get("estado_convocatoria")
                verified[code] = ActivePublicNotice(
                    code=code, agile=True, title=title.strip()[:240], closing_at=deadline, checked_at=now,
                    published_at=closing_time((row.get("fechas") or {}).get("fecha_publicacion")),
                    region=location if type(location) is int and 1 <= location <= 16 else None,
                    amount=estimated_amount(amounts.get("monto_disponible")) if currency else None,
                    currency=currency, call=call if call in (1, 2) else None,
                )
            if page >= pages:
                complete_regions.add(region)
                break
    with transaction.atomic():
        missing = list(ActivePublicNotice.objects.filter(agile=True, closing_at__gt=now)
                       .exclude(pk__in=verified).values_list("code", "region"))
        revoked = [code for code, region in missing if None in complete_regions or region in complete_regions]
        for offset in range(0, len(revoked), 500):
            ActivePublicNotice.objects.filter(pk__in=revoked[offset:offset + 500]).update(closing_at=now)
        ActivePublicNotice.objects.bulk_create(list(verified.values()), update_conflicts=True, unique_fields=["code"],
            update_fields=["title", "region", "closing_at", "checked_at", "published_at", "amount", "currency", "call"])
    return {"added": len(verified), "detail": "Compra Ágil: fichas abiertas verificadas en los listados regional y nacional."}


def active_notices(region, commune="", query="", *, agile=False):
    now = timezone.now()
    rows = ActivePublicNotice.objects.filter(
        agile=agile, region=region, closing_at__gt=now, checked_at__gte=now - FRESHNESS,
    )
    if commune:
        rows = rows.filter(commune=commune)
    if query:
        rows = rows.filter(title__icontains=query)
    return rows.order_by("closing_at", "code")[:8]
