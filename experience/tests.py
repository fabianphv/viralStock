from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from marketdata.models import DataSource, WeeklyReferencePrice

from .business import estimate
from .models import Favorite, Profile, ShoppingItem, ShoppingList


class ExperienceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.source = DataSource.objects.create(
            slug="odepa-precios-consumidor-test", name="Fuente de prueba",
            resource_url="https://example.test/odepa", license_name="CC BY",
            attribution="Atribución de prueba",
        )
        cls.previous = cls.observation(1, 5, 1200)
        cls.current = cls.observation(8, 12, 1000)
        cls.alternative = cls.observation(8, 12, 800, outlet_type="Feria libre", sector="Otro sector")
        cls.incompatible = cls.observation(8, 12, 600, outlet_type="Feria libre", unit="$/litro")
        cls.owner = get_user_model().objects.create_user(username="owner", password="personal-pass-459")
        cls.other = get_user_model().objects.create_user(username="other", password="another-pass-619")

    @classmethod
    def observation(cls, start, end, average, **kwargs):
        fields = dict(
            source=cls.source, region_code=13, sector="Sector de prueba", outlet_type="Supermercado",
            product_group="Alimentos", product="Arroz de prueba", unit="$/kilo",
            week_start=date(2026, 6, start), week_end=date(2026, 6, end),
            minimum_clp=500, maximum_clp=3000, average_clp=Decimal(average),
        )
        return WeeklyReferencePrice.objects.create(**(fields | kwargs))

    def setUp(self):
        cache.clear()

    def test_start_page_and_real_market_scope(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Compra inteligente.")
        self.assertEqual(response.context["summary"]["observations"], 4)
        self.assertContains(response, "Arroz de prueba")
        response = self.client.get(reverse("ahorro"), {"q": "arroz", "region": 13})
        self.assertEqual(response.context["page"].paginator.count, 3)
        self.assertContains(response, "Arroz de prueba")
        response = self.client.get(reverse("ahorro"), {"region": 6})
        self.assertContains(response, "Sin observaciones")
        self.assertEqual(response.context["page"].paginator.count, 0)

    def test_search_paginates_and_keeps_filters(self):
        for index in range(20):
            self.observation(8, 12, 1000, product=f"Arroz lote {index:02}")
        response = self.client.get(reverse("ahorro"), {"q": "lote", "page": 2})
        self.assertEqual(response.context["page"].number, 2)
        self.assertEqual(len(response.context["page"].object_list), 2)
        self.assertContains(response, "q=lote&amp;page=1")

    def test_history_variation_and_compatible_savings(self):
        url = reverse("price", args=[self.current.pk])
        response = self.client.get(url, {"compare": self.alternative.pk, "quantity": 3})
        self.assertContains(response, "Disminución del promedio")
        self.assertEqual([row["average"] for row in response.context["chart"]], [1200, 1000])
        self.assertEqual(response.context["savings_total"], Decimal(600))
        response = self.client.get(url, {"compare": self.incompatible.pk, "quantity": 3})
        self.assertIsNone(response.context["savings_total"])

    def test_favorites_and_shopping_items_are_private(self):
        self.client.force_login(self.owner)
        destination = reverse("favorite", args=[self.current.pk])
        self.assertEqual(self.client.get(destination).status_code, 405)
        self.client.post(destination)
        self.client.post(reverse("favorite", args=[self.previous.pk]))
        self.assertEqual(Favorite.objects.filter(user=self.owner).count(), 1)
        self.client.post(reverse("shopping"), {"name": "Semanal"})
        shopping_list = ShoppingList.objects.get(user=self.owner)
        add_url = reverse("add-item", args=[self.current.pk])
        self.client.post(add_url, {"shopping_list": shopping_list.pk, "quantity": 2})
        item = ShoppingItem.objects.get(shopping_list=shopping_list)
        self.assertContains(self.client.get(reverse("shopping")), "$2.000")

        self.client.force_login(self.other)
        self.assertEqual(self.client.post(add_url, {"shopping_list": shopping_list.pk, "quantity": 4}).status_code, 400)
        self.assertEqual(self.client.post(reverse("update-item", args=[item.pk]), {"action": "remove"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("shopping")), "Semanal")
        item.refresh_from_db()
        self.assertEqual(item.quantity, Decimal(2))
        self.client.force_login(self.owner)
        update_url = reverse("update-item", args=[item.pk])
        self.assertRedirects(self.client.post(update_url, {"quantity": "1.5"}), reverse("shopping"))
        self.assertContains(self.client.get(reverse("shopping")), "$1.500")
        self.assertRedirects(self.client.post(update_url, {"action": "remove"}), reverse("shopping"))
        self.assertFalse(ShoppingItem.objects.filter(pk=item.pk).exists())
        self.assertTrue(WeeklyReferencePrice.objects.filter(pk=self.current.pk).exists())

    def test_account_lifecycle_and_csrf(self):
        data = {"username": "vecina", "email": "vecina@example.test",
                "password1": "collective-gardens-408", "password2": "collective-gardens-408"}
        self.assertEqual(Client(enforce_csrf_checks=True).post(reverse("signup"), data).status_code, 403)
        self.assertRedirects(self.client.post(reverse("signup"), data), reverse("profile"))
        form = {"first_name": "Ana", "email": data["email"], "theme": "dark", "region_code": 6}
        self.assertRedirects(self.client.post(reverse("profile"), form), reverse("profile"))
        self.assertEqual(Profile.objects.get(user__username="vecina").region_code, 6)
        self.assertContains(self.client.get(reverse("ahorro")), "O’Higgins")
        password = "market-plants-802"
        self.assertRedirects(self.client.post(reverse("password_change"), {
            "old_password": data["password1"], "new_password1": password, "new_password2": password,
        }), reverse("password_change_done"))
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))
        self.assertRedirects(self.client.post(reverse("login"), {
            "username": data["username"], "password": password,
        }), reverse("ahorro"))

    @override_settings(MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}})
    def test_reset_email_flow_is_prepared(self):
        self.owner.email = "owner@example.test"
        self.owner.save(update_fields=["email"])
        self.assertRedirects(
            self.client.post(reverse("password_reset"), {"email": self.owner.email}),
            reverse("password_reset_done"),
        )
        self.assertEqual(len(mail.outbox), 1)
        reset_link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
        response = self.client.get(reset_link, follow=True)
        self.assertContains(response, "Guardar contraseña")

    def test_business_scenarios_result_and_edge_cases(self):
        a = dict(budget=5000, purchase=1000, sale=2000, units=3,
                 transport=300, extra=200, commission=Decimal(10))
        b = a | {"sale": 2400}
        post = {f"{prefix}-{key}": value for prefix, scenario in (("a", a), ("b", b)) for key, value in scenario.items()}
        response = self.client.post(reverse("business"), post | {"compare": "1"})
        self.assertContains(response, "Escenario B")
        self.assertEqual(response.context["results"][0][1]["profit"], Decimal(1900))
        self.assertEqual(response.context["difference"], Decimal(1080))
        self.assertFalse(estimate(a | {"budget": 1})["within_budget"])
        self.assertIsNone(estimate(a | {"commission": Decimal(100)})["break_even"])
        self.assertIsNone(estimate(a | {"sale": 0})["margin"])

