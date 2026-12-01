"""Money figures shown with each home: rent deposit and move-in cost, or EMI, income needed and 5-year value."""

# shortcut: typical deposit asks per city (Bengaluru is known for high deposits); replace with each owner's real figure
DEPOSIT_MONTHS = {"Bengaluru": 6, "Hyderabad": 3}
DEFAULT_DEPOSIT_MONTHS = 2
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
