"""docs/SPEC-budgeting.md section 3, cases 1 to 29, with exact expected values."""

import json
import math
import os
import random
import stat
from datetime import date, timedelta
from fractions import Fraction

import pytest

from erastus.core.registry import all_tools, by_name
from erastus.finance.budgeting import engine as E
from erastus.finance.budgeting import tools as T

TOOLS = by_name(T.TOOLS)
AS_OF = "2026-01-15"


def call(session, tool, **args):
    return TOOLS[tool].call(args, session)


def budget_a():
    s = {}
    call(s, "budget_add_income", name="Job", amount=600, frequency="weekly")
    call(s, "budget_add_income", name="Side work", amount=250, frequency="biweekly")
    for name, amount, freq, cat in [
        ("Rent", 950, "monthly", "needs"), ("Groceries", 100, "weekly", "needs"),
        ("Phone", 45, "monthly", "needs"), ("Car insurance", 270, "quarterly", "needs"),
        ("Car registration", 39, "annual", "needs"), ("Streaming", 15.99, "monthly", "wants"),
        ("Eating out", 120, "monthly", "wants"), ("Card payment", 150, "monthly", "debt"),
        ("Savings transfer", 200, "monthly", "savings"),
    ]:
        assert call(s, "budget_add_expense", name=name, amount=amount, frequency=freq, category=cat)["ok"]
    return s


def add_goals(s):
    call(s, "goal_add", name="Car repair", target=1000, target_date="2026-07-15", saved=100, priority=1, as_of=AS_OF)
    call(s, "goal_add", name="Christmas", target=600, target_date="2026-12-01", priority=2, as_of=AS_OF)
    call(s, "goal_add", name="Laptop", target=900, target_date="2026-10-15", priority=2, as_of=AS_OF)
    return s


def test_case1_frequencies():
    got = {f: E.monthly_cents(100, f) for f in E.FREQUENCIES}
    assert got == {"weekly": 43333, "biweekly": 21667, "semimonthly": 20000, "monthly": 10000, "quarterly": 3333, "annual": 833}
    assert E.monthly_cents(1000, "annual") == 8333


def test_case2_summary():
    r = call(budget_a(), "budget_summary")
    assert {k: r[k] for k in ("income", "needs", "wants", "savings", "debt", "outflow", "left_to_assign")} == {
        "income": "3141.67", "needs": "1521.58", "wants": "135.99", "savings": "200.00",
        "debt": "150.00", "outflow": "2007.57", "left_to_assign": "1134.10"}
    assert r["flags"] == []
    monthly = {i["name"]: i["monthly"] for i in r["items"]}
    assert monthly["Job"] == "2600.00" and monthly["Side work"] == "541.67"


def test_case3_sinking_funds():
    r = call(budget_a(), "budget_summary")
    assert [(x["name"], x["amount"], x["set_aside_monthly"]) for x in r["sinking_funds"]] == [
        ("Car insurance", "270.00", "90.00"), ("Car registration", "39.00", "3.25")]


def test_case4_rule_50_30_20():
    r = call(budget_a(), "budget_rule_of_thumb")
    assert r["shares"] == {"needs": 48.4, "wants": 4.3, "savings_and_debt": 11.1, "unassigned": 36.1}
    assert r["targets"] == {"needs": "1570.84", "wants": "942.50", "savings_and_debt": "628.33"}
    assert r["rule_of_thumb"] is True
    for word in ("rule of thumb", "Elizabeth Warren", "Amelia Warren Tyagi", "2005"):
        assert word in r["label"]


def test_case4_needs_income():
    assert "error" in call({}, "budget_rule_of_thumb")


def test_case5_emergency_fund():
    r = call(budget_a(), "budget_emergency_fund", saved=300)
    assert r["essential_monthly"] == "1671.58"
    assert r["targets"] == {"starter": "500.00", "one_month": "1671.58", "three_months": "5014.74", "six_months": "10029.48"}
    assert r["gaps"] == {"starter": "200.00", "one_month": "1371.58", "three_months": "4714.74", "six_months": "9729.48"}
    assert r["cite"] == "https://www.consumerfinance.gov/an-essential-guide-to-building-an-emergency-fund/"
    assert "rule of thumb" in r["label"]


def test_case5_essential_override():
    s = budget_a()
    call(s, "budget_add_expense", name="Gym", amount=30, frequency="monthly", category="wants", essential=True)
    assert call(s, "budget_emergency_fund")["essential_monthly"] == "1701.58"


def test_case6_spending_check():
    r = call(budget_a(), "budget_check_spending", needs=1600, wants=200, savings=150, debt=150)
    assert [(x["category"], x["difference"]) for x in r["overruns"]] == [("needs", "78.42"), ("wants", "64.01")]
    assert [(x["category"], x["difference"]) for x in r["short"]] == [("savings", "-50.00")]
    assert (r["planned"], r["actual"], r["difference"]) == ("2007.57", "2100.00", "92.43")


def test_case6_partial_categories():
    r = call(budget_a(), "budget_check_spending", wants=100)
    assert [x["category"] for x in r["rows"]] == ["wants"]
    assert r["overruns"] == [] and r["planned"] == "135.99"


def test_case7_goal_plan_covered():
    r = call(add_goals(budget_a()), "goal_plan", as_of=AS_OF)
    rows = [(g["name"], g["months_left"], g["monthly_needed"], g["allocated"]) for g in r["goals"]]
    assert rows == [("Car repair", 6, "150.00", "150.00"), ("Laptop", 9, "100.00", "100.00"), ("Christmas", 10, "60.00", "60.00")]
    assert r["covers_all"] is True and r["unassigned_after_goals"] == "824.10" and r["total_needed"] == "310.00"


def test_case8_goal_plan_short():
    s = {}
    call(s, "budget_add_income", name="Pay", amount=900, frequency="monthly")
    call(s, "budget_add_expense", name="Rent", amount=700, frequency="monthly", category="needs")
    r = call(add_goals(s), "goal_plan", as_of=AS_OF)
    assert r["available"] == "200.00"
    rows = [(g["name"], g["allocated"], g["short"], g["covered"]) for g in r["goals"]]
    assert rows == [("Car repair", "150.00", "0.00", True), ("Laptop", "50.00", "50.00", False), ("Christmas", "0.00", "60.00", False)]
    assert r["covers_all"] is False and r["unassigned_after_goals"] == "0.00"


def test_case9_negative_left_to_assign():
    s = {}
    call(s, "budget_add_income", name="Pay", amount=1000, frequency="monthly")
    call(s, "budget_add_expense", name="Rent", amount=1200, frequency="monthly", category="needs")
    r = call(s, "budget_summary")
    assert r["left_to_assign"] == "-200.00"
    assert len(r["flags"]) == 1 and r["flags"][0]["level"] == "review" and "200.00 more than income" in r["flags"][0]["message"]


def test_case9_negative_goal_plan_has_nothing():
    s = {}
    call(s, "budget_add_income", name="Pay", amount=1000, frequency="monthly")
    call(s, "budget_add_expense", name="Rent", amount=1200, frequency="monthly", category="needs")
    r = call(add_goals(s), "goal_plan", as_of=AS_OF)
    assert r["available"] == "0.00" and all(g["allocated"] == "0.00" for g in r["goals"])


def test_case10_progress_behind():
    s = add_goals(budget_a())
    r = call(s, "goal_progress", name="car repair", contribution=300, as_of="2026-04-15")
    assert (r["saved"], r["percent_done"], r["expected_by_now"], r["status"], r["monthly_needed"]) == (
        "400.00", 40.0, "550.00", "behind", "200.00")


def test_case11_progress_on_track():
    s = add_goals(budget_a())
    r = call(s, "goal_progress", name="Car repair", contribution=450, as_of="2026-04-15")
    assert (r["saved"], r["percent_done"], r["status"]) == ("550.00", 55.0, "on_track")


def test_case12_progress_reached():
    s = add_goals(budget_a())
    r = call(s, "goal_progress", name="Car repair", contribution=900, as_of="2026-04-15")
    assert (r["saved"], r["percent_done"], r["status"], r["monthly_needed"]) == ("1000.00", 100.0, "reached", "0.00")


def test_case13_due_now():
    s = {}
    r = call(s, "goal_add", name="Late", target=1000, target_date="2026-01-10", as_of=AS_OF)
    assert r["months_left"] == 0 and r["monthly_needed"] == "1000.00"
    assert len(r["flags"]) == 1 and r["flags"][0]["level"] == "review"


def test_case14_round_up():
    r = call({}, "goal_add", name="Fund", target=1000, target_date="2026-04-15", as_of=AS_OF)
    assert r["months_left"] == 3 and r["monthly_needed"] == "333.34"


@pytest.mark.parametrize("tool,args,needle", [
    ("budget_add_income", {"name": "X", "amount": 5, "frequency": "daily"}, "frequency must be one of"),
    ("budget_add_income", {"name": "X", "amount": -5, "frequency": "monthly"}, "0 or more"),
    ("budget_add_income", {"name": "X", "amount": "5", "frequency": "monthly"}, "must be a number"),
    ("budget_add_expense", {"name": "X", "amount": 5, "frequency": "monthly", "category": "fun"}, "category must be one of"),
    ("budget_add_expense", {"name": "rent", "amount": 5, "frequency": "monthly", "category": "needs"}, "already used"),
    ("goal_progress", {"name": "Car repair", "contribution": 0}, "more than 0"),
    ("goal_progress", {"name": "Boat", "contribution": 5}, "no goal named"),
    ("goal_add", {"name": "Y", "target": 100, "target_date": "soon"}, "YYYY-MM-DD"),
    ("goal_add", {"name": "Y", "target": 100, "target_date": "2027-01-01", "priority": 0}, "priority"),
    ("budget_check_spending", {}, "at least one"),
    ("budget_remove_item", {"name": "Boat"}, "no item named"),
])
def test_case15_bad_calls(tool, args, needle):
    s = add_goals(budget_a())
    before = json.dumps(s, sort_keys=True)
    r = call(s, tool, **args)
    assert needle in r["error"]
    assert json.dumps(s, sort_keys=True) == before


def test_case15_unknown_argument():
    assert "unknown argument" in call({}, "budget_add_income", name="X", amount=1, frequency="monthly", cents=5)["error"]


def test_case15_remove_item():
    s = budget_a()
    assert call(s, "budget_remove_item", name="streaming")["removed"] == "Streaming"
    assert call(s, "budget_summary")["wants"] == "120.00"


def test_case16_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setenv("ERASTUS_HOME", str(tmp_path))
    s = add_goals(budget_a())
    r = call(s, "budget_save", name="home")
    path = tmp_path / "budgets" / "home.json"
    assert r["path"] == str(path) and path.is_file()
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700
    fresh = {}
    assert call(fresh, "budget_load", name="home")["counts"] == {"income": 2, "expenses": 9, "goals": 3}
    assert call(fresh, "budget_summary") == call(s, "budget_summary")
    assert call(fresh, "goal_plan", as_of=AS_OF) == call(s, "goal_plan", as_of=AS_OF)


def test_case16_default_name(tmp_path, monkeypatch):
    monkeypatch.setenv("ERASTUS_HOME", str(tmp_path))
    call(budget_a(), "budget_save")
    assert (tmp_path / "budgets" / "budget.json").is_file()


def test_case17_bad_names(tmp_path, monkeypatch):
    monkeypatch.setenv("ERASTUS_HOME", str(tmp_path))
    assert "error" in call(budget_a(), "budget_save", name="../x")
    assert "error" in call({}, "budget_load", name="missing")
    assert not (tmp_path / "x.json").exists()
    assert list(tmp_path.rglob("*.json")) == []


def test_case18_no_money_moving_tool():
    for t in T.TOOLS:
        for bad in ("pay", "transfer", "send", "submit", "move"):
            assert bad not in t.name.split("_")
        assert t.name.startswith(("budget_", "goal_"))
        assert len(t.description.split()) < 15


def test_registry_loads_budgeting():
    names = {t.name for t in all_tools(["budgeting"])}
    assert {"budget_summary", "goal_plan", "goal_progress"} <= names


# Cash flow, cases 19 to 29.


def budget_c(**job):
    s = {}
    call(s, "budget_add_income", name="Job", amount=1000, frequency="biweekly", next_date="2026-01-09")
    call(s, "budget_add_expense", name="Rent", amount=1200, frequency="monthly", category="needs", next_date="2026-01-01")
    call(s, "budget_add_expense", name="Groceries", amount=100, frequency="weekly", category="needs", next_date="2026-01-03")
    return s


def flow(s, **args):
    return call(s, "budget_cash_flow", **({"start": "2026-01-01", "months": 1} | args))


def test_case19_budget_c():
    r = flow(budget_c(), start_balance=100)
    assert (r["total_in"], r["total_out"], r["end_balance"]) == ("2000.00", "1700.00", "400.00")
    assert r["lowest"] == {"balance": "-1200.00", "date": "2026-01-03"}
    assert (r["first_short"], r["short_days"], r["cushion_needed"], r["works"], r["events"]) == (
        "2026-01-01", 23, "1200.00", False, 8)
    assert r["periods"] == [{"from": "2026-01-01", "to": "2026-01-31", "in": "2000.00", "out": "1700.00",
                             "end_balance": "400.00", "low": "-1200.00"}]
    assert r["assumed"] == [] and len(r["flags"]) == 1
    msg = r["flags"][0]["message"]
    assert r["flags"][0]["level"] == "review" and "-1200.00" in msg and "2026-01-03" in msg and "1200.00 more" in msg


def test_case20_cushion_works():
    r = flow(budget_c(), start_balance=1300)
    assert r["lowest"]["balance"] == "0.00" and r["first_short"] is None and r["works"] is True
    assert r["short_days"] == 0 and r["cushion_needed"] == "0.00" and r["flags"] == []


def test_case21_pay_cut():
    r = flow(budget_c(), start_balance=100, income_change_pct=-10)
    assert r["total_in"] == "1800.00" and r["end_balance"] == "200.00"


def test_case22_one_time():
    one = [{"name": "Car repair", "amount": 300, "date": "2026-01-20", "kind": "expense"}]
    r = flow(budget_c(), start_balance=100, one_time=one)
    assert r["end_balance"] == "100.00" and r["lowest"]["balance"] == "-1200.00" and r["events"] == 9


def test_case23_undated_worst_case():
    s = {}
    call(s, "budget_add_income", name="Pay", amount=2000, frequency="monthly")
    call(s, "budget_add_expense", name="Rent", amount=1500, frequency="monthly", category="needs")
    start = date(2026, 3, 1)
    assert E.worst_anchor("expense", "monthly", start) == date(2026, 3, 1)
    assert E.worst_anchor("income", "monthly", start) == date(2026, 3, 31)
    r = call(s, "budget_cash_flow", start_balance=0, start="2026-03-01", months=1)
    assert r["lowest"] == {"balance": "-1500.00", "date": "2026-03-01"}
    assert (r["short_days"], r["end_balance"], r["assumed"]) == (31, "500.00", ["Pay", "Rent"])
    assert r["flags"][0]["level"] == "review" and "next_date" in r["flags"][0]["message"]


def test_case24_monthly_end_of_month():
    got = E.event_dates(date(2026, 1, 31), "monthly", date(2026, 1, 1), E.add_months(date(2026, 1, 1), 4))
    assert got == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31), date(2026, 4, 30)]


def test_case25_semimonthly():
    start, end = date(2026, 1, 1), date(2026, 3, 1)
    assert E.event_dates(date(2026, 1, 15), "semimonthly", start, end) == [
        date(2026, 1, 15), date(2026, 1, 30), date(2026, 2, 15), date(2026, 2, 28)]
    assert E.event_dates(date(2026, 1, 31), "semimonthly", start, end) == [
        date(2026, 1, 31), date(2026, 2, 16), date(2026, 2, 28)]


def test_case26_quarterly_and_annual():
    start, end = date(2026, 1, 1), date(2027, 1, 1)
    assert E.event_dates(date(2026, 2, 15), "quarterly", start, end) == [
        date(2026, 2, 15), date(2026, 5, 15), date(2026, 8, 15), date(2026, 11, 15)]
    assert E.event_dates(date(2025, 6, 1), "annual", start, end) == [date(2026, 6, 1)]


def test_case27_weekly_and_biweekly_counts():
    start, end = date(2026, 1, 1), date(2027, 1, 1)
    assert len(E.event_dates(start, "weekly", start, end)) == 53
    assert len(E.event_dates(start, "biweekly", start, end)) == 27


@pytest.mark.parametrize("args,needle", [
    ({"months": 0}, "months must be a whole number 1 to 24"),
    ({"months": 25}, "months must be a whole number 1 to 24"),
    ({"one_time": [{"name": "Gift", "amount": 50, "date": "2026-02-01", "kind": "income"}]}, "date must be from 2026-01-01 to 2026-01-31"),
    ({"one_time": [{"name": "Gift", "amount": 50, "date": "2026-01-10", "kind": "gift"}]}, "kind must be income or expense"),
    ({"income_change_pct": 150}, "income_change_pct must be -100 to 100"),
    ({"start": "soon"}, "start must be a date YYYY-MM-DD"),
    ({"buffer": -1}, "0 or more"),
])
def test_case28_bad_cash_flow(args, needle):
    s = budget_c()
    before = json.dumps(s, sort_keys=True)
    assert needle in flow(s, start_balance=100, **args)["error"]
    assert json.dumps(s, sort_keys=True) == before


def test_case28_bad_next_date():
    s = budget_c()
    before = json.dumps(s, sort_keys=True)
    r = call(s, "budget_add_income", name="Bonus", amount=5, frequency="annual", next_date="soon")
    assert "next_date must be a date YYYY-MM-DD" in r["error"] and json.dumps(s, sort_keys=True) == before
    call(s, "budget_add_expense", name="Old bill", amount=5, frequency="annual", category="needs", next_date="2024-01-01")
    r = flow(s, start_balance=100)
    assert "next_date for Old bill must be from 2024-12-31 to 2026-01-31" in r["error"]
    s = budget_c()
    call(s, "budget_add_expense", name="Later", amount=5, frequency="annual", category="needs", next_date="2026-02-01")
    assert "next_date for Later" in flow(s, start_balance=100)["error"]


def test_cash_flow_needs_items_and_defaults_to_today():
    assert "add income and expenses first" in call({}, "budget_cash_flow", start_balance=0)["error"]
    r = call(budget_c(), "budget_cash_flow", start_balance=0)
    assert r["window"]["from"] == date.today().isoformat() and len(r["periods"]) == 12


def test_case23_conservation_raises_on_a_bug(monkeypatch):
    real = E.event_dates
    monkeypatch.setattr(E, "event_dates", lambda a, f, s, e: real(a, f, s, e) + [e])
    with pytest.raises(AssertionError):
        E.cash_flow(budget_c()["budget"], 100, date(2026, 1, 1), 1)


# Case 29: an independent oracle written from rules 17 to 24. It walks the calendar one day at a
# time and asks of every item whether it falls due that day; it never builds event lists.

def _last_day(y, m):
    return ((date(y, m, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)).day


def _shift(d, k, day):
    n = d.year * 12 + d.month - 1 + k
    y, m = n // 12, n % 12 + 1
    return date(y, m, min(day, _last_day(y, m)))


STEP = {"monthly": 1, "quarterly": 3, "annual": 12}


def _due(a, freq, d, ld):
    if d < a:
        return False
    if freq == "weekly":
        return (d - a).days % 7 == 0
    if freq == "biweekly":
        return (d - a).days % 14 == 0
    if freq == "semimonthly":
        lo = a.day - 15 if a.day > 15 else a.day
        return d.day in (min(lo, ld), min(lo + 15, ld))
    gap = (d.year - a.year) * 12 + d.month - a.month
    return gap % STEP[freq] == 0 and d.day == min(a.day, ld)


def _oracle(items, start_c, start, months, buffer_c, pct, one_time):
    """items: (kind, cents, freq, anchor or None). one_time: (kind, cents, date)."""
    bounds = [_shift(start, k, start.day) for k in range(months + 1)]
    anchors, assumed = [], []
    for kind, c, freq, a, name in items:
        if a is None:
            assumed.append(name)
            if kind == "expense":
                a = start
            elif freq in ("weekly", "biweekly", "semimonthly"):
                a = start + timedelta(days={"weekly": 6, "biweekly": 13, "semimonthly": 14}[freq])
            else:
                a = _shift(start, STEP[freq], start.day) - timedelta(days=1)
        if kind == "income":
            x = Fraction(c) * (100 + Fraction(str(pct))) / 100
            c = math.floor(x + Fraction(1, 2))
        anchors.append((kind, c, freq, a))
    bal, d, k = start_c, start, 0
    low = low_date = first_short = None
    short = events = t_in = t_out = 0
    periods = [{"from": b, "in": 0, "out": 0, "low": None} for b in bounds[:-1]]
    while d < bounds[-1]:
        if d == bounds[k + 1]:
            k += 1
        ld = _last_day(d.year, d.month)
        day_in = day_out = 0
        for kind, c, freq, a in anchors:
            if _due(a, freq, d, ld):
                events += 1
                if kind == "income":
                    day_in += c
                else:
                    day_out += c
        for kind, c, when in one_time:
            if when == d:
                events += 1
                if kind == "income":
                    day_in += c
                else:
                    day_out += c
        bal -= day_out
        if low is None or bal < low:
            low, low_date = bal, d
        if bal < buffer_c:
            short += 1
            first_short = first_short or d
        p = periods[k]
        p["low"] = bal if p["low"] is None else min(p["low"], bal)
        bal += day_in
        p["in"] += day_in
        p["out"] += day_out
        p["end"] = bal
        t_in += day_in
        t_out += day_out
        d += timedelta(days=1)
    m = E.money
    return {
        "start_balance": m(start_c), "end_balance": m(bal), "total_in": m(t_in), "total_out": m(t_out),
        "lowest": {"balance": m(low), "date": low_date.isoformat()},
        "first_short": first_short.isoformat() if first_short else None, "short_days": short,
        "cushion_needed": m(max(buffer_c - low, 0)), "works": first_short is None, "events": events,
        "assumed": assumed,
        "periods": [{"from": p["from"].isoformat(), "to": (bounds[i + 1] - timedelta(days=1)).isoformat(),
                     "in": m(p["in"]), "out": m(p["out"]), "end_balance": m(p["end"]), "low": m(p["low"])}
                    for i, p in enumerate(periods)],
    }


def _random_case(rng):
    start = rng.choice([date(2026, 1, 31), date(2028, 2, 29), date(2026, 1, 1), date(2027, 12, 31), date(2026, 8, 30)]
                       + [date(2025, 1, 1) + timedelta(days=rng.randrange(4 * 365)) for _ in range(5)])
    months = rng.randint(1, 24)
    end = _shift(start, months, start.day)
    lo = start - timedelta(days=366)

    def when(a, b):
        d = a + timedelta(days=rng.randrange((b - a).days))
        if rng.random() < 0.35:
            d = d.replace(day=min(rng.choice((29, 30, 31)), _last_day(d.year, d.month)))
        return d if a <= d < b else a

    budget, items = {"income": [], "expenses": [], "goals": []}, []
    for kind, n, top in (("income", rng.randint(1, 6), 400000), ("expense", rng.randint(1, 12), 200000)):
        for j in range(n):
            c, freq = rng.randrange(top), rng.choice(list(E.FREQUENCIES))
            a = when(lo, end) if rng.random() < 0.6 else None
            item = {"name": f"{kind}{j}", "amount": c / 100 if rng.random() < 0.7 else str(c / 100), "frequency": freq}
            if a:
                item["next_date"] = a.isoformat()
            if kind == "income":
                budget["income"].append(item)
            else:
                budget["expenses"].append(item | {"category": rng.choice(E.CATEGORIES)})
            items.append((kind, c, freq, a, item["name"]))
    one = [(rng.choice(("income", "expense")), rng.randrange(300000), when(start, end)) for _ in range(rng.randint(0, 3))]
    pct = rng.choice([0, 0, rng.randint(-100, 100), round(rng.uniform(-100, 100), 1), -100, 100])
    start_c, buffer_c = rng.randrange(-200000, 800000), rng.choice([0, 0, rng.randrange(100000)])
    return budget, items, start_c, start, months, buffer_c, pct, one


def test_case29_engine_matches_day_loop_oracle():
    rng = random.Random(20261127)
    for _ in range(2000):
        budget, items, start_c, start, months, buffer_c, pct, one = _random_case(rng)
        events = [{"name": f"once{i}", "amount": c / 100, "date": d, "kind": k} for i, (k, c, d) in enumerate(one)]
        got = E.cash_flow(budget, start_c / 100, start, months, buffer_c / 100, pct, events)
        want = _oracle(items, start_c, start, months, buffer_c, pct, one)
        assert {k: got[k] for k in want} == want, (start, months, pct)
        total = E.cents(got["start_balance"]) + E.cents(got["total_in"]) - E.cents(got["total_out"])
        assert total == E.cents(got["end_balance"])
        opening = E.cents(got["start_balance"])
        for p in got["periods"]:
            opening += E.cents(p["in"]) - E.cents(p["out"])
            assert opening == E.cents(p["end_balance"])
        assert got["works"] == (got["cushion_needed"] == "0.00")
        bumped = (start_c + E.cents(got["cushion_needed"])) / 100
        assert E.cash_flow(budget, bumped, start, months, buffer_c / 100, pct, events)["works"] is True
