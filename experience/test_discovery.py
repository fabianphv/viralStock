from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse


class DiscoveryTests(TestCase):
    def test_navigation_and_category_assets_render(self):
        home = self.client.get(reverse("home"))
        self.assertContains(home, "Navegación móvil")
        self.assertContains(home, "visual-perfume.svg")
        self.assertContains(home, "/negocios/radar/?category=perfume")
        self.assertContains(home, "/manifest.webmanifest")

    def test_private_comparison_requires_account_and_compatible_location(self):
        url = reverse("private-comparison")
        self.assertEqual(self.client.get(url).status_code, 302)
        user = get_user_model().objects.create_user("comparison")
        self.client.force_login(user)
        values = {
            "region": 6, "commune": "06101", "product": "Arroz", "unit": "kg",
            "first_price": "1050", "first_amount": "1.5", "second_price": "1600",
            "second_amount": "2", "equivalent": "on",
        }
        response = self.client.post(url, values)
        self.assertEqual(response.context["result"]["difference"], Decimal(100))
        self.assertContains(response, "Rancagua")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIsNone(self.client.post(url, values | {"region": 13}).context["result"])
        self.assertIsNone(self.client.post(url, values | {"equivalent": ""}).context["result"])
        protected = Client(enforce_csrf_checks=True)
        protected.force_login(user)
        self.assertEqual(protected.post(url, values).status_code, 403)
