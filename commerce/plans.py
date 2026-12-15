from dataclasses import dataclass

from django.utils import timezone

from .models import TrialPlan


@dataclass(frozen=True)
class Limits:
    name: str
    price: int
    market_pairs: int
    public_months: int
    opportunities: int


PLANS = {
    TrialPlan.Plan.FREE: Limits("Gratuito", 0, 8, 2, 5),
    TrialPlan.Plan.SAVINGS: Limits("Ahorro Premium", 990, 30, 2, 5),
    TrialPlan.Plan.BUSINESS: Limits("Negocios Premium", 2990, 8, 36, 24),
    TrialPlan.Plan.FULL: Limits("Premium completo", 3490, 30, 36, 24),
}


def limits_for(user):
    if user.is_authenticated:
        plan = getattr(user, "trialplan", None)
        if plan and plan.expires > timezone.now():
            return PLANS[plan.plan]
    return PLANS[TrialPlan.Plan.FREE]

