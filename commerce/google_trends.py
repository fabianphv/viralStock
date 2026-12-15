import csv
import hashlib
from datetime import date, timedelta
from io import StringIO
from urllib.parse import parse_qs, urlsplit

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import CommercialSource, TrendObservation, TrendSeries

TERMS = "https://policies.google.com/terms?hl=es"
CITATION = "https://support.google.com/trends/answer/4365538"
LIMIT = 1024 * 1024


def parse_export(raw, today):
    if len(raw) > LIMIT:
        raise ValueError("El CSV supera 1 MiB.")
    try:
        rows = [row for row in csv.reader(StringIO(raw.decode("utf-8-sig")), strict=True) if any(row)]
    except csv.Error as error:
        raise ValueError("El archivo CSV oficial tiene una estructura inválida.") from error
    if rows and len(rows[0]) == 1 and rows[0][0].partition(":")[0].casefold() in {"category", "categoría"}:
        rows.pop(0)
    if not rows or rows[0][0].casefold() not in {"week", "semana"}:
        raise ValueError("Exporta el gráfico de interés a lo largo del tiempo con frecuencia semanal.")
    header = rows.pop(0)
    partial_column = header[-1].casefold() in {"ispartial", "partial", "parcial"}
    terms = header[1:-1] if partial_column else header[1:]
    normalized = [term.removesuffix(": (Chile)").strip() for term in terms]
    if (not 1 <= len(terms) <= 5 or any(not term.endswith(": (Chile)") for term in terms)
            or any(not term or len(term) > 140 for term in normalized)
            or len(set(normalized)) != len(normalized)):
        raise ValueError("Selecciona Chile en Google Trends y exporta de uno a cinco términos únicos.")
    records = {term: {} for term in normalized}
    seen = set()
    omitted = 0
    for row in rows:
        if len(row) != len(header):
            raise ValueError("El CSV contiene una cantidad de columnas irregular.")
        week = date.fromisoformat(row[0])
        if week in seen or week > today or (seen and (week - min(seen)).days % 7):
            raise ValueError("Las fechas deben ser semanas no duplicadas de una misma serie.")
        seen.add(week)
        end = week + timedelta(days=6)
        if partial_column and row[-1].lower() not in {"true", "false"}:
            raise ValueError("Indicador de semana parcial desconocido.")
        values = row[1:-1] if partial_column else row[1:]
        incomplete = end >= today or (partial_column and row[-1].lower() == "true")
        for term, raw_value in zip(normalized, values):
            value = raw_value.strip()
            if incomplete or value in {"<1", "< 1", ""}:
                omitted += 1
                continue
            if not value.isascii() or not value.isdigit() or not 0 <= int(value) <= 100:
                raise ValueError("El índice oficial debe ser entero entre 0 y 100 o estar marcado como menor a uno.")
            records[term][end] = int(value)
    if not all(records.values()):
        raise ValueError("Cada término necesita al menos una semana completa con un índice exacto.")
    return records, omitted


@transaction.atomic
def import_export(raw, category, original_url):
    url = urlsplit(original_url)
    if (
        url.scheme != "https" or url.netloc != "trends.google.com"
        or not url.path.endswith("/trends/explore") or parse_qs(url.query).get("geo") != ["CL"]
    ):
        raise ValueError("Usa el enlace de Google Trends Explorar para Chile que corresponde al CSV.")
    records, omitted = parse_export(raw, timezone.localdate())
    batch = hashlib.sha256(raw).hexdigest()
    source, _ = CommercialSource.objects.get_or_create(integration_key="google-trends", defaults={
        "name": "Google Trends · exportaciones oficiales", "terms_url": TERMS,
        "rights_evidence": f"Exportación manual y reutilización con cita, sujeta a los términos de Google. {CITATION}",
        "attribution": "Fuente de datos: Google Trends (trends.google.com)",
        "reviewed_on": timezone.localdate(), "authorized": True,
    })
    # El bloqueo de escritura también serializa las importaciones en SQLite.
    CommercialSource.objects.filter(pk=source.pk).update(authorized=F("authorized"))
    source.refresh_from_db()
    if not source.usable:
        raise ValueError("La fuente de Google Trends está desautorizada o vencida.")
    if TrendSeries.objects.filter(source=source, comparison_key=batch).exists():
        return {"added": 0, "detail": "Esta exportación ya está incorporada."}
    for term, weeks in records.items():
        series = TrendSeries.objects.create(
            source=source, name=term, category=category, metric=TrendSeries.Metric.SEARCH,
            methodology="Índice semanal normalizado de 0 a 100 en Chile. Términos de la misma exportación compartieron escala. Se omitieron semanas parciales y valores sin cifra exacta.",
            original_url=original_url, comparison_key=batch,
        )
        TrendObservation.objects.bulk_create([
            TrendObservation(series=series, week_end=end, value=value) for end, value in weeks.items()
        ])
    return {"added": sum(map(len, records.values())), "detail": f"{len(records)} términos; {omitted} puntos omitidos."}

