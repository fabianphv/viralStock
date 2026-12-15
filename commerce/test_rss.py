from datetime import timedelta
from email.utils import format_datetime
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Alert, RssFavorite, RssTrend
from .trends_rss import parse_feed, save_signals


class RssTests(TestCase):
    def feed(self, rows, date):
        items = "".join(
            f"<item><title>{term}</title><pubDate>{format_datetime(date)}</pubDate>"
            f"<ht:approx_traffic>{volume}</ht:approx_traffic></item>"
            for term, volume in rows
        )
        return f'<rss xmlns:ht="https://trends.google.com/trending/rss"><channel>{items}</channel></rss>'.encode()

    def test_classifies_ranks_and_filters_within_one_capture(self):
        now = timezone.now()
        xml = self.feed([
            ("Perfumes árabes", "2,000+"), ("Serum facial", "2,000+"),
            ("Cargadores USB", "500+"), ("Perfumes Arabes", "500+"),
            ("Perfumes elecciones", "50,000+"), ("Suns - Timberwolves", "100,000+"),
        ], now)
        with patch("commerce.trends_rss.read", side_effect=[b"User-agent: *", xml]):
            call_command("refresh_google_rss")
        response = self.client.get(reverse("radar"))
        self.assertEqual([item[1] for item in response.context["signals"]], [1, 1, 2])
        self.assertEqual(RssTrend.objects.count(), 3)
        response = self.client.get(reverse("radar"), {"q": "arabes"})
        self.assertEqual(len(response.context["signals"]), 1)
        self.assertContains(response, "Perfumes árabes")
        self.assertNotContains(response, "elecciones")

    def test_favorites_are_private_and_reappearance_alerts_are_idempotent(self):
        now = timezone.now().replace(microsecond=0)
        initial = self.feed([("Perfumes árabes", "500+")], now - timedelta(hours=1))
        items, _ = parse_feed(initial, now)
        save_signals(items, now)
        trend = RssTrend.objects.get()
        owner = get_user_model().objects.create_user(username="rss-owner")
        self.client.force_login(owner)
        url = reverse("rss-favorite", args=[trend.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(RssFavorite.objects.count(), 1)
        save_signals(items, now)
        self.assertFalse(Alert.objects.exists())
        updated, _ = parse_feed(self.feed([("Perfumes arabes", "1,000+")], now), now)
        save_signals(updated, now)
        save_signals(updated, now)
        self.assertEqual(Alert.objects.get().user, owner)
        self.assertEqual(RssTrend.objects.count(), 1)
        self.assertContains(self.client.get(reverse("alerts")), "Abrir búsquedas emergentes")

    def test_honors_robots_without_fetching_disallowed_feed(self):
        with patch("commerce.trends_rss.read", return_value=b"User-agent: *\nDisallow: /trending/rss") as read:
            with self.assertRaises(CommandError):
                call_command("refresh_google_rss")
        self.assertEqual(read.call_count, 1)

