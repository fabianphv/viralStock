from django.db import models


class DataSource(models.Model):
    slug = models.SlugField(unique=True)
    name = models.CharField(max_length=160)
    resource_url = models.URLField()
    license_name = models.CharField(max_length=160)
    attribution = models.CharField(max_length=255)

    def __str__(self):
        return self.name


class WeeklyReferencePrice(models.Model):
    """Estadística semanal de mercado agregada, expresada en CLP."""

    source = models.ForeignKey(DataSource, on_delete=models.PROTECT)
    region_code = models.PositiveSmallIntegerField()
    sector = models.CharField(max_length=120)
    outlet_type = models.CharField(max_length=120)
    product_group = models.CharField(max_length=120)
    product = models.CharField(max_length=255)
    unit = models.CharField(max_length=80)
    week_start = models.DateField()
    week_end = models.DateField()
    minimum_clp = models.PositiveIntegerField()
    maximum_clp = models.PositiveIntegerField()
    average_clp = models.DecimalField(max_digits=17, decimal_places=6)

    class Meta:
        indexes = [
            models.Index(fields=["-week_start", "region_code", "id"], name="marketdata_week_region_idx"),
            models.Index(fields=["region_code", "sector", "outlet_type"], name="marketdata_location_idx"),
            models.Index(fields=["-week_end", "id"], name="marketdata_latest_end_idx"),
            models.Index(
                fields=["source", "product", "unit", "week_start"],
                name="marketdata_comparison_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "source", "region_code", "sector", "outlet_type",
                    "product_group", "product", "unit", "week_start",
                ],
                name="marketdata_unique_weekly_reference",
            ),
            models.CheckConstraint(
                condition=models.Q(week_end__gte=models.F("week_start")),
                name="marketdata_reference_week_range",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    average_clp__gte=models.F("minimum_clp"),
                    average_clp__lte=models.F("maximum_clp"),
                ),
                name="marketdata_reference_price_range",
            ),
        ]
