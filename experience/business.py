from decimal import Decimal, ROUND_CEILING


def estimate(scenario):
    budget = scenario["budget"]
    units = scenario["units"]
    purchase = scenario["purchase"]
    sale = scenario["sale"]
    fixed = scenario["transport"] + scenario["extra"]
    net_rate = 1 - scenario["commission"] / Decimal(100)
    revenue = sale * units
    fees = revenue * (1 - net_rate)
    investment = purchase * units + fixed
    profit = revenue - fees - investment
    contribution = sale * net_rate - purchase
    break_even = None
    if contribution > 0:
        break_even = (fixed / contribution).to_integral_value(rounding=ROUND_CEILING)
    elif contribution == 0 and fixed == 0:
        break_even = 0
    return {
        "investment": investment,
        "within_budget": investment <= budget,
        "budget_gap": max(investment - budget, 0),
        "revenue": revenue,
        "fees": fees,
        "profit": profit,
        "margin": profit / revenue * 100 if revenue else None,
        "roi": profit / investment * 100 if investment else None,
        "break_even": break_even,
        "can_break_even": break_even is not None and break_even <= units,
    }

