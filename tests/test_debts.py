"""SPEC-debts.md section 3, cases 1 to 47, with the official worked examples where they exist."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction as F

import pytest

from erastus.core.registry import all_tools, by_name
from erastus.finance.debts import appendix_j as J
from erastus.finance.debts import engine as E
from erastus.finance.debts.rules import RULES

d = date
Z = F(0)


def regular(amount, payments, unit, loan, first):
    t, f = J.unit_periods(loan, first, unit)
    apr = J.apr_actuarial([(Decimal(str(amount)), 0, Z)], J.series_flows([Decimal(str(p)) for p in payments], t, f), J.UNITS[unit][2])
    return t, f, J.round2(apr)


# ---------- Appendix J and 1026.22 (cases 1 to 24) ----------

def test_case1_iteration_worked_example():
    flows = J.series_flows([Decimal("33.61")] * 36, 1, Z)
    w = F(12)
    # J (b)(9)(ii): the published figures came from a 10 digit calculator
    assert abs(J.present_value(flows, Decimal("12.50"), w) - Decimal("1004.674391")) < Decimal("0.0001")
    assert abs(J.present_value(flows, Decimal("12.60"), w) - Decimal("1003.235366")) < Decimal("0.0001")
    assert abs(J.first_interpolation(flows, 1000, w, Decimal("12.50")) - Decimal("12.82483042")) < Decimal("0.0001")
    assert J.round2(J.apr_actuarial([(Decimal(1000), 0, Z)], flows, w)) == Decimal("12.83")


@pytest.mark.parametrize("case,amount,payments,unit,loan,first,t,f,apr", [
    (2, 5000, [230] * 24, "monthly", d(1978, 1, 10), d(1978, 2, 10), 1, Z, "9.69"),
    (3, 6000, [200] * 36, "monthly", d(1978, 2, 10), d(1978, 4, 1), 1, F(19, 30), "11.82"),
    (4, 5000, ["219.17"] * 24, "semimonthly", d(1978, 2, 23), d(1978, 3, 1), 0, F(6, 15), "10.34"),
    (5, 10000, [385] * 40, "quarterly", d(1978, 5, 23), d(1978, 10, 1), 1, F(39, 90), "8.97"),
    (6, 500, ["17.60"] * 30, "weekly", d(1978, 3, 20), d(1978, 4, 21), 4, F(4, 7), "14.96"),
    (7, 5000, [250] + [230] * 23, "monthly", d(1978, 1, 10), d(1978, 2, 10), 1, Z, "10.08"),
    (8, 400, ["39.50"] + ["38.31"] * 11, "every_4_weeks", d(1978, 3, 18), d(1978, 4, 20), 1, F(5, 28), "28.50"),
    (9, 5000, [230] * 23 + [280], "monthly", d(1978, 1, 10), d(1978, 2, 10), 1, Z, "10.50"),
    (10, 200, ["9.50"] * 19 + [30], "every_2_weeks", d(1978, 4, 3), d(1978, 4, 11), 0, F(8, 14), "12.22"),
    (11, 5000, [250] + [230] * 22 + [280], "monthly", d(1978, 1, 10), d(1978, 2, 10), 1, Z, "10.90"),
    (12, 8000, ["449.36"] + [465] * 18 + [200], "every_2_months", d(1978, 1, 10), d(1978, 3, 1), 0, F(52, 60), "7.30"),
])
def test_appendix_j_single_advance_examples(case, amount, payments, unit, loan, first, t, f, apr):
    assert regular(amount, payments, unit, loan, first) == (t, f, Decimal(apr))


@pytest.mark.parametrize("case,amount,payment,loan,pay,w,t,f,apr", [
    (13, 1000, 1080, d(1978, 1, 3), d(1978, 9, 15), F(365, 255), 1, Z, "11.45"),
    (14, 1000, 1044, d(1978, 7, 15), d(1979, 1, 15), F(2), 1, Z, "8.80"),
    (15, 1000, "1135.19", d(1978, 7, 17), d(1980, 1, 17), F(1), 1, F(6, 12), "8.76"),
    (16, 1000, 1240, d(1978, 1, 3), d(1980, 1, 3), F(1), 2, Z, "11.36"),
])
def test_appendix_j_single_payment_examples(case, amount, payment, loan, pay, w, t, f, apr):
    r = J.single_payment(amount, payment, loan, pay)
    assert (r["w"], r["t"], r["f"], r["apr"]) == (w, t, f, Decimal(apr))
    if case == 13:
        assert r["days"] == 255


def test_case17_skipped_payment_loan():
    pays = (J.series_flows([Decimal(100)] * 9, 0, F(26, 28)) + J.series_flows([Decimal(100)] * 6, 10, F(12, 28))
            + J.series_flows([Decimal(100)] * 6, 16, F(26, 28)) + J.series_flows([Decimal(100)] * 3, 23, F(12, 28)))
    assert len(pays) == 24
    assert J.round2(J.apr_actuarial([(Decimal(2135), 0, Z)], pays, F(13))) == Decimal("12.00")


def test_case18_skipped_payments_plus_single_payments():
    loan = d(1978, 3, 3)
    tf = [J.unit_periods(loan, x, "monthly") for x in (d(1978, 9, 15), d(1979, 3, 15), d(1979, 9, 15), d(1980, 2, 1))]
    assert tf == [(6, F(12, 30)), (12, F(12, 30)), (18, F(12, 30)), (22, F(29, 30))]
    pays = (J.series_flows([Decimal(1000)] * 3, 6, F(12, 30)) + [(Decimal(2000), 12, F(12, 30))]
            + J.series_flows([Decimal(750)] * 3, 18, F(12, 30)) + [(Decimal(1000), 22, F(29, 30))])
    assert J.round2(J.apr_actuarial([(Decimal(7350), 0, Z)], pays, F(12))) == Decimal("10.22")


MORTGAGE_STEPS = ["291.81", "300.18", "308.78", "317.61", "326.65", "335.92", "345.42", "355.15", "365.12", "375.33",
                  "385.76", "385.42", "385.03", "384.62", "384.17", "383.67", "383.13", "382.54", "381.90", "381.20",
                  "380.43", "379.60", "378.68", "377.69", "376.60", "375.42", "374.13", "372.72", "371.18", "369.50"]


def test_case19_mortgage_with_varying_payments():
    t, f = J.unit_periods(d(1978, 4, 10), d(1978, 6, 1), "monthly")
    assert (t, f) == (1, F(21, 30))
    amounts = [Decimal(a) for a in MORTGAGE_STEPS for _ in range(12)]
    assert len(amounts) == 360
    apr = J.apr_actuarial([(Decimal("39688.56"), 0, Z)], J.series_flows(amounts, t, f), F(12))
    assert J.round2(apr) == Decimal("9.80")


def test_case20_construction_loan_multiple_advances():
    start = d(1979, 4, 10)
    adv_dates = [d(1979, 6, 12), d(1979, 9, 18)]
    assert [J.unit_periods(start, x, "monthly") for x in adv_dates] == [(2, F(2, 30)), (5, F(8, 30))]
    assert J.unit_periods(start, d(1979, 12, 10), "monthly") == (8, Z)
    advances = [(Decimal(20000), 0, Z), (Decimal(20000), 2, F(2, 30)), (Decimal(20000), 5, F(8, 30))]
    pays = J.series_flows([Decimal("612.36")] * 240, 8, Z)
    assert J.round2(J.apr_actuarial(advances, pays, F(12))) == Decimal("10.25")


def test_case21_student_loan_payments_before_advances():
    zero = d(1978, 7, 1)
    dates = [(1800, d(1978 + k, 9, 5)) for k in range(4)] + [(1000, d(1979 + k, 1, 5)) for k in range(4)]
    tf = [J.unit_periods(zero, x, "monthly") for _, x in dates]
    assert tf[0] == (2, F(4, 30)) and tf[3] == (38, F(4, 30)) and tf[7] == (42, F(4, 30))
    advances = [(Decimal(a), t, f) for (a, _), (t, f) in zip(dates, tf)]
    pays = J.series_flows([Decimal(240)] * 50, 0, Z)
    assert J.round2(J.apr_actuarial(advances, pays, F(12))) == Decimal("32.04")


def test_case22_step_rate_comment():
    amounts = ["210.71"] * 24 + ["220.25"] * 24 + ["222.59"] * 12
    r = E.loan_apr(10000, amounts, "monthly", d(2026, 1, 1), d(2026, 2, 1))
    assert r["apr"] == Decimal("10.75")
    assert r["irregular"] is True
    assert J.tolerance_ok("11.00", r["apr"], True) and not J.tolerance_ok("11.01", r["apr"], True)


def test_case23_regular_tolerance_comment_22a2():
    assert J.tolerance_ok("10.00", "10.125", False)
    assert J.tolerance_ok("10.25", "10.125", False)
    assert not J.tolerance_ok("9.99", "10.125", False)
    assert not J.tolerance_ok("10.26", "10.125", False)


def test_case24_irregular_tolerance():
    assert J.tolerance_ok("10.50", "10.75", True) and J.tolerance_ok("11.00", "10.75", True)
    assert not J.tolerance_ok("10.49", "10.75", True)


# ---------- Appendix M1, M2 and 1026.7(b)(12) (cases 25 to 30) ----------

def test_case25_disclosed_years():
    assert E.disclosed_estimate(23) == "23 months"
    got = {m: E.disclosed_years(m) for m in (28, 29, 30, 32, 38, 41, 42)}
    assert got == {28: 2, 29: 2, 30: 3, 32: 3, 38: 3, 41: 3, 42: 4}


def test_case26_m1_estimate_tolerance():
    assert E.m1_estimate_ok(28, 30)
    assert E.m1_estimate_ok(32, 38)
    assert not E.m1_estimate_ok(28, 31)


def test_case27_m1_payment_tolerance():
    assert E.m1_payment_ok("35.45", "31.91") and E.m1_payment_ok("35.45", "38.99")
    assert not E.m1_payment_ok("35.45", "31.90") and not E.m1_payment_ok("35.45", "39.00")


def _rnd(x, q):
    return x.quantize(Decimal(q), rounding=ROUND_HALF_UP)


def m2_sas(apr, cbal, dmin, pmin, expm, rrate):
    """Appendix M2's SAS program, line by line, with exact decimals (SAS ROUND fuzzes ties)."""
    with localcontext() as ctx:
        ctx.prec = 34
        apr = [Decimal(a) for a in apr]
        cbal = [Decimal(c) for c in cbal]
        dmin, pmin, rrate = Decimal(dmin), Decimal(pmin), Decimal(rrate)
        days = Decimal(365) / 12
        xperrate = [a / 365 * days for a in apr]
        xperrate1a = (Decimal(expm) / 36) * xperrate[0] + (1 - Decimal(expm) / 36) * (rrate / 365) * days if expm > 0 else xperrate[0]
        tbal = sum(cbal)
        perrate36 = (cbal[0] * xperrate1a + cbal[1] * xperrate[1] + cbal[2] * xperrate[2]) / tbal
        pvaf = (1 - (1 + perrate36) ** -36) / perrate36
        pmt01 = _rnd(tbal / pvaf, "0.01")
        sumpmts36 = pmt01 * 36
        month, sumpmts, perrate, fcs = 0, Decimal(0), list(xperrate), []
        while True:
            month += 1
            pmt = _rnd(pmin * tbal, "0.01")
            if month >= expm and expm != 0:
                perrate[0] = (rrate / 365) * days
            if pmt < dmin:
                pmt = dmin
            x = [_rnd(cbal[i] * (1 + perrate[i]), "0.01") for i in range(3)]
            fc = x[0] + x[1] + x[2] - tbal
            if pmt > tbal + fc:
                for i in range(3):
                    if cbal[i] > 0:
                        pmt = _rnd(cbal[i] * (1 + perrate[i]), "0.01")
            if pmt <= x[0]:
                cbal = [x[0] - pmt, x[1], x[2]]
            if pmt > x[0] and x[1] > 0 and pmt <= x[0] + x[1]:
                cbal[1] = x[1] - (pmt - x[0])
                cbal[0] = Decimal(0)
                cbal[2] = x[2]
            if pmt > x[1] and x[2] > 0:
                cbal[2] = x[2] - (pmt - x[0] - x[1])
                cbal[1] = Decimal(0)
            sumpmts += pmt
            tbal = sum(cbal)
            fcs.append(fc)
            if not tbal > 0:
                break
        return {"month": month, "sumpmts": sumpmts, "pmt01": pmt01, "sumpmts36": sumpmts36,
                "savtot": _rnd(sumpmts, "1") - _rnd(sumpmts36, "1"), "fcs": fcs}


def test_case28_appendix_m2_sample():
    sas = m2_sas(["0.0", "0.17", "0.21"], ["500", "250", "250"], "20", "0.02", 6, "0.17")
    r = E.repayment_disclosure([(500, 0), (250, 17), (250, 21)], 20, 2, 6, 17)
    assert r["months"] == sas["month"] == 94
    assert r["disclosed_as"] == "8 years"
    assert r["total_cost"] == str(sas["sumpmts"]) == "1872.38"
    assert r["payment_36_months"] == str(sas["pmt01"]) == "35.45"
    assert r["total_cost_36_months"] == str(sas["sumpmts36"]) == "1276.20"
    assert r["savings_36_months"] == str(sas["savtot"]) == "596"
    assert sas["fcs"][0] == Decimal("7.92") and sas["fcs"][5] == Decimal("14.24")
    assert r["first_interest"] == "7.92"
    assert r["show_36_month_lines"] is True


def test_case29_short_payoff_omits_36_month_lines():
    r = E.repayment_disclosure([(300, 0)], 25, 2)
    assert r["months"] == 12 and r["disclosed_as"] == "12 months"
    assert r["show_36_month_lines"] is False


def test_case30_negative_amortization():
    r = E.repayment_disclosure([(1000, 30)], 0, 1)
    assert r["never_pays_off"] is True
    assert r["warning"].startswith("Minimum Payment Warning: Even if you make no more charges")
    assert r["also_say"] == RULES["m1"]["pay_more_text"]


# ---------- cards, plans, transfer, amortize, DTI (cases 31 to 40) ----------

def test_case31_card_minimums():
    rule = {"min_percent": 1, "min_floor": 25, "min_plus_interest": True}
    got = []
    for b in (3000, 1000, 500, 20):
        c = E.cents(b)
        got.append(E.dollars(E.minimum_payment(c, E.monthly_interest(c, 24), rule)))
    assert got == ["90.00", "30.00", "25.00", "20.40"]


A = {"name": "A", "kind": "personal", "balance": 100, "apr": 12, "min_payment": 50}
B = {"name": "B", "kind": "credit_card", "balance": 200, "apr": 24, "min_payment": 50}


def _by(p):
    return {r["name"]: r for r in p["debts"]}


def test_case32_avalanche():
    p = E.plan([A, B], "avalanche", 50)
    assert p["monthly_budget"] == "150.00" and p["order"] == ["B", "A"]
    r = _by(p)
    assert (r["A"]["payoff_month"], r["A"]["interest"]) == (3, "1.53")
    assert (r["B"]["payoff_month"], r["B"]["interest"]) == (3, "6.20")
    assert (p["months"], p["total_interest"], p["total_paid"]) == (3, "7.73", "307.73")


def test_case33_snowball():
    p = E.plan([A, B], "snowball", 50)
    r = _by(p)
    assert (r["A"]["payoff_month"], r["A"]["interest"]) == (2, "1.01")
    assert (r["B"]["payoff_month"], r["B"]["interest"]) == (3, "7.24")
    assert (p["total_interest"], p["total_paid"]) == ("8.25", "308.25")
    assert "Dave Ramsey" in p["note"]


def test_case34_compare_and_custom():
    c = E.compare([A, B], 50, ["A", "B"])
    assert c["lowest_interest"] == ["avalanche"]
    assert c["summary"]["custom"] == c["summary"]["snowball"]


def test_case35_payoff_dates():
    p = E.plan([A, B], "avalanche", 50, start="2026-12")
    assert _by(p)["A"]["payoff_date"] == "2027-02"


def test_case36_daily_method():
    assert E.monthly_interest(E.cents(1000), "36.5", "daily", E.days_in("2027-01", 1)) == 3100
    assert E.monthly_interest(E.cents(1000), "36.5", "daily", E.days_in("2027-01", 2)) == 2800
    with pytest.raises(ValueError):
        E.plan([A], "avalanche", 0, interest_method="daily")


def test_case37_never_paid():
    p = E.plan([{"name": "X", "kind": "payday", "balance": 1000, "apr": 36, "min_payment": 5}], "avalanche", 0)
    assert p["debts"][0]["never_paid"] is True and p["months"] is None
    assert p["flags"][0]["level"] == "review"


def test_case38_balance_transfer():
    t = E.transfer(3000, 24, 200, 3, 0, 12, 24)
    assert t["fee"] == "90.00"
    assert t["transfer"]["months"] == 16 and t["transfer"]["interest"] == "32.56"
    assert t["transfer"]["total_paid"] == "3122.56"
    assert t["balance_when_promo_ends"] == "690.00"
    assert t["payment_to_clear_by_promo_end"] == "257.50"
    assert t["flags"][0]["level"] == "review" and "deferred interest" in t["flags"][0]["message"]
    stay = E.plan([{"name": "s", "kind": "credit_card", "balance": 3000, "apr": 24, "min_payment": 200}], "avalanche", 0)
    assert (t["stay"]["months"], t["stay"]["interest"]) == (stay["months"], stay["total_interest"])


def test_case39_amortize_and_apr_agree():
    a = E.amortize(1000, 12, 12)
    assert a["payment"] == "88.85"
    assert a["rows"][0] == {"n": 1, "payment": "88.85", "interest": "10.00", "principal": "78.85", "balance": "921.15"}
    assert a["rows"][-1]["balance"] == "0.00" and a["months"] == 12
    r = E.loan_apr(1000, ["88.85"] * 12, "monthly", d(2027, 1, 1), d(2027, 2, 1))
    assert r["apr"] == Decimal("12.00") and r["irregular"] is False


def test_case40_dti_cfpb_example():
    r = E.dti([1500, 100, 400], 6000)
    assert r["dti_percent"] == "33.3"
    assert "not a law" in r["label"]


# ---------- hardship (cases 41 to 43) ----------

BILLS = [
    {"name": "rent", "category": "housing", "amount": 700},
    {"name": "electric", "category": "utilities", "amount": 100},
    {"name": "groceries", "category": "food", "amount": 150},
    {"name": "card", "category": "unsecured_debt", "amount": 50},
    {"name": "car loan", "category": "work", "amount": 200},
    {"name": "child support", "category": "court_ordered", "amount": 100},
]


def test_case41_triage_order():
    h = E.hardship(1000, BILLS)
    assert [b["name"] for b in h["funded"]] == ["rent", "electric", "groceries"]
    assert [(b["name"], b["pay"], b["short_by"]) for b in h["partial"]] == [("car loan", "50.00", "150.00")]
    assert [b["name"] for b in h["unfunded"]] == ["child support", "card"]
    assert h["shortfall"] == "300.00" and h["left_over"] == "0.00"
    cites = " ".join(w["cite"] for w in h["warnings"])
    assert "310.4(a)(5)" in cites and "justice.gov/ust" in cites
    assert "5525" not in cites


def test_case42_old_debt_warning():
    h = E.hardship(100, BILLS, [{"name": "old", "kind": "collections"}])
    text = " ".join(w["message"] + w["cite"] for w in h["warnings"])
    assert "42 Pa.C.S. 5525" in text and "en-1423" in text and "legal aid" in text


def test_case43_federal_student_loan_pointer():
    h = E.hardship(100, BILLS, [{"name": "fsl", "kind": "student_federal"}])
    msg = [w["message"] for w in h["warnings"] if "studentaid.gov" in w["message"]]
    assert msg and "does not compute" in msg[0]


def test_debt_kinds_map_to_tiers():
    assert E.debt_category({"kind": "mortgage"}) == "housing"
    assert E.debt_category({"kind": "auto", "needed_for_work": True}) == "work"
    assert E.debt_category({"kind": "auto"}) == "secured_debt"
    assert E.debt_category({"kind": "payday"}) == "unsecured_debt"
    assert E.debt_category({"kind": "personal", "secured": True}) == "secured_debt"


# ---------- tools, safety, data (cases 44 to 47) ----------

TOOLS = by_name(all_tools(["debts"]))


def test_registry_lists_debt_tools():
    assert {"debt_add", "debt_plan", "debt_compare", "card_minimum", "card_disclosure", "card_compare_offer",
            "debt_loan_apr", "debt_amortize", "debt_dti", "debt_hardship"} <= set(TOOLS)


def test_case44_bad_kind():
    out = TOOLS["debt_add"].call({"name": "x", "kind": "loan", "balance": 1, "apr": 1, "min_payment": 1}, {})
    assert "error" in out and "credit_card" in out["error"]


def test_case45_custom_order_missing():
    s = {}
    for d_ in (A, B):
        assert TOOLS["debt_add"].call(dict(d_), s)["ok"]
    out = TOOLS["debt_plan"].call({"method": "custom", "order": ["A"]}, s)
    assert "error" in out and "'B'" in out["error"]


def test_tools_end_to_end():
    s = {}
    for d_ in (A, B):
        TOOLS["debt_add"].call(dict(d_), s)
    c = TOOLS["debt_compare"].call({"extra": 50, "start_month": "2026-12"}, s)
    assert c["lowest_interest"] == ["avalanche"] and c["summary"]["avalanche"]["total_interest"] == "7.73"
    assert TOOLS["debt_plan"].call({"method": "avalanche", "extra": 50, "interest_method": "daily"}, s)["error"].startswith("interest_method daily")
    apr = TOOLS["debt_loan_apr"].call({"amount_financed": 5000, "payment": 230, "number_of_payments": 24, "frequency": "monthly",
                                       "loan_date": "1978-01-10", "first_payment_date": "1978-02-10", "disclosed_apr": 9.75}, s)
    assert apr["apr"] == "9.69" and apr["within_tolerance"] is True
    apr = TOOLS["debt_loan_apr"].call({"amount_financed": 1000, "payment": 1080, "number_of_payments": 1, "frequency": "single_payment",
                                       "loan_date": "1978-01-03", "first_payment_date": "1978-09-15"}, s)
    assert apr["apr"] == "11.45"
    m2 = TOOLS["card_disclosure"].call({"balance": 1000, "apr": 30, "min_percent": 1, "min_floor": 0}, s)
    assert m2["never_pays_off"] is True
    assert TOOLS["card_minimum"].call({"balance": 3000, "apr": 24, "min_percent": 1, "min_floor": 25, "plus_interest": True}, s)["minimum_payment"] == "90.00"
    am = TOOLS["debt_amortize"].call({"principal": 1000, "apr": 12, "months": 12}, s)
    assert am["payment"] == "88.85" and am["last_row"]["balance"] == "0.00"
    assert TOOLS["debt_dti"].call({"gross_monthly_income": 6000, "monthly_debt_payments": [1500, 100, 400]}, s)["dti_percent"] == "33.3"
    h = TOOLS["debt_hardship"].call({"money_available": 1000, "bills": BILLS}, s)
    assert h["shortfall"] == "300.00"
    assert "error" in TOOLS["debt_hardship"].call({"money_available": 1000, "bills": [{"name": "x", "category": "fun", "amount": 1}]}, s)
    assert "error" in TOOLS["debt_add"].call({"name": "y", "kind": "medical", "balance": "$5", "apr": 0, "min_payment": 5}, s)


def test_case46_no_action_tools():
    for name, tool in TOOLS.items():
        assert name.startswith(("debt_", "card_"))
        for bad in ("pay", "submit", "send", "contact", "file"):
            assert bad not in name, name
        assert len(tool.description.split()) < 15, name


def test_case47_every_table_cited():
    sources = RULES["sources"]
    for sid, s in sources.items():
        assert s.get("title") and s.get("url"), sid
    cited = 0

    def walk(node, path):
        nonlocal cited
        if not isinstance(node, dict):
            return
        if "src" in node:
            assert node["src"] in sources, path
            assert node.get("at"), path
            cited += 1
        for k, v in node.items():
            walk(v, f"{path}.{k}")
    for k, v in RULES.items():
        if k in ("sources", "meta"):
            continue
        walk(v, k)
        if k not in ("interest", "methods", "warnings"):
            assert "src" in v, k
    for group in ("interest", "methods", "warnings"):
        for k, v in RULES[group].items():
            assert "src" in v and "at" in v, f"{group}.{k}"
    assert cited >= 13


def test_no_dashes_in_skill_files():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    files = list((root / "src/erastus/finance/debts").rglob("*.*")) + list((root / "src/erastus/finance/accounts").rglob("*.*"))
    files += [root / "docs/SPEC-debts.md", Path(__file__)]
    for p in files:
        if p.suffix in (".py", ".md", ".toml"):
            t = p.read_text()
            assert chr(0x2014) not in t and chr(0x2013) not in t, p
