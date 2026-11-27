"""docs/SPEC-budgeting.md section 3, cases 1 to 18, with exact expected values."""

import json
import os
import stat

import pytest

from assist.core.registry import all_tools, by_name
from assist.finance.budgeting import engine as E
from assist.finance.budgeting import tools as T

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
    monkeypatch.setenv("ASSIST_HOME", str(tmp_path))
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
    monkeypatch.setenv("ASSIST_HOME", str(tmp_path))
    call(budget_a(), "budget_save")
    assert (tmp_path / "budgets" / "budget.json").is_file()


def test_case17_bad_names(tmp_path, monkeypatch):
    monkeypatch.setenv("ASSIST_HOME", str(tmp_path))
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
