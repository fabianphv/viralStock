import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal
from urllib.parse import urlencode
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from .models import WholesaleReference, WholesaleSnapshot
from .provider_http import get_json

PORTAL = "https://datos.odepa.gob.cl/api/3/action/"
DATASET = "precios-mayoristas-de-frutas-y-hortalizas"
PROVIDER = "odepa-mayorista"
PAGE = 1500
DIMENSIONS = {
    "market": "Mercado", "product": "Producto", "variety": "Variedad / Tipo",
    "quality": "Calidad", "unit": "Unidad de comercializacion", "origin": "Origen",
}


def ckan(action, **params):
    result = get_json(PORTAL + action + "?" + urlencode(params))
    if not result.get("success"):
        raise ValueError("ODEPA no confirmó la consulta.")
    return result["result"]


def observation(row, resource):
    day = date.fromisoformat(row["Fecha"])
    region = int(row["ID region"])
    values = {name: row[column].strip() for name, column in DIMENSIONS.items()}
    for name, value in values.items():
        if len(value) > WholesaleReference._meta.get_field(name).max_length:
            raise ValueError("Dimensión demasiado extensa.")
    if not values["market"] or not values["product"] or not values["unit"] or not 1 <= region <= 16:
        raise ValueError("Faltan dimensiones básicas.")
    prices = [Decimal(row[column].replace(",", ".")) for column in ("Precio minimo", "Precio promedio", "Precio maximo")]
    if any(not price.is_finite() or not 0 <= price < 10**12 for price in prices) or not prices[0] <= prices[1] <= prices[2]:
        raise ValueError("Precios mayoristas inválidos.")
    volume = int(row["Volumen"])
    if not 0 <= volume < 2**63:
        raise ValueError("Volumen fuera de rango.")
    key = [day.isoformat(), region, row["Subsector"].strip(), *values.values()]
    digest = hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()
    return WholesaleReference(
        identity=digest, resource=resource, day=day, region=region, **values,
        volume=volume, minimum=prices[0], average=prices[1], maximum=prices[2],
    )


def read_period(resource_id, days):
    filters = json.dumps({"Fecha": days})
    published_total = None
    offset = 0
    prices = {}
    invalid = 0
    for _ in range(35):
        page = ckan("datastore_search", resource_id=str(resource_id), filters=filters,
                    limit=PAGE, offset=offset, sort="_id asc", include_total="true")
        rows = page["records"]
        total = page["total"]
        if published_total is not None and total != published_total:
            raise ValueError("El total de ODEPA cambió durante la descarga.")
        published_total = total
        for row in rows:
            if row.get("Fecha") not in days:
                raise ValueError("ODEPA devolvió fechas fuera del filtro solicitado.")
            try:
                price = observation(row, resource_id)
            except (ValueError, ArithmeticError, KeyError, TypeError, AttributeError):
                invalid += 1
                continue
            existing = prices.get(price.identity)
            if existing and any(getattr(existing, name) != getattr(price, name)
                                for name in ("volume", "minimum", "maximum", "average")):
                raise ValueError("ODEPA devolvió dos valores distintos para la misma observación.")
            prices[price.identity] = price
        offset += len(rows)
        if offset == total:
            return prices, invalid
        if not rows or offset > total:
            break
    raise ValueError("La consulta mayorista no se completó dentro del límite de paginación.")


def refresh(days=30):
    today = timezone.localdate()
    dates = [today - timedelta(days=i) for i in range(days)]
    metadata = ckan("package_show", id=DATASET)
    if metadata.get("license_id") != "cc-by":
        raise ValueError("La licencia publicada de ODEPA cambió. Revisa antes de importar.")
    before = WholesaleReference.objects.count()
    scanned = skipped = invalid = 0
    for year in sorted({day.year for day in dates}):
        resources = [row for row in metadata["resources"] if row.get("datastore_active")
                     and row.get("format", "").upper() == "CSV" and str(year) in row["name"]]
        if not resources and year == today.year:
            continue
        if len(resources) != 1:
            raise ValueError(f"No se identificó el recurso anual mayorista de {year}.")
        resource = resources[0]
        resource_id = UUID(resource["id"])
        fingerprint = "|".join(str(resource.get(field) or "") for field in ("hash", "last_modified"))[:160]
        scope = f"{days}:{fingerprint}"[:160]
        if fingerprint != "|" and WholesaleSnapshot.objects.filter(resource=resource_id, fingerprint=scope).exists():
            skipped += 1
            continue
        prices, rejected = read_period(resource_id, [day.isoformat() for day in dates if day.year == year])
        invalid += rejected
        with transaction.atomic():
            WholesaleReference.objects.bulk_create(
                prices.values(), batch_size=500, update_conflicts=True, unique_fields=["identity"],
                update_fields=["resource", "volume", "minimum", "maximum", "average"],
            )
            WholesaleSnapshot.objects.update_or_create(resource=resource_id, defaults={"fingerprint": scope})
        scanned += len(prices)
    return {"added": WholesaleReference.objects.count() - before,
            "detail": f"{scanned} observaciones leídas; {invalid} incompatibles; {skipped} recursos sin cambios."}

