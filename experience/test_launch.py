import logging
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import caches
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from commerce.logging_filters import RedactOAuthReturn
from commerce.models import TrialPlan


class LaunchSecurityTests(TestCase):
    def setUp(self):
        self.limits = caches["account_limits"]
        self.limits.clear()
        self.addCleanup(self.limits.clear)

    def test_login_throttles_forged_forwarding_and_admin_uses_same_limit(self):
        client = Client()
        with patch("django.contrib.auth.forms.authenticate", return_value=None) as auth:
            for attempt in range(10):
                result = client.post(reverse("login"), {"username": "user", "password": "invalid"},
                                     HTTP_X_FORWARDED_FOR=f"192.0.2.{attempt}")
                self.assertEqual(result.status_code, 200)
            self.assertEqual(auth.call_count, 10)
            blocked = client.post(reverse("admin:login"), {"username": "user", "password": "invalid"},
                                  HTTP_X_FORWARDED_FOR="192.0.2.12")
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("no-store", blocked["Cache-Control"])
            self.assertEqual(blocked["Retry-After"], "300")
            self.assertEqual(auth.call_count, 10)
            self.assertEqual(client.post(reverse("login"), REMOTE_ADDR="192.0.2.40").status_code, 200)

    def test_plan_limits_ignore_form_url_and_profile_fields(self):
        member = get_user_model().objects.create_user("member")
        self.client.force_login(member)
        future = timezone.now() + timedelta(days=15)
        forged = {"plan": "full", "expires": future.isoformat(), "user": member.pk, "opportunities": 100,
                  "budget": 500000, "region": 5, "transport": 0, "extra": 0, "commission": 0, "loss": 0, "lots": 1}
        self.assertEqual(self.client.get(reverse("admin:commerce_trialplan_add")).status_code, 302)
        self.client.post(reverse("profile"), forged | {"theme": "dark"})
        self.assertFalse(TrialPlan.objects.filter(user=member).exists())
        for name, field, limit in (
            ("market-decisions", "opportunities", 5), ("public-demand", "public_months", 2),
            ("wholesale", "market_pairs", 8),
        ):
            get = self.client.get(reverse(name), forged)
            self.assertEqual(get.status_code, 200)
            self.assertEqual(getattr(get.context["plan"], field), limit)
        post = self.client.post(reverse("market-decisions"), forged)
        self.assertEqual(post.context["plan"].opportunities, 5)
        self.assertIn("no-store", post["Cache-Control"])
        TrialPlan.objects.create(user=member, plan="full", expires=future)
        self.assertEqual(self.client.get(reverse("market-decisions")).context["plan"].opportunities, 24)

    def test_private_pages_and_log_redaction(self):
        user = get_user_model().objects.create_user("private_member")
        self.client.force_login(user)
        for name in ("profile", "alerts", "shopping", "home", "sources"):
            self.assertIn("no-store", self.client.get(reverse(name))["Cache-Control"])
        for path in ("/cuenta/recuperar/uid/example-token/", "/cuenta/fuentes/mercadolibre/retorno/?code=example-token",
                     "/negocios/cotizaciones/123/?budget=example-token"):
            record = logging.LogRecord("django.server", logging.INFO, "", 0, "%s",
                                       (f"GET {path} HTTP/1.1",), None)
            self.assertTrue(RedactOAuthReturn().filter(record))
            self.assertNotIn("example-token", record.getMessage())

    def test_search_treats_punctuation_as_text_and_escapes_markup(self):
        for route in ("ahorro", "retail-history", "radar"):
            query = "O'Higgins <b>ejemplo</b>"
            response = self.client.get(reverse(route), {"q": query})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "&lt;b&gt;ejemplo&lt;/b&gt;")
            self.assertNotContains(response, "<b>ejemplo</b>")

    @override_settings(SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True, SECURE_SSL_REDIRECT=True)
    def test_production_cookies_and_session_rotation(self):
        user = get_user_model().objects.create_user("cookie-user", password="test-only-passphrase")
        self.assertEqual(self.client.get(reverse("login")).status_code, 301)
        start_session = self.client.session.session_key
        result = self.client.post(reverse("login"), {"username": user.username, "password": "test-only-passphrase"},
                                  secure=True)
        self.assertEqual(result.status_code, 302)
        self.assertNotEqual(self.client.session.session_key, start_session)
        self.assertTrue(result.cookies["sessionid"]["secure"])
        self.assertTrue(result.cookies["sessionid"]["httponly"])
        self.assertEqual(result.cookies["sessionid"]["samesite"], "Lax")
        self.assertTrue(result.cookies["csrftoken"]["secure"])
        self.assertEqual(result.cookies["csrftoken"]["samesite"], "Lax")
        self.client.post(reverse("logout"), secure=True)
        self.assertEqual(self.client.get(reverse("profile"), secure=True).status_code, 302)
