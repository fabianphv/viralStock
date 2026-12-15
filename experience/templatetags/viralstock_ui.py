from decimal import Decimal, ROUND_HALF_UP

from django import template

from experience.prices import REGIONS

register = template.Library()


@register.filter
def region_name(value):
    return REGIONS.get(value, value)


@register.filter
def grouped(value):
    return f"{int(value):,}".replace(",", ".")


@register.filter
def clp(value):
    rounded = Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    sign = "−" if rounded < 0 else ""
    return f"{sign}${grouped(abs(rounded))}"


@register.filter
def percent(value):
    return f"{value:+.1f}".replace(".", ",") + " %"


@register.filter
def divided_by(value, denominator):
    return Decimal(value) / Decimal(denominator)

