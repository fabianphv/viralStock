import csv
import io
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from marketdata.models import DataSource, WeeklyReferencePrice
from experience.geography import COMMUNES, region_code
from experience.forms import ProfileForm, SearchForm

from .models import Alert, ProcurementMetric, TrialPlan, WholesaleReference
from .opportunity_engine import build_pairs, estimate_pairs
from .plans import limits_for
from .procurement_bulk import OC, refresh
from .public_market_views import seasonal_shares


class ProductStageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_compatible_scenario_and_costs(self):
        today = timezone.localdate()
        source = DataSource.objects.create(slug="odepa-precios-consumidor-test")
        WeeklyReferencePrice.objects.create(
            source=source, region_code=5, sector="Calera", outlet_type="Feria libre", unit="$/kilo",
            product_group="Hortalizas", product="Tomate|Primera|Extra", week_start=today - timedelta(days=4),
            week_end=today, minimum_clp=1000, maximum_clp=1000, average_clp=1000,
        )
        for index, override in enumerate([{}, {"region": 7}, {"quality": "Otra"}, {"unit": "$/caja"},
                                          {"day": today - timedelta(days=6)}]):
            fields = dict(day=today, region=5, market="Femacal de La Calera", product="Tomate",
                          variety="Primera", quality="Extra", unit="$/caja 10 kilos", volume=2,
                          average=3000, minimum=3000, maximum=3000)
            WholesaleReference.objects.create(identity=str(index), resource="11111111-1111-1111-1111-111111111111",
                                              **(fields | override))
        self.assertEqual(len(build_pairs()), 1)
        values = dict(region=5, q="Tomate", category="hort", lots=1, budget=5000,
                      transport=500, extra=500, commission=10, loss=20)
        results, total = estimate_pairs(values, 5)
        self.assertEqual(total, 1)
        self.assertEqual(results[0]["profit"], 3200)
        self.assertEqual(results[0]["downside"], 3200)
        self.assertEqual(estimate_pairs(values | {"budget": 3999}, 5), ([], 0))
        self.assertEqual(estimate_pairs(values | {"loss": 100}, 5), ([], 0))
        url = reverse("market-decisions")
        self.assertEqual(Client(enforce_csrf_checks=True).post(url, values).status_code, 403)
        response = self.client.post(url, values)
        self.assertContains(response, "3.200")
        self.assertIn("private", response["Cache-Control"])

    def test_archive_keeps_latest_revision_and_separates_stages(self):
        month = date(2026, 10, 1)
        records = [
            ("1", "4", "Enviada", "2026-10-02", "2026-10-03"),
            ("1", "12", "Recepcion Conforme", "2026-10-02", "2026-10-04"),
            ("2", "6", "Aceptada", "2026-10-02", "2026-10-04"),
            ("3", "5", "En proceso", "2026-10-02", "2026-10-04"),
        ]
        body = io.StringIO(newline="")
        writer = csv.writer(body, delimiter=";")
        writer.writerow(OC)
        for row in records:
            writer.writerow((*row, "Maule", "12345678", "Arroz", "Alimentos", "Kilo", "2", "CLP", "2000"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("orders.csv", body.getvalue().encode("latin-1"))
            self.assertEqual(refresh("oc", month, local=path)["added"], 2)
            self.assertEqual(refresh("oc", month, local=path)["added"], 0)
        self.assertEqual(
            list(ProcurementMetric.objects.order_by("stage").values_list("stage", "lines", "quantity", "amount")),
            [("ordered", 1, 2, 2000), ("received", 1, 2, 2000)],
        )
        self.assertContains(self.client.get(reverse("public-demand")), "Arroz")

    def test_commune_filter_does_not_mix_buyer_locations_or_double_count(self):
        month = date(2026, 10, 1)
        region = "Región del Libertador General Bernardo O’Higgins"
        rows = io.StringIO(newline="")
        writer = csv.writer(rows, delimiter=";")
        writer.writerow((*OC, "CiudadUnidadCompra"))
        for index, locality in enumerate(("Rancagua", "Machalí", "Ciudad desconocida"), 1):
            writer.writerow((str(index), "12", "Recepcion Conforme", "2026-10-02", "2026-10-03",
                             region.replace("’", "'"), "12345678", "Arroz", "Alimentos",
                             "Kilo", "2", "CLP", "2000", locality))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "territorio.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr("orders.csv", rows.getvalue().encode("latin-1"))
            self.assertEqual(refresh("oc", month, local=path)["added"], 3)
        url = reverse("public-demand")
        self.assertEqual(self.client.get(url, {"region": 6}).context["by_month"][0]["lines_total"], 3)
        self.assertEqual(self.client.get(url, {"region": 6, "commune": "06101"}).context["by_month"][0]["lines_total"], 1)
        self.assertEqual(self.client.get(url, {"region": 13, "commune": "06101"}).context["by_month"], [])

    def test_official_catalog_and_uncovered_region_selectable(self):
        self.assertEqual(len(COMMUNES), 346)
        self.assertEqual(len({code[:2] for code in COMMUNES}), 16)
        self.assertEqual(COMMUNES["06101"], "Rancagua")
        self.assertEqual(region_code("Región del Libertador General Bernardo O´Higgins"), 6)
        self.assertTrue(ProfileForm({"region_code": 6, "commune": "06101", "theme": "system"}).is_valid())
        self.assertFalse(ProfileForm({"region_code": 13, "commune": "06101", "theme": "system"}).is_valid())
        self.assertTrue(SearchForm({"region": 6}).is_valid())
        self.assertContains(self.client.get(reverse("ahorro"), {"region": 6}), "Consultar demanda pública")

    def test_seasonality_needs_complete_closed_years(self):
        observations = [{"archive__month": date(year, month, 1), "lines_total": year}
                        for year in (2024, 2025) for month in range(1, 13)]
        self.assertEqual(seasonal_shares(observations[:-1], date(2026, 1, 1)), [])
        self.assertAlmostEqual(sum(value for _, value in seasonal_shares(observations, date(2026, 1, 1))), 100)

    def test_trial_expiration_admin_scope_and_public_pwa(self):
        user = get_user_model().objects.create_user("staff", is_staff=True)
        trial = TrialPlan.objects.create(user=user, plan="full", expires=timezone.now() + timedelta(days=1))
        self.assertEqual(limits_for(user).opportunities, 24)
        trial.expires = timezone.now() - timedelta(seconds=1)
        trial.save()
        self.assertEqual(limits_for(user).opportunities, 5)
        public_url = "/pwa/datos-publicos.json"
        anonymous = self.client.get(public_url)
        self.client.force_login(user)
        Alert.objects.create(user=user, kind="price", event_key="private", title="private title", target_id=1)
        self.assertContains(self.client.get(reverse("home")), "private title")
        public = self.client.get(public_url)
        self.assertEqual(public["X-ViralStock-Public"], "1")
        self.assertEqual(set(public.json()), set(anonymous.json()))
        self.assertNotContains(public, "private title")
        self.assertEqual(self.client.get(reverse("admin:commerce_trialplan_changelist")).status_code, 403)
        manifest = self.client.get("/manifest.webmanifest")
        self.assertEqual(manifest["Content-Type"], "application/manifest+json")
        self.assertEqual([icon["sizes"] for icon in manifest.json()["icons"]], ["192x192", "512x512"])
        worker = self.client.get("/service-worker.js")
        self.assertIn("no-cache", worker["Cache-Control"])
        self.assertNotContains(worker, "/cuenta/")
        self.assertNotContains(worker, "/admin/")
