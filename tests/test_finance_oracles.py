"""Savings and loan math against the formulas every finance calculator uses.

Investor.gov's compound interest calculator and textbook annuity tables use the ordinary annuity
future value FV = start * (1 + r)^n + PMT * ((1 + r)^n - 1) / r; loan calculators (and the Federal
Student Aid standard plan) use the level payment P * r / (1 - (1 + r)^-n). Each is checked here by
an independent month-by-month loop on seeded random inputs, and by published worked values.
"""

import random
from decimal import ROUND_HALF_UP, Decimal, getcontext

from erastus.finance.debts import engine as DE
from erastus.finance.savings import engine as SE

getcontext().prec = 40


def _c(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def test_published_worked_values():
    assert DE.amortize(200000, 6, months=360)["payment"] == "1199.10"
    assert DE.amortize(10000, 5, months=60)["payment"] == "188.71"
    assert SE.future_value(0, 100, 10, 6) == Decimal("16387.93")


def test_future_value_matches_a_month_by_month_loop():
    rnd = random.Random(2025)
    for _ in range(2000):
        start, monthly, years = rnd.randrange(0, 50000), rnd.randrange(0, 2000), rnd.randrange(1, 41)
        rate = Decimal(rnd.randrange(0, 1200)) / 100
        bal, r = Decimal(start), rate / 100 / 12
        for _ in range(12 * years):
            bal = bal * (1 + r) + monthly  # deposit at the end of each month
        assert abs(SE.future_value(start, monthly, years, rate) - _c(bal)) <= Decimal("0.01"), (start, monthly, years, rate)


def test_amortization_pays_off_exactly_and_matches_the_formula():
    rnd = random.Random(1040)
    for _ in range(1000):
        principal, apr, n = rnd.randrange(500, 400000), Decimal(rnd.randrange(0, 2500)) / 100, rnd.choice([12, 36, 60, 120, 180, 360])
        out = DE.amortize(principal, apr, months=n)
        r = apr / 1200
        want = _c(Decimal(principal) / n) if r == 0 else _c(Decimal(principal) * r / (1 - (1 + r) ** -n))
        assert Decimal(out["payment"]) == want, (principal, apr, n)
        bal, k = Decimal(principal), 0  # interest rounded to the cent each month, as a lender's statement does
        while bal > 0:
            interest = _c(bal * r)
            pay = bal + interest if k == n - 1 else min(want, bal + interest)  # never collect more than is owed
            bal, k = bal + interest - pay, k + 1
        assert (out["months"], out["final_payment"], out["rows"][-1]["balance"]) == (k, str(pay), "0.00"), (principal, apr, n)
        assert k <= n and sum(Decimal(row["principal"]) for row in out["rows"]) == Decimal(principal)
