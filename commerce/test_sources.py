import hashlib
from datetime import date, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import bacan, google_trends, meli, pricto
from .models import CommercialSource, HistoricalRetailPrice, SourceRun, TrendObservation, TrendSeries
from .provider_http import ProviderError


class SourceTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_superuser(username="owner")
        self.other = get_user_model().objects.create_user(username="shopper")
        self.today = timezone.localdate()
        self.gtin = "4006381333931"

    def source(self, provider, **extra):
        return CommercialSource.objects.create(
            integration_key=provider, name=provider, terms_url="https://example.test/terms",
            rights_evidence="Autorización simulada", attribution="Fuente de prueba", authorized=True,
            reviewed_on=self.today, **extra,
        )

    def test_bacan_import_idempotency_coverage_and_comparison(self):
        header = (
            "chain,chain_product_id,name,brand,category,barcode,barcode_source,price_clp,list_price_clp,"
            "on_sale,price_covers_kg,pack_units,in_stock,checked_on,page_check,large_price_move,url\n"
        )
        rows = [
            "Jumbo,1,Producto,Marca,Categoria,4006381333931,chain,1000,,false,,,true,2026-11-24,,false,https://www.jumbo.cl/p",
            "Unimarc,2,Producto,Marca,Categoria,4006381333931,chain,1200,,false,,,,2026-11-21,,false,https://www.unimarc.cl/p",
            "Central Mayorista,3,Producto,Marca,Categoria,4006381333931,chain,2500,,false,,3,true,2026-11-24,,false,https://www.centralmayorista.cl/p",
            "Líder,4,Producto,Marca,Categoria,4006381333931,derived,800,,false,,,true,2026-11-24,,false,https://www.lider.cl/p",
        ]
        raw = (header + "\n".join(rows) + "\n").encode()
        with self.assertRaises(ValueError):
            bacan.import_snapshot(raw)
        with patch("commerce.bacan.SHA256", hashlib.sha256(raw).hexdigest()):
            first = bacan.import_snapshot(raw)
            second = bacan.import_snapshot(raw)
        self.assertEqual(first["added"], 4)
        self.assertEqual(second["added"], 0)
        self.assertEqual(HistoricalRetailPrice.objects.count(), 4)
        response = self.client.get(reverse("retail-history"), {"q": self.gtin})
        self.assertEqual(response.context["comparisons"], [])
        HistoricalRetailPrice.objects.filter(chain="Unimarc").update(checked_on=date(2026, 11, 24))
        response = self.client.get(reverse("retail-history"), {"q": self.gtin})
        self.assertContains(response, "+20,0 %")
        self.assertContains(response, "código derivado")
        self.assertEqual(len(response.context["comparisons"]), 1)
        self.assertEqual(len(response.context["comparisons"][0][1]), 2)

    def test_owner_google_upload_and_paired_comparison(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("sources")).status_code, 403)
        self.assertEqual(self.client.post(reverse("sources"), {"action": "google"}).status_code, 403)
        self.client.force_login(self.owner)
        weeks = [self.today - timedelta(weeks=offset) for offset in range(5, 0, -1)]
        raw = ("Category: All categories\n\nWeek,Auriculares: (Chile),Fundas: (Chile)\n" + "\n".join(
            f"{week},{12 + index * 10},{20 + index if index != 0 else '<1'}"
            for index, week in enumerate(weeks)
        )).encode()
        url = "https://trends.google.com/trends/explore?geo=CL&q=auriculares%2Cfundas"
        for _ in range(2):
            response = self.client.post(reverse("sources"), {
                "action": "google", "file": SimpleUploadedFile("multiTimeline.csv", raw),
                "category": "phones", "original_url": url, "reviewed": "on",
            })
            self.assertRedirects(response, reverse("sources"))
        self.assertEqual(TrendObservation.objects.count(), 9)
        term = TrendSeries.objects.get(name="Auriculares")
        other = TrendSeries.objects.get(name="Fundas")
        response = self.client.get(reverse("trend-detail", args=[term.pk]), {"comparar": other.pk})
        self.assertContains(response, "Fuente de datos: Google Trends")
        self.assertEqual(len(response.context["comparisons"]), 4)
        self.assertEqual(term.metric, TrendSeries.Metric.SEARCH)
        with self.assertRaises(ValueError):
            google_trends.import_export(raw.replace(b"(Chile)", b"(Argentina)"), "phones", url)

    def valid_pricto_payload(self, charge=2):
        return {
            "data": {"prices": [{
                "currency": "CLP", "price": 500, "observed_at": timezone.now().isoformat(),
                "url": "https://example.test/product", "retailer": {"name": "Cadena de prueba"},
                "match": {"kind": "identical", "method": "gtin"},
            }]},
            "meta": {"credits_charged": charge, "credits_remaining": 50,
                     "attribution": {"text": "Fuente de prueba"}},
        }

    @patch.dict("os.environ", {"VIRALSTOCK_PRICTO_API_KEY": "sk_live_test_fixture"})
    @patch("commerce.pricto.time.sleep")
    @patch("commerce.pricto.get_json")
    def test_pricto_checks_free_balance_caps_and_deduplicates(self, adapter, sleep):
        self.source("pricto")
        account = {"data": {"plan": "free", "environment": "live", "credits": {
            "balance": 2, "included_monthly": 100,
        }}}
        adapter.side_effect = [account, self.valid_pricto_payload()]
        self.assertEqual(pricto.lookup(self.gtin)[0]["retailer"], "Cadena de prueba")
        query = parse_qs(urlsplit(adapter.call_args.args[0]).query)
        self.assertEqual(query["max_credits"], ["2"])
        self.assertEqual(pricto.credits_committed(timezone.now()), 2)
        SourceRun.objects.update(started_at=timezone.now() - timedelta(minutes=1))
        with self.assertRaisesMessage(ProviderError, "últimas 24 horas"):
            pricto.lookup(self.gtin)
        self.assertEqual(adapter.call_count, 2)
        self.assertEqual(HistoricalRetailPrice.objects.count(), 0)

    @patch.dict("os.environ", {"VIRALSTOCK_PRICTO_API_KEY": "sk_live_test_fixture"})
    @patch("commerce.pricto.time.sleep")
    @patch("commerce.pricto.get_json")
    def test_pricto_rejects_paid_plan_and_separates_sandbox(self, adapter, sleep):
        self.source("pricto")
        adapter.side_effect = [
            {"data": {"plan": "builder", "environment": "live", "credits": {
                "balance": 100, "included_monthly": 15000,
            }}},
            {"data": {"plan": "builder", "environment": "test"}},
            self.valid_pricto_payload(),
        ]
        with self.assertRaisesMessage(ProviderError, "plan Free"):
            pricto.lookup(self.gtin)
        self.assertEqual(adapter.call_count, 1)
        self.assertEqual(len(pricto.lookup(self.gtin, test=True)), 1)
        self.assertEqual(SourceRun.objects.get(mode="test").credits_used, 0)
        self.assertEqual(HistoricalRetailPrice.objects.count(), 0)

    @patch.dict("os.environ", {"VIRALSTOCK_PRICTO_API_KEY": "sk_live_test_fixture"})
    @patch("commerce.pricto.time.sleep")
    @patch("commerce.pricto.get_json")
    def test_uncertain_pricto_charge_retains_reservation(self, adapter, sleep):
        self.source("pricto")
        adapter.side_effect = [
            {"data": {"plan": "free", "environment": "live", "credits": {
                "balance": 100, "included_monthly": 100,
            }}},
            ProviderError("Sin confirmación de consumo."),
        ]
        with self.assertRaises(ProviderError):
            pricto.lookup(self.gtin)
        self.assertEqual(pricto.credits_committed(timezone.now()), pricto.PER_CALL)

    @patch.dict("os.environ", {
        "VIRALSTOCK_MELI_CLIENT_ID": "fixture-id", "VIRALSTOCK_MELI_CLIENT_SECRET": "fixture-secret",
        "VIRALSTOCK_MELI_REDIRECT_URI": "https://example.test/cuenta/fuentes/mercadolibre/retorno/",
    })
    @patch("commerce.meli.get_json")
    def test_oauth_state_pkce_and_private_chilean_endpoint(self, transport):
        self.source("meli")
        response = self.client.get(reverse("meli-callback"), {"code": "fixture-code", "state": "fixture-state"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(response.has_header("Location"))
        self.addCleanup(meli.TOKENS.clear)
        session = {}
        url = meli.start(session)
        params = parse_qs(urlsplit(url).query)
        self.assertEqual(params["code_challenge_method"], ["S256"])
        with self.assertRaises(ProviderError):
            meli.finish(self.owner.pk, session, "invalid", "code")
        transport.assert_not_called()
        meli.start(session)
        state = session["meli_oauth"]["state"]
        transport.side_effect = [
            {"access_token": "fixture", "expires_in": 60, "refresh_token": "refresh-fixture"},
            [{"keyword": "audífonos", "url": "https://listado.mercadolibre.cl/audifonos"}],
        ]
        meli.finish(self.owner.pk, session, state, "code")
        self.assertIn(b"code_verifier=", transport.call_args.args[2])
        self.assertEqual(len(meli.trends(self.owner.pk)), 1)
        self.assertEqual(transport.call_args.args[0], "https://api.mercadolibre.com/trends/MLC")
        self.assertFalse(TrendObservation.objects.exists())

