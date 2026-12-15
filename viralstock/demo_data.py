"""Copy approved public records into a freshly migrated demonstration database."""
import sqlite3
from contextlib import closing
from datetime import timedelta
from secrets import token_urlsafe

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from commerce import models as commercial
from commerce.active_procurement import FRESHNESS
from marketdata.models import DataSource, WeeklyReferencePrice


SOURCE_FILTER = (
    "integration_key IN ('bacan', 'google-trends') AND authorized = 1 "
    "AND reviewed_on <= ? AND (valid_until IS NULL OR valid_until >= ?) "
    "AND trim(rights_evidence) <> ''"
)


def copy_rows(db, model, where="1 = 1", params=(), replacements=None):
    columns = [field.column for field in model._meta.local_concrete_fields]
    names = ", ".join(f'"{column}"' for column in columns)
    replacements = replacements or {}
    values = ", ".join(replacements.get(column, f'"{column}"') for column in columns)
    table = model._meta.db_table
    db.execute(f'INSERT INTO main."{table}" ({names}) SELECT {values} FROM origin."{table}" WHERE {where}', params)


def copy_public_data(stop):
    original = (settings.BASE_DIR / "db.sqlite3").resolve(strict=True)
    target = settings.DATABASES["default"]["NAME"].resolve(strict=True)
    if target.samefile(original):
        raise RuntimeError("La base original no puede ser el destino.")
    today = timezone.localdate().isoformat()
    with closing(sqlite3.connect(target.as_uri() + "?mode=rw", uri=True)) as db:
        db.set_progress_handler(lambda: int(stop.exists()), 50_000)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("ATTACH DATABASE ? AS origin", (original.as_uri() + "?mode=ro",))
        with db:
            copy_rows(db, DataSource, "slug LIKE 'odepa-precios-consumidor-%'")
            copy_rows(db, WeeklyReferencePrice, "source_id IN (SELECT id FROM main.marketdata_datasource)")
            copy_rows(
                db, commercial.CommercialSource, SOURCE_FILTER, (today, today),
                {"rights_evidence": "'Fuente pública autorizada y revisada para esta demostración.'", "cache_minutes": "0"},
            )
            approved = "source_id IN (SELECT id FROM main.commerce_commercialsource WHERE integration_key = ?)"
            copy_rows(
                db, commercial.HistoricalRetailPrice, approved, ("bacan",),
                {"original_url": "substr(original_url, 1, instr(original_url || '?', '?') - 1)"},
            )
            copy_rows(
                db, commercial.TrendSeries, approved + " AND metric = 'search'", ("google-trends",),
                {"product_id": "NULL", "original_url": "'https://trends.google.com/trends/explore?geo=CL'"},
            )
            copy_rows(db, commercial.TrendObservation, "series_id IN (SELECT id FROM main.commerce_trendseries)")
            for model in (
                commercial.WholesaleReference, commercial.PublicAward, commercial.ProcurementArchive,
                commercial.ProcurementMetric, commercial.PublicTender,
            ):
                copy_rows(db, model)
            if db.execute("SELECT 1 FROM origin.sqlite_master WHERE type='table' AND name=?",
                          (commercial.ActivePublicNotice._meta.db_table,)).fetchone():
                now = timezone.now().replace(tzinfo=None)
                copy_rows(db, commercial.ActivePublicNotice, "closing_at > ? AND checked_at >= ?",
                          (now, now - FRESHNESS))
            copy_rows(db, commercial.SourceRun, """
                id = (SELECT id FROM origin.commerce_sourcerun
                      WHERE provider = 'google-rss' AND mode = 'live' AND status = 'ok'
                            AND finished_at IS NOT NULL ORDER BY started_at DESC LIMIT 1)
            """, replacements={"reference": "''", "detail": "''", "credits_reserved": "0",
                               "credits_used": "NULL", "remaining": "NULL"})
            copy_rows(db, commercial.RssTrend, """
                EXISTS (SELECT 1 FROM main.commerce_sourcerun WHERE checked_at BETWEEN started_at AND finished_at)
            """)
            if db.execute("PRAGMA main.foreign_key_check").fetchone():
                raise RuntimeError("La copia pública contiene referencias incompatibles.")
        if db.execute("PRAGMA main.quick_check").fetchone() != ("ok",):
            raise RuntimeError("La copia pública no pasó la comprobación SQLite.")


def prepare_demo(stop, *, anonymous=False):
    target = settings.DATABASES["default"]["NAME"]
    if target.exists():
        raise RuntimeError("La demostración exige una base nueva.")
    call_command("migrate", interactive=False, verbosity=0)
    if stop.exists():
        return None
    try:
        copy_public_data(stop)
    except sqlite3.OperationalError:
        if stop.exists():
            return None
        raise
    credentials = {}
    users = get_user_model()
    if users.objects.exists() or any(model.objects.exists() for model in (
        commercial.PrivateQuote, commercial.Alert, commercial.WatchSettings, commercial.RssFavorite, commercial.TrialPlan,
    )):
        raise RuntimeError("Se encontraron datos privados antes de preparar las cuentas ficticias.")
    for username in (() if anonymous else ("demo-gratuito", "demo-negocios")):
        password = token_urlsafe(18)
        user = users.objects.create_user(username=username, password=password)
        credentials[username] = password
        if username == "demo-negocios":
            commercial.TrialPlan.objects.create(
                user=user, plan=commercial.TrialPlan.Plan.BUSINESS, expires=timezone.now() + timedelta(hours=2),
            )
    print(
        f"Copia pública: {WeeklyReferencePrice.objects.count():,} precios ODEPA minoristas, "
        f"{commercial.WholesaleReference.objects.count():,} referencias mayoristas, "
        f"{commercial.HistoricalRetailPrice.objects.count():,} precios Bacán, "
        f"{commercial.TrendObservation.objects.count():,} observaciones Trends y "
        f"{commercial.ProcurementMetric.objects.count():,} agregados ChileCompra, "
        f"{commercial.ActivePublicNotice.objects.filter(agile=True).count():,} avisos vigentes de Compra Ágil y "
        f"{commercial.ActivePublicNotice.objects.filter(agile=False).count():,} licitaciones verificadas vigentes. "
        + ("Demostración anónima sin cuentas." if anonymous else "Dos cuentas ficticias sin permisos administrativos."),
        flush=True,
    )
    return credentials
