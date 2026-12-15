import csv
import hashlib
from datetime import date
from decimal import Decimal
from io import StringIO
from urllib.parse import urlsplit
from urllib.request import urlopen

from django.db import transaction
from django.utils import timezone

from .models import CommercialSource, HistoricalRetailPrice, normalize_gtin, validate_gtin

DOI = "https://doi.org/10.5281/zenodo.24536923"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
REVISION = "0b48bd98ce790f6cd8c5aca8fb0e4d1c6d448391"
SHA256 = "ebca098bbb991dfdf07111bb73e3209f040dad093ee3779a8c532c8492e979c1"
URL = (
    "https://huggingface.co/datasets/bacan/chile-supermarket-prices-2026-11/resolve/"
    f"{REVISION}/chile_supermarket_prices_2026-11.csv"
)
LIMIT = 24 * 1024 * 1024
CHAINS = {
    "Alvi": "www.alvi.cl", "Central Mayorista": "www.centralmayorista.cl",
    "Líder": "www.lider.cl", "Jumbo": "www.jumbo.cl", "Santa Isabel": "www.santaisabel.cl",
    "Unimarc": "www.unimarc.cl", "aCuenta": "www.acuenta.cl",
}
WHOLESALE = {"Alvi", "Central Mayorista"}
COLUMNS = set(
    "chain chain_product_id name brand category barcode barcode_source price_clp list_price_clp "
    "on_sale price_covers_kg pack_units in_stock checked_on page_check large_price_move url".split()
)


def download_snapshot():
    with urlopen(URL, timeout=60) as response:
        return response.read(LIMIT + 1)


def parse_snapshot(raw):
    rows = csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if set(rows.fieldnames or []) != COLUMNS or len(rows.fieldnames) != len(COLUMNS):
        raise ValueError("El CSV no tiene las columnas de la instantánea Bacán v1.0.0.")
    parsed = {}
    duplicates = 0
    for row in rows:
        try:
            if None in row or None in row.values():
                raise ValueError("Fila incompleta")
            chain = row["chain"]
            sku = row["chain_product_id"]
            name = row["name"]
            link = urlsplit(row["url"])
            if not sku or not name or link.scheme != "https" or link.netloc != CHAINS[chain] or not link.path:
                raise ValueError("Identidad o URL de cadena inválida")
            checked = date.fromisoformat(row["checked_on"])
            if not date(2026, 11, 21) <= checked <= date(2026, 11, 24):
                raise ValueError("Fecha fuera de la instantánea")
            gtin = row["barcode"]
            origin = row["barcode_source"]
            if gtin:
                validate_gtin(gtin)
            if (bool(gtin) != bool(origin) or origin not in {"", "chain", "derived"}
                    or (origin == "derived" and chain != "Líder")):
                raise ValueError("Procedencia de código incompatible")
            price = int(row["price_clp"])
            regular = int(row["list_price_clp"]) if row["list_price_clp"] else None
            kilos = Decimal(row["price_covers_kg"]) if row["price_covers_kg"] else None
            pack = int(row["pack_units"]) if row["pack_units"] else None
            if price <= 0 or (regular is not None and regular <= price) or (kilos is not None and kilos <= 0):
                raise ValueError("Montos o unidades inválidos")
            if pack is not None and pack < 2:
                raise ValueError("Pack inválido")
            if row["on_sale"] != ("true" if regular is not None else "false"):
                raise ValueError("Indicador de rebaja inconsistente")
            availability = {"": None, "true": True, "false": False}[row["in_stock"]]
            if row["page_check"] not in {"", "ok", "404"}:
                raise ValueError("Estado de enlace desconocido")
        except (KeyError, ValueError, ArithmeticError) as error:
            raise ValueError(f"Fila {rows.line_num} incompatible: {error}.") from error

        key = chain, sku, checked
        if key in parsed:
            if parsed[key][0] != row:
                raise ValueError(f"Dos observaciones en conflicto en la fila {rows.line_num}.")
            duplicates += 1
            continue
        parsed[key] = (row, HistoricalRetailPrice(
            chain=chain, sku=sku, name=name, brand=row["brand"], category=row["category"],
            gtin=normalize_gtin(gtin), barcode_origin=origin, price_clp=price, regular_clp=regular,
            kilograms=kilos, pack_units=pack, available=availability, broken_link=row["page_check"] == "404",
            wholesale=chain in WHOLESALE, checked_on=checked, original_url=row["url"],
        ))
    return [item[1] for item in parsed.values()], duplicates


def import_snapshot(raw, dry_run=False):
    if len(raw) > LIMIT or hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("El archivo no coincide con la revisión oficial verificada de Bacán v1.0.0.")
    prices, duplicates = parse_snapshot(raw)
    if dry_run:
        return {"read": len(prices), "added": 0, "duplicates": duplicates}
    with transaction.atomic():
        source, _ = CommercialSource.objects.get_or_create(integration_key="bacan", defaults={
            "name": "Bacán · precios en línea, noviembre de 2026",
            "terms_url": DOI, "license_url": LICENSE,
            "attribution": "Benjamin SV (Bacán), 2026, Zenodo 10.5281/zenodo.24536923, v1.0.0",
            "rights_evidence": "CC BY 4.0 sobre la compilación publicada. Solo datos factuales y enlaces; sin extracción de las tiendas, imágenes o descripciones.",
            "authorized": True, "reviewed_on": timezone.localdate(),
        })
        if not source.usable:
            raise ValueError("La autorización de la fuente de Bacán está desactivada o vencida.")
        total = HistoricalRetailPrice.objects.filter(source=source)
        before = total.count()
        for price in prices:
            price.source = source
        HistoricalRetailPrice.objects.bulk_create(prices, ignore_conflicts=True, batch_size=500)
        after = total.count()
        if after != len(prices):
            raise ValueError("El total guardado no coincide con la instantánea verificada.")
        return {"read": len(prices), "added": after - before, "duplicates": duplicates + before}

