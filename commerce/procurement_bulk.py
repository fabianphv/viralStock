import csv
import hashlib
import io
import re
import sqlite3
import tempfile
import zipfile
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from urllib.request import Request, urlopen

from django.db import transaction
from django.utils import timezone

from experience.geography import commune_code, region_code

from .models import ProcurementArchive, ProcurementMetric, PublicTender
from .procurement import CODE

BASE = "https://transparenciachc.blob.core.windows.net"
PROVIDER = "chilecompra-masivo"
MAX_ZIP = 250 * 1024 * 1024
MAX_CSV = 1_500 * 1024 * 1024
OC = (
    "IDItem", "codigoEstado", "Estado", "FechaEnvio", "fechaUltimaModificacion", "RegionUnidadCompra",
    "codigoProductoONU", "NombreroductoGenerico", "RubroN1", "UnidadMedida", "cantidad",
    "monedaItem", "totalLineaNeto",
)
LIC = (
    "CodigoExterno", "Codigoitem", "CodigoProveedor", "CodigoSucursalProveedor", "Estado",
    "FechaPublicacion", "FechaCierre", "FechaAdjudicacion", "Oferta seleccionada",
    "RegionUnidad", "CodigoProductoONU", "Nombre producto genrico", "Rubro1", "UnidadMedida",
    "CantidadAdjudicada", "Moneda de la Oferta", "MontoLineaAdjudica", "Nombre",
)


@lru_cache(maxsize=8192)
def scaled(raw, factor):
    try:
        value = Decimal(raw.replace(",", "."))
        if not value.is_finite() or value < 0 or value > 10**14:
            return None
        return int((value * factor).to_integral_value(rounding=ROUND_HALF_UP))
    except InvalidOperation:
        return None


def day_value(raw):
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def clean(raw, max_length):
    return " ".join(raw.split())[:max_length]


def order_row(values, month):
    (item, status, label, issued, revision, region, code, title, category, unit, qty, currency, amount) = values
    if not item.isascii() or not item.isdigit() or item == "0" or not issued.startswith(month):
        return None
    states = {"4": "ordered", "6": "ordered", "12": "received"}
    stage = states.get(status)
    if status == "12" and label.casefold() != "recepcion conforme":
        stage = None
    return (
        item, revision, stage, region, code, title, category, unit, qty, currency == "CLP", amount,
    )


def award_row(values, observed):
    (ocid, item, seller, branch, state, _, _, awarded, selected, region, code, title,
     category, unit, qty, currency, amount, _) = values
    day = day_value(awarded)
    if (state != "Adjudicada" or selected != "Seleccionada" or not day or day > observed
            or not CODE.fullmatch(ocid) or not item.isdigit() or not seller.isdigit()):
        return None
    key = hashlib.sha256("|".join((ocid, item, seller, branch)).encode()).hexdigest()
    return (key, awarded, "awarded", region, code, title, category, unit, qty, currency == "Peso Chileno", amount)


def metric_row(row, locality=""):
    key, revision, stage, region, code, product, category, unit, qty, clp, amount = row
    code = code if re.fullmatch(r"[1-9][0-9]{7}", code) else ""
    region = clean(region, 100) or "Sin región informada"
    category = clean(category, 160) or "Sin categoría informada"
    unit = clean(unit, 80) or "Sin unidad informada"
    quantity = None if unit.casefold() in {"na", "unidad no definida", "sin unidad informada", "global"} else scaled(qty, 10000)
    region_id = region_code(region)
    commune = commune_code(region_id, locality) if region_id else ""
    return (key, revision, stage, region, commune, category, code, clean(product, 180) if code else "", unit,
            quantity, scaled(amount, 100) if clp else None)


def stage_file(path, db, kind, month, observed_at, allow_open):
    db.execute("""
        CREATE TABLE items (
            key TEXT PRIMARY KEY, revision TEXT, stage TEXT, region TEXT, commune TEXT, category TEXT, code TEXT,
            product TEXT, unit TEXT, qty INTEGER, amount INTEGER
        ) WITHOUT ROWID
    """)
    db.execute("CREATE TABLE tenders (code TEXT PRIMARY KEY, title TEXT, region TEXT, closing TEXT)")
    fields = OC if kind == "oc" else LIC
    batch = []
    insert = """INSERT INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET revision=excluded.revision, stage=excluded.stage,
                region=excluded.region, commune=excluded.commune, category=excluded.category, code=excluded.code,
                product=excluded.product, unit=excluded.unit, qty=excluded.qty, amount=excluded.amount
                WHERE excluded.revision >= items.revision"""
    seen = 0
    with zipfile.ZipFile(path) as archive:
        members = [member for member in archive.infolist() if member.filename.lower().endswith(".csv")]
        if len(members) != 1 or members[0].file_size > MAX_CSV:
            raise ValueError("El ZIP no corresponde al volumen o esquema previsto.")
        with archive.open(members[0]) as raw, io.TextIOWrapper(raw, encoding="latin-1", newline="") as stream:
            reader = csv.reader(stream, delimiter=";", strict=True)
            header = next(reader, [])
            header[0:1] = [header[0].lstrip("ï»¿")] if header else []
            if any(field not in header for field in fields):
                raise ValueError("El CSV abierto presenta columnas distintas a las verificadas.")
            indices = [header.index(field) for field in fields]
            locality_field = "CiudadUnidadCompra" if kind == "oc" else "ComunaUnidad"
            locality_index = header.index(locality_field) if locality_field in header else None
            observed = timezone.localtime(observed_at).date()
            for row in reader:
                if len(row) != len(header):
                    raise ValueError(f"Cantidad de columnas inesperada en la línea {reader.line_num}.")
                values = [row[i].strip() for i in indices]
                seen += 1
                if kind == "oc":
                    selected = order_row(values, month)
                else:
                    selected = award_row(values, observed)
                    if allow_open and values[4] == "Publicada":
                        closing = day_value(values[6])
                        if closing and closing > timezone.localdate() and CODE.fullmatch(values[0]):
                            title = clean(values[-1], 240)
                            if title:
                                db.execute("INSERT OR IGNORE INTO tenders VALUES (?, ?, ?, ?)",
                                           (values[0], title, clean(values[9], 100), closing.isoformat()))
                if selected:
                    locality = row[locality_index].strip() if locality_index is not None else ""
                    batch.append(metric_row(selected, locality))
                if len(batch) >= 5000:
                    db.executemany(insert, batch)
                    batch.clear()
            db.executemany(insert, batch)
    if seen == 0:
        raise ValueError("El archivo masivo no contiene observaciones.")
    return seen


def archive_url(kind, month):
    encoded = f"{month.year}-{month.month}"
    return f"{BASE}/{kind}-da/{encoded}.zip"


def fetch(kind, month, directory, previous):
    url = archive_url(kind, month)
    with urlopen(Request(url, method="HEAD"), timeout=30) as metadata:
        etag = metadata.headers.get("ETag")
        length = int(metadata.headers.get("Content-Length", "0"))
        modified = parsedate_to_datetime(metadata.headers["Last-Modified"])
    if etag and previous and etag == previous.version:
        return None, etag, modified
    if not 0 < length <= MAX_ZIP:
        raise ValueError("El ZIP publicado excede el límite de descarga.")
    target = Path(directory) / "chilecompra.zip"
    size = 0
    request = Request(url, headers={"If-Match": etag} if etag else {})
    with urlopen(request, timeout=60) as resource, target.open("wb") as output:
        while block := resource.read(1024 * 1024):
            size += len(block)
            if size > length:
                raise ValueError("El ZIP cambió de tamaño durante la descarga.")
            output.write(block)
    if size != length:
        raise ValueError("La descarga abierta quedó incompleta.")
    return target, etag or "", modified


def save_snapshot(db, kind, month, version, observed_at, line_count):
    metric_rows = db.execute("""
        SELECT stage, region, '', category, code, max(product), unit, count(*), sum(qty), sum(amount)
        FROM items WHERE stage IS NOT NULL
        GROUP BY stage, region, category, code, unit
        UNION ALL
        SELECT stage, region, commune, category, code, max(product), unit, count(*), sum(qty), sum(amount)
        FROM items WHERE stage IS NOT NULL AND commune <> ''
        GROUP BY stage, region, commune, category, code, unit
    """)
    total = 0
    with transaction.atomic():
        archive, _ = ProcurementArchive.objects.update_or_create(kind=kind, month=month, defaults={
            "version": version, "line_count": line_count, "observed_at": observed_at, "has_local_projection": True,
        })
        ProcurementMetric.objects.filter(archive=archive).delete()
        PublicTender.objects.filter(archive=archive).delete()
        while rows := metric_rows.fetchmany(1000):
            ProcurementMetric.objects.bulk_create([
                ProcurementMetric(
                    archive=archive, stage=stage, region=region, commune=commune, category=category, product_code=code,
                    product=product, unit=unit, lines=lines,
                    quantity=None if qty is None else Decimal(qty) / 10000,
                    amount=None if money is None else Decimal(money) / 100,
                )
                for stage, region, commune, category, code, product, unit, lines, qty, money in rows
            ], batch_size=500)
            total += len(rows)
        entries = []
        for code, title, region, closing in db.execute("SELECT * FROM tenders"):
            entries.append(PublicTender(archive=archive, code=code, title=title, region=region, closing_day=closing))
            if len(entries) >= 500:
                save_tenders(entries)
                entries.clear()
        save_tenders(entries)
    return total


def save_tenders(entries):
    PublicTender.objects.bulk_create(
        entries, batch_size=500, update_conflicts=True, unique_fields=["code"],
        update_fields=["archive", "title", "region", "closing_day"],
    )


def refresh(kind, month, *, local=None, force=False):
    current = timezone.localdate().replace(day=1)
    previous = ProcurementArchive.objects.filter(kind=kind, month=month).first()
    interval = timedelta(hours=20) if month == current else timedelta(days=7)
    if not force and not local and previous and previous.has_local_projection and timezone.now() - previous.checked_at < interval:
        return {"added": 0, "detail": f"{kind} {month:%Y-%m}: recurso verificado recientemente."}
    with tempfile.TemporaryDirectory(prefix="viralstock-procurement-") as directory:
        if local:
            path = Path(local)
            if path.stat().st_size > MAX_ZIP:
                raise ValueError("ZIP local demasiado grande.")
            with path.open("rb") as stream:
                version = hashlib.file_digest(stream, "sha256").hexdigest()
            observed_at = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
        else:
            path, version, observed_at = fetch(kind, month, directory, previous if previous and previous.has_local_projection else None)
        if path is None or previous and previous.has_local_projection and previous.version == version:
            ProcurementArchive.objects.filter(pk=previous.pk).update(checked_at=timezone.now())
            return {"added": 0, "detail": f"{kind} {month:%Y-%m}: archivo sin cambios."}
        db = sqlite3.connect(Path(directory) / "projection.sqlite3")
        try:
            db.execute("PRAGMA temp_store=FILE")
            db.execute("PRAGMA cache_size=-8192")
            seen = stage_file(path, db, kind, month.strftime("%Y-%m"), observed_at,
                              kind == "lic" and month == current and not local)
            total = save_snapshot(db, kind, month, version, observed_at, seen)
        finally:
            db.close()
    return {"added": total, "detail": f"{kind} {month:%Y-%m}: {seen:,} líneas leídas; {total:,} grupos agregados."}

