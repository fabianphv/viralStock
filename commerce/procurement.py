import base64
import json
import os
import re
import subprocess
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import ProcurementCursor, PublicAward
from .provider_http import ProviderError, get_json

BASE = "https://api.mercadopublico.cl/APISOCDS/OCDS/"
PROVIDER = "chilecompra-ocds"
LICENSE = "https://creativecommons.org/publicdomain/zero/1.0/"
PREFIX = "ocds-70d2nz-"
CODE = re.compile(r"[0-9]+-[0-9]+-[A-Z0-9]+")
PS_DOWNLOAD = """
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try {
    $response = Invoke-WebRequest -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 12 -Uri $env:VIRALSTOCK_OCDS_URL
    $bytes = $response.RawContentStream.ToArray()
    if ($bytes.Length -gt 2097152) { exit 1 }
    [Console]::OpenStandardOutput().Write($bytes, 0, $bytes.Length)
} catch {
    if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 404) { exit 44 }
    exit 1
}
"""


def read(route):
    url = BASE + route
    if os.name != "nt":
        return get_json(url)
    command = base64.b64encode(PS_DOWNLOAD.encode("utf-16-le")).decode()
    response = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
        env={**os.environ, "VIRALSTOCK_OCDS_URL": url}, capture_output=True, timeout=20,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if response.returncode == 44:
        raise ProviderError("El proveedor devolvió HTTP 404.")
    if response.returncode != 0:
        raise ProviderError("La consulta HTTPS a ChileCompra falló.")
    return json.loads(response.stdout, parse_float=Decimal)


def awards_from(package, ocid):
    if package.get("license") != LICENSE:
        raise ValueError("El paquete OCDS no declara la licencia CC0 esperada.")
    findings = {}
    for release in package["releases"]:
        if release["ocid"] != ocid:
            raise ValueError("ChileCompra devolvió un OCID distinto del solicitado.")
        for award in release.get("awards", []):
            award_id = str(award["id"])
            if not award_id or len(award_id) > 90:
                raise ValueError("Identificador de adjudicación inválido.")
            if award.get("status") != "active":
                findings[award_id] = None
                continue
            raw_date = award.get("date")
            published = parse_datetime(raw_date) if raw_date else None
            title = " ".join((award.get("title") or "").split())[:240]
            if not published or not title:
                continue
            day = timezone.localtime(published).date() if timezone.is_aware(published) else published.date()
            if day > timezone.localdate():
                continue
            value = award.get("value") or {}
            amount = None
            if value.get("currency") == "CLP" and value.get("amount") is not None:
                declared = Decimal(str(value["amount"]))
                if declared.is_finite() and 0 <= declared < 2**63 and declared == declared.to_integral_value():
                    amount = int(declared)
            findings[award_id] = {"title": title, "day": day, "amount_clp": amount, "active": True}
    return findings


def refresh(month=None, batch=18):
    month = month or (timezone.localdate().replace(day=1) - timedelta(days=1)).replace(day=1)
    cursor, _ = ProcurementCursor.objects.get_or_create(month=month)
    if cursor.total and cursor.next_offset > cursor.total:
        first = read(f"listaOCDSAgnoMes/{month.year}/{month.month}/1/1")
        total = first["pagination"]["total"]
        if type(total) is not int or total < 0:
            raise ValueError("Paginación OCDS inválida.")
        if cursor.next_offset > total:
            return {"added": 0, "detail": f"{month:%Y-%m}: índice sin nuevas posiciones ({total})."}
    page = read(f"listaOCDSAgnoMes/{month.year}/{month.month}/{cursor.next_offset}/{batch}")
    total = page["pagination"]["total"]
    entries = page["data"]
    if type(total) is not int or total < 0 or len(entries) > batch:
        raise ValueError("Paginación OCDS inválida.")
    if not entries and cursor.next_offset <= total:
        raise ValueError("ChileCompra devolvió una página vacía antes del final.")
    added = checked = 0
    for item in entries:
        ocid = item["ocid"]
        code = ocid.removeprefix(PREFIX)
        if not ocid.startswith(PREFIX) or len(ocid) > 90 or not CODE.fullmatch(code):
            raise ValueError("El índice OCDS contiene un identificador inválido.")
        try:
            package = read(f"award/{code}")
        except ProviderError as error:
            if "HTTP 404" not in str(error):
                raise
            findings = {}
        else:
            findings = (
                {} if package.get("status") == 404 and not package.get("releases")
                else awards_from(package, ocid)
            )
        with transaction.atomic():
            for award_id, values in findings.items():
                if values is None:
                    PublicAward.objects.filter(ocid=ocid, award_id=award_id).update(active=False)
                else:
                    _, created = PublicAward.objects.update_or_create(ocid=ocid, award_id=award_id, defaults=values)
                    added += int(created)
            cursor.next_offset += 1
            cursor.total = total
            cursor.save(update_fields=["next_offset", "total", "updated_at"])
        checked += 1
    if not checked:
        cursor.total = total
        cursor.save(update_fields=["total", "updated_at"])
    return {"added": added, "detail": f"{month:%Y-%m}: {checked} procesos consultados; cursor {cursor.next_offset - 1}/{total}."}

