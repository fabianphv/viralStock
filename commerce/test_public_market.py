from datetime import date
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import procurement, wholesale
from .models import ProcurementCursor, PublicAward, WholesaleReference
from .provider_http import ProviderError


class PublicMarketTests(TestCase):
    resource = "580beca0-e87e-4dd4-9e8a-0bd92773f4a6"
    ocid = "ocds-70d2nz-100-2-LE26"

    def test_wholesale_is_idempotent_and_skips_same_snapshot(self):
        today = timezone.localdate()
        row = {
            "Fecha": today.isoformat(), "ID region": "5", "Mercado": "Mercado de prueba",
            "Subsector": "Hortalizas", "Producto": "Ajo", "Variedad / Tipo": "Chino",
            "Calidad": "Primera", "Unidad de comercializacion": "$/malla de 10 kilos",
            "Origen": "China", "Volumen": "40", "Precio minimo": "10000,0000",
            "Precio promedio": "11000,0000", "Precio maximo": "12000,0000",
        }
        meta = {"license_id": "cc-by", "resources": [
            {"id": self.resource, "datastore_active": True, "format": "CSV",
             "name": f"Mayoristas {today.year}", "hash": "checksum"},
        ]}
        with patch("commerce.wholesale.ckan", side_effect=[meta, {"total": 1, "records": [row]}, meta]) as api:
            self.assertEqual(wholesale.refresh(days=1)["added"], 1)
            self.assertEqual(wholesale.refresh(days=1)["added"], 0)
        self.assertEqual(api.call_count, 3)
        self.assertEqual(WholesaleReference.objects.get().average, Decimal("11000.0000"))
        response = self.client.get(reverse("wholesale"), {"q": "ajo"})
        self.assertContains(response, "Mercado de prueba")
        self.assertContains(response, "$11.000")

    def test_wholesale_rejects_changed_license(self):
        with patch("commerce.wholesale.ckan", return_value={"license_id": "other"}):
            with self.assertRaisesMessage(ValueError, "licencia"):
                wholesale.refresh()
        self.assertFalse(WholesaleReference.objects.exists())

    def package(self, status="active"):
        return {"license": procurement.LICENSE, "releases": [{
            "ocid": self.ocid, "parties": [{"contactPoint": {"name": "Private fixture"}}],
            "awards": [{"id": "42", "title": "Adjudicación de prueba", "status": status,
                        "date": "2026-11-09T14:00:00Z", "value": {"amount": 15000, "currency": "CLP"}}],
        }]}

    def test_procurement_resumes_after_partial_network_error(self):
        month = date(2026, 11, 1)
        page = {"pagination": {"total": 2}, "data": [{"ocid": self.ocid}, {"ocid": "ocds-70d2nz-100-3-LE26"}]}
        with patch("commerce.procurement.read", side_effect=[page, self.package(), ProviderError("temporary")]):
            with self.assertRaises(ProviderError):
                procurement.refresh(month)
        self.assertEqual(ProcurementCursor.objects.get().next_offset, 2)
        self.assertEqual(PublicAward.objects.get().amount_clp, 15000)
        response = self.client.get(reverse("public-demand"))
        self.assertContains(response, "$15.000")
        self.assertNotContains(response, "Private fixture")

    def test_procurement_excludes_unsuccessful_and_unlicensed(self):
        self.assertEqual(procurement.awards_from(self.package("unsuccessful"), self.ocid), {"42": None})
        with self.assertRaises(ValueError):
            procurement.awards_from(self.package() | {"license": None}, self.ocid)

