from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .active_procurement import active_notices, refresh_agile, refresh_tenders
from .models import ActivePublicNotice, RssTrend, SourceRun
from .provider_http import ProviderError, ProviderRateLimited


class ActiveProcurementTests(TestCase):
    def setUp(self):
        self.future = (timezone.now() + timedelta(days=1)).isoformat()

    @patch.dict("os.environ", {"VIRALSTOCK_CHILECOMPRA_TICKET": "00000000-0000-4000-8000-000000000001"})
    @patch("commerce.management.commands.refresh_active_chilecompra.refresh_agile")
    @patch("commerce.management.commands.refresh_active_chilecompra.refresh_tenders")
    def test_429_defers_one_source_and_keeps_the_other_operational(self, tender, agile):
        now = timezone.now()
        with patch("commerce.provider_http.timezone.now", return_value=now):
            tender.side_effect = ProviderRateLimited("7200")
        agile.return_value = {"added": 1, "detail": "Compra Ágil OK"}
        with self.assertRaises(CommandError):
            call_command("refresh_active_chilecompra", stdout=StringIO(), stderr=StringIO())
        with patch("commerce.management.commands.refresh_active_chilecompra.timezone.now",
                   return_value=now + timedelta(hours=1)):
            call_command("refresh_active_chilecompra", stdout=StringIO())
        self.assertEqual(tender.call_count, 1)
        self.assertEqual(agile.call_count, 2)
        tender.side_effect = None
        tender.return_value = {"added": 1, "detail": "Licitaciones OK"}
        with patch("commerce.management.commands.refresh_active_chilecompra.timezone.now",
                   return_value=now + timedelta(hours=2, minutes=1)):
            call_command("refresh_active_chilecompra", stdout=StringIO())
        self.assertEqual(tender.call_count, 2)
        self.assertEqual(SourceRun.objects.filter(provider="chilecompra-tender", status="ok").count(), 1)

    @patch("commerce.active_procurement.get_json")
    def test_tender_detail_is_required_and_removed_when_no_longer_active(self, request):
        code = "123-4-LE26"
        row = {"CodigoExterno": code, "CodigoEstado": 5, "FechaCierre": self.future}
        detail = row | {
            "Nombre": "<b>Materiales</b>",
            "Comprador": {"ComunaUnidad": "Rancagua", "RegionUnidad": "Región de O’Higgins"},
            "MontoEstimado": 120000, "Moneda": "CLP",
        }
        request.side_effect = [
            {"Cantidad": 1, "Listado": [row]}, {"Cantidad": 1, "Listado": [detail]},
            {"Cantidad": 0, "Listado": []},
        ]
        self.assertEqual(refresh_tenders("dummy")["added"], 1)
        self.assertIn("estado=activas", request.call_args_list[0].args[0])
        self.assertEqual(active_notices(6, "06101")[0].code, code)
        self.assertFalse(active_notices(6, "06102").exists())
        response = self.client.get(reverse("market-decisions"), {"region": 6, "commune": "06101"})
        self.assertContains(response, "&lt;b&gt;Materiales&lt;/b&gt;")
        self.assertContains(response, "DetailsAcquisition.aspx?idlicitacion=123-4-LE26")
        refresh_tenders("dummy")
        self.assertFalse(active_notices(6).exists())
        self.assertTrue(ActivePublicNotice.objects.filter(pk=code).exists())

    @patch("commerce.active_procurement.get_json")
    def test_agile_uses_header_deduplicates_and_keeps_region_only(self, request):
        item = {
            "codigo": "123-7-COT26", "nombre": "Teclados mecánicos",
            "estado": {"codigo": "publicada"},
            "fechas": {"fecha_cierre": (timezone.localtime() + timedelta(days=1)).strftime("%Y-%m-%d %H:%M")},
            "institucion": {"region": "6", "rut": "dato no almacenado"},
            "convocatoria": {"estado_convocatoria": 1},
            "montos": {"monto_disponible": 100000, "moneda": "CLP"},
        }
        request.return_value = {"success": "OK", "payload": {
            "items": [item, item | {"codigo": "123-8-COT26", "estado": {"codigo": "cancelada"}}],
            "paginacion": {"numero_pagina": 1, "total_paginas": 1},
        }}
        refresh_agile("dummy")
        self.assertEqual(request.call_args.kwargs["headers"], {"ticket": "dummy"})
        self.assertNotIn("dummy", request.call_args.args[0])
        self.assertEqual(ActivePublicNotice.objects.count(), 1)
        self.assertFalse(active_notices(6, "06101", agile=True).exists())
        response = self.client.get(reverse("market-decisions"), {"region": 6, "commune": "06101"})
        self.assertContains(response, "Compra Ágil · Región compradora")
        self.assertContains(response, "ficha?code=123-7-COT26")
        self.assertNotContains(response, "dato no almacenado")
        self.assertTrue(active_notices(6, query="teclados", agile=True).exists())
        self.assertFalse(active_notices(6, query="impresoras", agile=True).exists())
        ActivePublicNotice.objects.update(closing_at=timezone.now() - timedelta(minutes=1))
        response = self.client.get(reverse("market-decisions"), {"region": 6, "commune": "06101"})
        self.assertNotContains(response, "ficha?code=123-7-COT26")
        ActivePublicNotice.objects.update(closing_at=self.future)
        ActivePublicNotice.objects.update(checked_at=timezone.now() - timedelta(hours=7))
        self.assertFalse(active_notices(6, agile=True).exists())

    @patch("commerce.active_procurement.get_json", return_value={"Codigo": 10500, "Mensaje": "Error"})
    def test_invalid_list_never_becomes_empty_snapshot(self, request):
        with self.assertRaises(ProviderError):
            refresh_tenders("dummy")

    @patch("commerce.active_procurement.tender_rows")
    def test_tender_detail_quota_prioritizes_known_rancagua_buyers(self, rows):
        now = timezone.now()
        ActivePublicNotice.objects.create(
            code="10-1-LE26", title="Rancagua", region=6, commune="06101",
            closing_at=now + timedelta(days=1), checked_at=now,
        )
        candidates = {
            code: {"CodigoExterno": code, "CodigoEstado": 5, "FechaCierre": self.future, "Nombre": code}
            for code in ("10-1-LE26", "20-1-LE26", "30-1-LE26", "40-1-LE26")
        }
        rows.side_effect = lambda ticket, **query: (
            [candidates[query["codigo"]]] if "codigo" in query else list(candidates.values())
        )
        refresh_tenders("dummy", limit=3)
        self.assertEqual([call.kwargs["codigo"] for call in rows.call_args_list[1:]],
                         ["10-1-LE26", "20-1-LE26", "30-1-LE26"])

    def test_relevant_rss_signal_is_shown_separately(self):
        now = timezone.now()
        RssTrend.objects.create(term="Impresoras 3D", normalized="impresoras 3d",
                                category="tech", published_at=now, checked_at=now)
        response = self.client.post(reverse("market-decisions"), {
            "region": 6, "commune": "06101", "budget": 100000, "q": "impresoras",
            "lots": 1, "transport": 0, "extra": 0, "commission": 0, "loss": 0,
        })
        self.assertContains(response, "Búsquedas emergentes relacionadas en Chile")
        self.assertContains(response, "Impresoras 3D")
        self.assertContains(response, "0 escenarios con excedente estimado")
