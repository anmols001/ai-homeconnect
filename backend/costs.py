"""Money figures shown with each home: rent deposit and move-in cost, or EMI, income needed and 5-year value, and a price check."""
from collections import defaultdict
from statistics import median
from typing import Optional

# shortcut: typical deposit asks per city (Bengaluru is known for high deposits); replace with each owner's real figure
DEPOSIT_MONTHS = {"Bengaluru": 6, "Hyderabad": 3}
DEFAULT_DEPOSIT_MONTHS = 2
MIN_COMPARABLE = 3  # fewer homes than this and a "typical price" would be a guess, so none is shown; the card always says how many
LOAN_RATE, LOAN_YEARS, DOWN_PAYMENT, EMI_SHARE_OF_INCOME = 8.5, 20, 0.2, 0.4


def emi(principal: float, annual_rate: float = LOAN_RATE, years: int = LOAN_YEARS) -> float:
    r, n = annual_rate / 12 / 100, years * 12
    return principal * r * (1 + r) ** n / ((1 + r) ** n - 1)


def costs(l) -> dict:
    if l["mode"] == "rent":
        months = DEPOSIT_MONTHS.get(l["city"], DEFAULT_DEPOSIT_MONTHS)
        return {"deposit": months * l["price"], "deposit_months": months, "move_in": (months + 1) * l["price"]}
    monthly = emi(l["price"] * (1 - DOWN_PAYMENT))
    return {"down_payment": round(l["price"] * DOWN_PAYMENT), "emi": round(monthly), "income_needed": round(monthly / EMI_SHARE_OF_INCOME),
            "value_in_5y": round(l["price"] * (1 + l["growth"] / 100) ** 5), "rate": LOAN_RATE, "years": LOAN_YEARS}


def rates_by_locality(all_listings) -> dict:
    """Price per sq ft of every home, grouped by (city, locality, mode). Build once per search."""
    out = defaultdict(list)
    for l in all_listings:
        out[(l["city"], l["locality"], l["mode"])].append((l["id"], l["price"] / l["area"], l["sample"]))
    return out


def price_check(l, rates) -> Optional[dict]:
    """How this home's price compares with the other homes in its locality, per sq ft so a bigger flat is not 'dearer'.
    shortcut: ignores age, floor and view; with real data compare within the same BHK and furnishing."""
    others = [(r, s) for i, r, s in rates.get((l["city"], l["locality"], l["mode"]), []) if i != l["id"]]
    if len(others) < MIN_COMPARABLE:
        return None
    typical = median(r for r, _ in others) * l["area"]
    return {"typical": round(typical), "diff_pct": round((l["price"] / typical - 1) * 100), "n": len(others),
            "n_sample": sum(s for _, s in others)}
