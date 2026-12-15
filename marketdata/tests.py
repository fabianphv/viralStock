from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import DataSource, WeeklyReferencePrice


class WeeklyReferencePriceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        source = DataSource.objects.create(
            slug="test-source",
            name="Fuente de prueba",
            resource_url="https://example.test/",
            license_name="Licencia de prueba",
            attribution="Atribución de prueba",
        )
        cls.reference = {
            "source": source,
            "region_code": 13,
            "sector": "Sector de prueba",
            "outlet_type": "Comercio de prueba",
            "product_group": "Grupo de prueba",
            "product": "Producto de prueba",
            "unit": "kg",
            "week_start": date(2026, 12, 7),
            "week_end": date(2026, 12, 11),
            "minimum_clp": 1000,
            "maximum_clp": 1900,
            "average_clp": Decimal("1500.25"),
        }

    def test_preserves_average_precision(self):
        price = WeeklyReferencePrice.objects.create(**self.reference)
        price.refresh_from_db()
        self.assertEqual(price.average_clp, self.reference["average_clp"])

    def test_rejects_duplicate_observations(self):
        WeeklyReferencePrice.objects.create(**self.reference)
        with self.assertRaises(IntegrityError), transaction.atomic():
            WeeklyReferencePrice.objects.create(**self.reference)

    def test_rejects_inconsistent_observations(self):
        invalid_values = {"week_end": date(2026, 12, 6), "average_clp": Decimal("1900.01")}
        for field, value in invalid_values.items():
            with self.subTest(field=field):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    WeeklyReferencePrice.objects.create(**(self.reference | {field: value}))


class ImportOdepaTests(TestCase):
    header = (
        "Anio,Fecha inicio,Fecha termino,ID region,Sector,Tipo de punto monitoreo,"
        "Grupo,Producto,Unidad,Precio minimo,Precio maximo,Precio promedio\n"
    )
    row = (
        '2026,2025-12-29,2026-01-02,4,Sector de prueba,Supermercado,'
        'Grupo de prueba,Producto de prueba,$/kilo,1000,2000,"1500,123456"\n'
    )

    def import_csv(self, *rows, **options):
        stdout = StringIO()
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_text(self.header + "".join(rows), encoding="utf-8-sig")
            call_command(
                "import_odepa", csv=path, year=2026, stdout=stdout,
                stderr=StringIO(), **options,
            )
        return stdout.getvalue()

    def test_dry_run_and_absent_region_do_not_write(self):
        self.import_csv(self.row, dry_run=True)
        summary = self.import_csv(self.row, region=6)
        self.assertIn("O’Higgins", summary)
        self.assertFalse(DataSource.objects.exists())

    def test_idempotency_and_source_revisions(self):
        summary = self.import_csv(self.row, self.row)
        self.assertIn("Duplicados idénticos: 1", summary)
        price = WeeklyReferencePrice.objects.get()
        self.assertEqual(price.average_clp, Decimal("1500.123456"))
        correction = self.row.replace("1500,123456", "1600,654321")
        summary = self.import_csv(correction)
        self.assertIn("Nuevas: 0", summary)
        price.refresh_from_db()
        self.assertEqual(price.average_clp, Decimal("1600.654321"))
        self.assertEqual(price.source.license_name, "Creative Commons Attribution")
        self.assertEqual(WeeklyReferencePrice.objects.count(), 1)

    def test_invalid_file_keeps_existing_data_intact(self):
        self.import_csv(self.row)
        correction = self.row.replace("1500,123456", "1600,654321")
        invalid = self.row.replace("1500,123456", "9999,000000")
        with self.assertRaises(CommandError):
            self.import_csv(correction, invalid)
        self.assertEqual(WeeklyReferencePrice.objects.get().average_clp, Decimal("1500.123456"))

    def test_conflicting_source_duplicates_are_rejected(self):
        with self.assertRaisesMessage(CommandError, "Observaciones en conflicto"):
            self.import_csv(self.row, self.row.replace("1500,123456", "1600,654321"))
        self.assertFalse(WeeklyReferencePrice.objects.exists())

    def test_admin_displays_observations_without_edit_actions(self):
        self.import_csv(self.row)
        self.client.force_login(
            get_user_model().objects.create_superuser(username="marketdata-test"),
        )
        response = self.client.get(reverse("admin:marketdata_weeklyreferenceprice_changelist"))
        self.assertContains(response, "Producto de prueba")
        self.assertFalse(response.context["has_add_permission"])
        change_url = reverse(
            "admin:marketdata_weeklyreferenceprice_change",
            args=[WeeklyReferencePrice.objects.get().pk],
        )
        self.assertEqual(self.client.post(change_url).status_code, 403)
