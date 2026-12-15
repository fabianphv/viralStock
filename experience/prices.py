from decimal import Decimal

from django.core.cache import cache
from django.db.models import Count, Max

from marketdata.models import WeeklyReferencePrice

SOURCE_URL = "https://datos.odepa.gob.cl/dataset/precios-consumidor"
REFERENCES = WeeklyReferencePrice.objects.filter(source__slug__startswith="odepa-precios-consumidor-")
REGIONS = dict(enumerate((
    "Tarapacá", "Antofagasta", "Atacama", "Coquimbo", "Valparaíso", "O’Higgins",
    "Maule", "Biobío", "La Araucanía", "Los Lagos", "Aysén", "Magallanes",
    "Metropolitana", "Los Ríos", "Arica y Parinacota", "Ñuble",
), start=1))


def market_summary():
    return cache.get_or_set(
        "odepa-public-summary",
        lambda: REFERENCES.aggregate(
            observations=Count("pk"), regions=Count("region_code", distinct=True),
            latest=Max("week_end"),
        ),
        timeout=300,
    )


def filter_options(region=None):
    facets = cache.get_or_set(
        "odepa-public-facets-v1",
        lambda: list(REFERENCES.order_by().values_list("region_code", "sector", "outlet_type").distinct()),
        timeout=300,
    )
    matching = [(sector, outlet) for code, sector, outlet in facets if not region or code == region]
    return {
        "regions": sorted({code for code, _, _ in facets}),
        "sectors": sorted({sector for sector, _ in matching}),
        "outlets": sorted({outlet for _, outlet in matching}),
    }


def series(reference):
    return REFERENCES.filter(
        source_id=reference.source_id, region_code=reference.region_code,
        sector=reference.sector, outlet_type=reference.outlet_type,
        product_group=reference.product_group, product=reference.product, unit=reference.unit,
    )


def chart_data(rows):
    return [
        {
            "date": row.week_end.isoformat(), "average": float(row.average_clp),
            "minimum": row.minimum_clp, "maximum": row.maximum_clp,
        }
        for row in reversed(rows)
    ]


def variation(current, previous):
    if previous is None or previous.average_clp == 0:
        return None
    return (current.average_clp - previous.average_clp) / previous.average_clp * Decimal(100)

