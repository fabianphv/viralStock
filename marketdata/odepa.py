import csv
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.request import urlopen

from django.db import transaction

from .models import DataSource, WeeklyReferencePrice

PORTAL = "https://datos.odepa.gob.cl"
DATASET_ID = "d4646b7f-0d2e-4567-b6fa-932b1a6bb3f3"
RESOURCE_2026 = "9f885df4-afeb-4b75-8bab-9334f79db00f"
KEY_FIELDS = (
    "region_code", "sector", "outlet_type", "product_group", "product", "unit", "week_start",
)
VALUE_FIELDS = ("week_end", "minimum_clp", "maximum_clp", "average_clp")
TEXT_FIELDS = {
    "sector": "Sector",
    "outlet_type": "Tipo de punto monitoreo",
    "product_group": "Grupo",
    "product": "Producto",
    "unit": "Unidad",
}
REQUIRED_COLUMNS = {
    *TEXT_FIELDS.values(), "Anio", "ID region", "Fecha inicio", "Fecha termino",
    "Precio minimo", "Precio maximo", "Precio promedio",
}


def discover_resource(year):
    with urlopen(f"{PORTAL}/api/3/action/package_show?id={DATASET_ID}", timeout=45) as response:
        result = json.load(response)
    if not result.get("success") or result["result"].get("license_id") != "cc-by":
        raise ValueError("Confirma la licencia de reutilización del recurso ODEPA.")
    matches = []
    for resource in result["result"]["resources"]:
        resource_id = resource["id"]
        prefix = f"{PORTAL}/dataset/{DATASET_ID}/resource/{resource_id}/download/"
        url = resource["url"]
        if (
            re.fullmatch(r"[0-9a-f-]{36}", resource_id)
            and url.startswith(prefix)
            and re.fullmatch(rf"[\w-]*{year}\.csv", url[len(prefix):], flags=re.IGNORECASE)
        ):
            matches.append((resource_id, url))
    if len(matches) != 1:
        raise ValueError(f"Se esperaba un recurso CSV oficial de ODEPA para {year}.")
    return matches[0]


def parse_price(row, region_code):
    fields = {}
    for field, column in TEXT_FIELDS.items():
        value = row[column].strip()
        if not value or len(value) > WeeklyReferencePrice._meta.get_field(field).max_length:
            raise ValueError(f"Texto inválido en {column}.")
        fields[field] = value

    week_start = date.fromisoformat(row["Fecha inicio"].strip())
    week_end = date.fromisoformat(row["Fecha termino"].strip())
    minimum = int(row["Precio minimo"])
    maximum = int(row["Precio maximo"])
    average = Decimal(row["Precio promedio"].strip().replace(",", "."))
    if week_end < week_start or not 0 <= minimum <= maximum <= 2147483647:
        raise ValueError("Fechas o extremos de precio fuera de rango.")
    if not average.is_finite() or not minimum <= average <= maximum:
        raise ValueError("Promedio fuera del rango observado.")
    if average != average.quantize(Decimal("0.000001")):
        raise ValueError("El promedio tiene más de seis decimales significativos.")
    return WeeklyReferencePrice(
        **fields, region_code=region_code, week_start=week_start, week_end=week_end,
        minimum_clp=minimum, maximum_clp=maximum,
        average_clp=average,
    )


def read_prices(stream, year, region=None):
    header = stream.readline()
    delimiter = ";" if header.count(";") > header.count(",") else ","
    columns = [column.strip() for column in next(csv.reader([header], delimiter=delimiter))]
    if not REQUIRED_COLUMNS.issubset(columns) or len(columns) != len(set(columns)):
        raise ValueError("El CSV no contiene las columnas esperadas de ODEPA.")
    reader = csv.DictReader(stream, fieldnames=columns, delimiter=delimiter, strict=True)
    prices = {}
    coverage = Counter()
    rejected = Counter()
    duplicates = 0
    for row in reader:
        try:
            region_code = int(row["ID region"])
            if not 1 <= region_code <= 16:
                raise ValueError("Código de región inválido.")
            if region is not None and region_code != region:
                continue
            if None in row or None in row.values():
                raise ValueError("Cantidad de columnas inválida.")
            if int(row["Anio"]) != year:
                raise ValueError("El año declarado de la fila difiere del año del recurso.")
            price = parse_price(row, region_code)
        except (ValueError, InvalidOperation, TypeError) as error:
            rejected[str(error)] += 1
            continue
        key = tuple(getattr(price, field) for field in KEY_FIELDS)
        if key in prices:
            existing = prices[key]
            if any(getattr(price, field) != getattr(existing, field) for field in VALUE_FIELDS):
                raise ValueError(f"Observaciones en conflicto para la misma clave, línea {reader.line_num + 1}.")
            duplicates += 1
            continue
        prices[key] = price
        coverage[region_code] += 1
    return prices.values(), coverage, rejected, duplicates


@transaction.atomic
def store_prices(prices, year, resource_id):
    source, _ = DataSource.objects.update_or_create(
        slug=f"odepa-precios-consumidor-{year}",
        defaults={
            "name": f"ODEPA · Precios al consumidor {year}",
            "resource_url": f"{PORTAL}/dataset/precios-consumidor/resource/{resource_id}",
            "license_name": "Creative Commons Attribution",
            "attribution": "Oficina de Estudios y Políticas Agrarias (ODEPA), Chile.",
        },
    )
    observations = WeeklyReferencePrice.objects.filter(source=source)
    before = observations.count()
    for price in prices:
        price.source_id = source.pk
    WeeklyReferencePrice.objects.bulk_create(
        prices, batch_size=1000, update_conflicts=True,
        update_fields=VALUE_FIELDS, unique_fields=("source", *KEY_FIELDS),
    )
    after = observations.count()
    return after - before, after
