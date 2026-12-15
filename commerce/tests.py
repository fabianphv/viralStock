from datetime import timedelta
from decimal import Decimal
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from experience.models import Favorite
from marketdata.models import DataSource, WeeklyReferencePrice

from .alerts import refresh_alerts
from .models import (
    Alert, CommercialSource, PrivateQuote, RetailPrice, RetailProduct, TrendObservation,
    TrendSeries, WatchSettings, validate_gtin,
)
from .services import quote_is_current, resale, score, signal


class CommercialTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.now = timezone.now()
        cls.today = timezone.localdate()
        cls.owner = get_user_model().objects.create_user(username="buyer")
        cls.other = get_user_model().objects.create_user(username="other")
        cls.source = CommercialSource.objects.create(
            name="Origen de prueba", terms_url="https://example.test/terms",
            rights_evidence="Permisos sintéticos del caso de prueba", attribution="Fuente de prueba",
            reviewed_on=cls.today, authorized=True,
        )
        cls.product = RetailProduct.objects.create(gtin="4006381333931", name="Producto de prueba",
                                                  brand="Marca de prueba", pack_size=500, unit="g")
        cls.quote_data = dict(
            product_name="Producto de prueba", gtin=cls.product.gtin, category="food",
            region=6, commune="Rancagua", purchase_clp=1000, sale_clp=2300, units=10,
            transport_clp=500, extra_clp=0, tax_clp=200, commission=Decimal(10),
            sell_through=Decimal(70), risk_limit=Decimal(35), valid_until=cls.today.isoformat(),
            acquisition_note="Compra de prueba por envase", sale_note="Venta de prueba por envase",
            same_product="on",
        )
        cls.criteria = dict(budget=12000, category="food", region=6, commune="Rancagua",
                            min_profit=1000, min_margin=10, max_risk=35)

    def quote(self, **kwargs):
        fields = {key: value for key, value in self.quote_data.items() if key != "same_product"}
        return PrivateQuote.objects.create(user=self.owner, **(fields | {"valid_until": self.today} | kwargs))

    def price(self, **kwargs):
        fields = dict(
            product=self.product, source=self.source, store=RetailPrice.Store.JUMBO, region=6,
            commune="Rancagua", branch="Sucursal de prueba", channel="online", normal_clp=1000,
            observed_at=self.now - timedelta(hours=2), valid_until=self.now + timedelta(days=1),
            original_url="https://example.test/price",
        )
        return RetailPrice.objects.create(**(fields | kwargs))

    def trend(self, metric=TrendSeries.Metric.SALES, **kwargs):
        fields = dict(source=self.source, name="Serie de prueba", category="food", region=6,
                      product=self.product, metric=metric, methodology="Metodología de prueba",
                      original_url="https://example.test/trends")
        return TrendSeries.objects.create(**(fields | kwargs))

    def weeks(self, trend, values, listings=None):
        return [
            TrendObservation.objects.create(
                series=trend, value=Decimal(value), active_listings=listings,
                week_end=self.today - timedelta(weeks=index),
            )
            for index, value in enumerate(values)
        ]

    def test_public_pages_without_market_inventories(self):
        self.assertContains(self.client.get(reverse("radar")), "12,8")
        self.assertContains(self.client.get(reverse("radar")), "Sin series de productos")
        data = {"gtin": self.product.gtin, "region": 6, "commune": "Rancagua", "channel": "online"}
        self.assertContains(self.client.get(reverse("supermarkets"), data), "Sin precios verificables")
        self.assertEqual(self.client.get(reverse("opportunities")).status_code, 302)

    def test_retail_compares_only_equivalent_current_prices(self):
        self.price(normal_clp=1100)
        latest = self.price(normal_clp=900, observed_at=self.now - timedelta(hours=1))
        self.price(store=RetailPrice.Store.LIDER, normal_clp=800, channel="store")
        self.price(store=RetailPrice.Store.TOTTUS, normal_clp=750, commune="Machalí")
        self.price(store=RetailPrice.Store.ACUENTA, normal_clp=700, region=13)
        self.price(store=RetailPrice.Store.UNIMARC, normal_clp=650, valid_until=self.now - timedelta(minutes=5))
        expired_source = CommercialSource.objects.create(
            name="Fuente vencida", terms_url="https://example.test/terms", rights_evidence="Prueba",
            attribution="Prueba", reviewed_on=self.today, authorized=False,
        )
        rejected = self.price(store=RetailPrice.Store.ALVI, source=expired_source)
        with self.assertRaises(ValidationError):
            rejected.full_clean()
        args = dict(gtin="4006381333931", region=6, commune="rancagua", channel="online")
        response = self.client.get(reverse("supermarkets"), args)
        self.assertEqual(list(response.context["prices"]), [latest])
        self.assertContains(response, "$900")
        self.assertContains(response, "1,80")
        with self.assertRaises(ValidationError):
            validate_gtin("4006381333930")

    def test_private_quote_from_odepa_keeps_purchase_user_supplied(self):
        source = DataSource.objects.create(
            slug="odepa-precios-consumidor-test", name="ODEPA prueba",
            resource_url="https://example.test/odepa", license_name="Prueba", attribution="Prueba",
        )
        reference = WeeklyReferencePrice.objects.create(
            source=source, region_code=6, sector="Prueba", outlet_type="Prueba",
            product_group="Prueba", product="Prueba", unit="$/kilo",
            week_start=self.today - timedelta(days=5), week_end=self.today,
            minimum_clp=800, maximum_clp=900, average_clp=850,
        )
        self.client.force_login(self.owner)
        response = self.client.post(reverse("quote-reference", args=[reference.pk]), self.quote_data)
        quote = PrivateQuote.objects.get(user=self.owner)
        self.assertRedirects(response, reverse("quote-detail", args=[quote.pk]))
        self.assertEqual(quote.odepa_reference_id, reference.pk)
        self.assertEqual(quote.purchase_clp, 1000)
        self.assertContains(self.client.get(response.url), "$3.790")
        self.assertContains(self.client.get(response.url), "Puntuación no disponible")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(response.url).status_code, 404)
        self.assertNotContains(self.client.get(reverse("opportunities")), quote.product_name)

    def test_retail_price_is_bound_on_server_and_revocation_hides_quote(self):
        observed = self.price(normal_clp=850)
        self.client.force_login(self.owner)
        form_data = self.quote_data | {"purchase_clp": 1, "product_name": "Intento", "region": 10}
        response = self.client.post(reverse("quote-retail", args=[observed.pk]), form_data)
        quote = PrivateQuote.objects.get()
        self.assertRedirects(response, reverse("quote-detail", args=[quote.pk]))
        self.assertEqual((quote.purchase_clp, quote.product_name, quote.region), (850, self.product.name, 6))
        CommercialSource.objects.filter(pk=self.source.pk).update(authorized=False)
        self.assertFalse(quote_is_current(PrivateQuote.objects.get()))
        self.assertContains(self.client.get(response.url), "Cotización restringida", status_code=403)
        self.assertNotContains(self.client.get(reverse("opportunities")), quote.product_name)

    def test_criteria_uses_profit_and_inventory_risk_and_deduplicates_alerts(self):
        quote = self.quote()
        result = resale(quote)
        self.assertEqual(result["profit"], Decimal(3790))
        self.assertEqual(result["inventory"], 3)
        self.assertEqual(result["all_sold_profit"], Decimal(10000))
        self.client.force_login(self.owner)
        response = self.client.post(reverse("opportunities"), self.criteria)
        self.assertContains(response, "Cotizaciones compatibles")
        self.assertEqual([item[0] for item in response.context["matches"]], [quote])
        response = self.client.post(reverse("opportunities"), self.criteria | {"max_risk": 20})
        self.assertEqual(response.context["matches"], [])
        self.client.post(reverse("opportunities"), self.criteria | {"save": 1})
        settings = WatchSettings.objects.get(user=self.owner)
        settings.notify_opportunities = True
        settings.save()
        call_command("refresh_viralstock_alerts", stdout=StringIO())
        refresh_alerts(self.owner, settings)
        self.assertEqual(Alert.objects.filter(kind=Alert.Kind.MATCH).count(), 1)

    def test_score_requires_verified_comparable_sales_and_competition(self):
        quote = self.quote()
        search = self.trend(metric=TrendSeries.Metric.SEARCH)
        self.weeks(search, [60, 50, 45, 40, 35, 30])
        self.assertIsNone(score(quote, 12000, resale(quote))[0])
        sales = self.trend()
        rows = self.weeks(sales, [150, 140, 120, 100, 95, 90], listings=25)
        rating, _ = score(quote, 12000, resale(quote))
        self.assertGreater(rating["value"], 0)
        self.assertLessEqual(rating["value"], 100)
        self.assertNotIn("estacionalidad", rating["factors"])
        self.assertEqual(signal(rows)[1], "Emergente")
        self.assertContains(self.client.get(reverse("trend-detail", args=[search.pk])), "Interés de búsqueda")
        self.assertContains(self.client.get(reverse("trend-detail", args=[sales.pk])), "Unidades vendidas")
        TrendObservation.objects.filter(pk=rows[0].pk).update(active_listings=None)
        self.assertIsNone(score(quote, 12000, resale(quote))[0])
        falling = self.trend(name="Otra serie de prueba")
        self.weeks(falling, [30, 140, 120, 100], listings=300)
        response = self.client.get(reverse("trend-detail", args=[falling.pk]))
        self.assertContains(response, "Posible saturación")
        settings = WatchSettings.objects.create(user=self.owner, notify_trends=True)
        refresh_alerts(self.owner, settings)
        self.assertTrue(Alert.objects.filter(kind=Alert.Kind.TREND, target_id=falling.pk).exists())

    def test_favorite_alert_uses_real_series_identity_across_resource_years(self):
        def reference(year, end, average):
            source = DataSource.objects.create(
                slug=f"odepa-precios-consumidor-{year}", name="Prueba",
                resource_url="https://example.test/odepa", license_name="Prueba", attribution="Prueba",
            )
            return WeeklyReferencePrice.objects.create(
                source=source, region_code=6, sector="Prueba", outlet_type="Prueba",
                product_group="Prueba", product="Producto de prueba", unit="$/kilo",
                week_start=end - timedelta(days=4), week_end=end, minimum_clp=800,
                maximum_clp=1200, average_clp=average,
            )
        first = reference("prev", self.today - timedelta(days=7), 1100)
        latest = reference("next", self.today, 900)
        Favorite.objects.create(user=self.owner, reference=first)
        settings = WatchSettings.objects.create(user=self.owner)
        refresh_alerts(self.owner, settings)
        refresh_alerts(self.owner, settings)
        alert = Alert.objects.get(kind=Alert.Kind.PRICE)
        self.assertEqual(alert.target_id, latest.pk)
        self.assertIn("Disminución", alert.title)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("read-alert", args=[alert.pk])).status_code, 404)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(reverse("alerts")), alert.title)
        self.assertRedirects(self.client.post(reverse("read-alert", args=[alert.pk])), reverse("alerts"))
        alert.refresh_from_db()
        self.assertTrue(alert.read)

    def test_trend_import_validation_idempotency_and_permission_gate(self):
        accessory = self.trend(metric=TrendSeries.Metric.SEARCH)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(csrf.post(reverse("quote-new"), self.quote_data).status_code, 403)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "trend.csv"
            header = "week_end,value,active_listings\n"
            path.write_text(header + f"{self.today},75,\n", encoding="utf-8")
            call_command("import_commercial_trends", series=accessory.pk, file=path, dry_run=True, stdout=StringIO())
            self.assertFalse(accessory.observations.exists())
            for _ in range(2):
                call_command("import_commercial_trends", series=accessory.pk, file=path, stdout=StringIO())
            self.assertEqual(accessory.observations.get().value, 75)
            path.write_text(header + f"{self.today},101,\n", encoding="utf-8")
            with self.assertRaises(CommandError):
                call_command("import_commercial_trends", series=accessory.pk, file=path, stdout=StringIO())
            self.assertEqual(accessory.observations.get().value, 75)
            CommercialSource.objects.filter(pk=self.source.pk).update(authorized=False)
            with self.assertRaises(CommandError):
                call_command("import_commercial_trends", series=accessory.pk, file=path, stdout=StringIO())
        self.assertEqual(self.client.get(reverse("trend-detail", args=[accessory.pk])).status_code, 404)

