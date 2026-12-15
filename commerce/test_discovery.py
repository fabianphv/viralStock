from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import PrivateQuote, ProcurementArchive, ProcurementMetric, TrialPlan


class BuyerDiscoveryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.region = "Región del Libertador General Bernardo O’Higgins"
        self.url = reverse("market-decisions")
        self.filters = {"region": 6, "commune": "06101", "budget": 100000, "lots": 1,
                        "transport": 0, "extra": 0, "commission": 0, "loss": 0}
        day = timezone.localdate().replace(day=1)
        for count in (3, 4, 1):
            day = (day - timedelta(days=1)).replace(day=1)
            archive = ProcurementArchive.objects.create(
                kind="oc", month=day, observed_at=timezone.now(), line_count=30, has_local_projection=True,
            )
            for commune, stage, lines in (("06101", "received", count), ("06108", "received", 19),
                                          ("", "received", 30), ("06101", "ordered", 9)):
                ProcurementMetric.objects.create(
                    archive=archive, stage=stage, commune=commune, region=self.region, product_code="12345678",
                    product="Producto de prueba", category="Alimentos", unit="Unidad", lines=lines,
                )

    def test_demand_does_not_become_a_price_and_plan_limit_is_server_side(self):
        response = self.client.post(self.url, self.filters | {"public_months": 36})
        self.assertEqual(response.context["results"], [])
        self.assertEqual(response.context["discovery"]["total"], 7)
        self.assertEqual(response.context["discovery"]["products"][0]["change"], -25)
        self.assertContains(response, "faltan pares recientes")
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.url, self.filters).status_code, 403)
        self.assertIsNone(self.client.post(self.url, self.filters | {"region": 13}).context["discovery"])
        user = get_user_model().objects.create_user("buyer")
        TrialPlan.objects.create(user=user, plan=TrialPlan.Plan.BUSINESS, expires=timezone.now() + timedelta(days=1))
        self.client.force_login(user)
        self.assertEqual(self.client.post(self.url, self.filters).context["discovery"]["total"], 8)

    def test_private_opportunities_are_owned_local_and_within_budget(self):
        user = get_user_model().objects.create_user("owner")
        other = get_user_model().objects.create_user("other")
        values = dict(product_name="Arroz", category="food", region=6, commune="Rancagua", purchase_clp=4000,
                      sale_clp=8000, units=10, sell_through=90, risk_limit=20,
                      valid_until=timezone.localdate() + timedelta(days=1))
        quote = PrivateQuote.objects.create(user=user, **values)
        PrivateQuote.objects.create(user=other, **values)
        PrivateQuote.objects.create(user=user, **(values | {"commune": "Machalí"}))
        self.client.force_login(user)
        result = self.client.post(self.url, self.filters).context["private"]
        self.assertEqual([item[0].pk for item in result], [quote.pk])
        self.assertEqual(self.client.post(self.url, self.filters | {"budget": 10000}).context["private"], [])
