"""docs/SPEC-income.md section 3, cases 1 to 16, with exact expected values."""

import copy

import pytest

from erastus.core.registry import all_tools, by_name
from erastus.finance.income import engine as E
from erastus.finance.income import tools as T

TOOLS = by_name(T.TOOLS)


def call(session, tool, **args):
    return TOOLS[tool].call(args, session)


def levels(r, needle):
    return [f["level"] for f in r["flags"] if needle in f["message"]]


def test_case1_hourly_full_time():
    r = call({}, "income_hourly_to_yearly", hourly_rate=15, hours_per_week=40)
    assert r["annual"] == "31200.00"
    assert r["per_paycheck"] == {"weekly": "600.00", "biweekly": "1200.00", "semimonthly": "1300.00", "monthly": "2600.00"}
    assert "before taxes" in r["note"]


def test_case2_hourly_part_time():
    r = call({}, "income_hourly_to_yearly", hourly_rate=12.5, hours_per_week=25)
    assert r["annual"] == "16250.00"
    assert r["per_paycheck"] == {"weekly": "312.50", "biweekly": "625.00", "semimonthly": "677.08", "monthly": "1354.17"}


def test_case3_salary():
    r = call({}, "income_salary_to_hourly", salary=45000, hours_per_week=40)
    assert r["hourly"] == "21.63"
    assert r["per_paycheck"] == {"weekly": "865.38", "biweekly": "1730.77", "semimonthly": "1875.00", "monthly": "3750.00"}


@pytest.mark.parametrize("tool,args", [
    ("income_hourly_to_yearly", {"hourly_rate": 15, "hours_per_week": 0}),
    ("income_hourly_to_yearly", {"hourly_rate": 15, "hours_per_week": 200}),
    ("income_hourly_to_yearly", {"hourly_rate": "15", "hours_per_week": 40}),
    ("income_salary_to_hourly", {"salary": -1, "hours_per_week": 40}),
    ("income_salary_to_hourly", {"salary": 30000}),
])
def test_case4_bad_pay_input(tool, args):
    assert "error" in call({}, tool, **args)


def two_offers():
    s = {}
    call(s, "income_add_offer", name="Current", pay_type="hourly", pay=15, hours_per_week=40, benefits_per_year=2000, commute_per_year=1200)
    call(s, "income_add_offer", name="New", pay_type="salary", pay=36000, hours_per_week=45, benefits_per_year=500, commute_per_year=2600)
    return s


def test_case5_compare_offers():
    r = call(two_offers(), "income_compare_offers")
    cur, new = r["offers"]
    assert (cur["yearly_pay"], cur["net_yearly"], cur["net_per_hour_worked"], cur["difference_vs_first"]) == ("31200.00", "32000.00", "15.38", "0.00")
    assert (new["yearly_pay"], new["net_yearly"], new["net_per_hour_worked"], new["difference_vs_first"]) == ("36000.00", "33900.00", "14.49", "1900.00")
    assert r["highest_net_yearly"] == "New" and r["baseline"] == "Current"
    assert "not advice" in r["note"]


def test_case6_one_offer_and_replace():
    s = {}
    call(s, "income_add_offer", name="Current", pay_type="hourly", pay=15, hours_per_week=40)
    assert "need at least 2" in call(s, "income_compare_offers")["error"]
    s = two_offers()
    assert call(s, "income_add_offer", name="current", pay_type="hourly", pay=16, hours_per_week=40)["offers"] == 2
    r = call(s, "income_compare_offers")
    assert r["offers"][0]["yearly_pay"] == "33280.00"


@pytest.mark.parametrize("args", [
    {"name": "X", "pay_type": "daily", "pay": 10, "hours_per_week": 40},
    {"name": "X", "pay_type": "hourly", "pay": 0, "hours_per_week": 40},
    {"name": "X", "pay_type": "hourly", "pay": 10, "hours_per_week": 40, "commute_per_year": -5},
])
def test_case6_bad_offer(args):
    s = {}
    assert "error" in call(s, "income_add_offer", **args)
    assert s.get("income", {"offers": []})["offers"] == []


def change(r):
    return r["change"], (r["marginal_total"], r["marginal_percent"], r["set_aside_percent"], r["set_aside_dollars"])


CASE7 = {"federal_income_tax": 444, "self_employment_tax": 707, "refundable_credits_lost": 0, "social_security_medicare_withheld": 0,
         "pa_tax": 154, "local_eit": 83, "local_services_tax": 0}


def test_case7_single_side_business():
    r = call({}, "income_side_setaside", extra_income=5000, filing_status="single", age=35, wages=30000)
    assert change(r) == (CASE7, (1388, 27.8, 28, 1400))
    fed = [f for f in r["flags"] if "Form 1040-ES" in f["message"]][0]
    assert fed["level"] == "review"
    assert "https://www.irs.gov/businesses/small-businesses-self-employed/estimated-taxes" in fed["cite"]
    assert "https://www.irs.gov/forms-pubs/about-form-1040-es" in fed["cite"]
    assert levels(r, "Pennsylvania requires estimated payments") == ["info"]
    assert r["flags"][0]["level"] == "info" and "2025" in r["flags"][0]["message"]


def test_case8_single_extra_wages():
    r = call({}, "income_side_setaside", extra_income=5000, kind="wages", filing_status="single", age=35, wages=30000)
    c, totals = change(r)
    assert (c["federal_income_tax"], c["self_employment_tax"], c["social_security_medicare_withheld"], c["pa_tax"], c["local_eit"]) == (600, 0, 383, 154, 83)
    assert totals == (1220, 24.4, 25, 1250)
    assert levels(r, "qualified overtime") == ["review"]


def test_case9_hoh_credits_rise():
    r = call({}, "income_side_setaside", extra_income=3000, filing_status="hoh", age=32, wages=22000, children_under_17=2)
    c, totals = change(r)
    assert (c["federal_income_tax"], c["self_employment_tax"], c["refundable_credits_lost"], c["pa_tax"], c["local_eit"]) == (0, 424, -118, 30, 50)
    assert totals == (386, 12.9, 13, 390)  # PA: WPTC falls from 715 to 685 as the EIC falls from 7152 to 6852
    assert levels(r, "Working Pennsylvanians") == ["review"]


def test_case10_mfj_credits_phase_out():
    r = call({}, "income_side_setaside", extra_income=12000, filing_status="mfj", age=40, spouse_age=38, wages=45000, children_under_17=1)
    c, totals = change(r)
    assert (c["federal_income_tax"], c["self_employment_tax"], c["refundable_credits_lost"], c["pa_tax"], c["local_eit"]) == (43, 1695, 2629, 546, 198)  # PA: WPTC falls from 200 to 22 as the EIC falls from 2002 to 220
    assert totals == (5111, 42.6, 43, 5160)
    assert levels(r, "Pennsylvania requires estimated payments") == ["review"]


def test_case11_no_tax_facts():
    r = call({}, "income_side_setaside", extra_income=5000, use_tax_facts=True)
    assert "taxes skill" in r["error"]


def test_case12_uses_tax_facts():
    facts = E.simple_facts("single", 35, 30000)
    s = {"tax_facts": copy.deepcopy(facts)}
    r = call(s, "income_side_setaside", extra_income=5000, use_tax_facts=True)
    assert change(r) == (CASE7, (1388, 27.8, 28, 1400))
    assert s["tax_facts"] == facts


@pytest.mark.parametrize("args,needle", [
    ({"extra_income": 0, "filing_status": "single", "age": 35}, "more than 0"),
    ({"extra_income": 0.2, "filing_status": "single", "age": 35}, "at least 1 dollar"),
    ({"extra_income": 100, "kind": "crypto", "filing_status": "single", "age": 35}, "kind must be"),
    ({"extra_income": 100, "filing_status": "mfj", "age": 35}, "spouse_age"),
    ({"extra_income": 100, "age": 35}, "filing_status"),
    ({"extra_income": 100, "filing_status": "single"}, "age is required"),
])
def test_case13_bad_setaside(args, needle):
    assert needle in call({}, "income_side_setaside", **args)["error"]


def test_case14_pointers():
    r = call({}, "income_benefit_pointers", topic="tax_credits")
    assert [p["id"] for p in r["pointers"]] == ["eitc_assistant", "pa_wptc"]
    assert "Only the agency" in r["say"]
    every = call({}, "income_benefit_pointers")["pointers"]
    assert len(every) == 10 and all(p["url"].startswith("https://") and p["title"] and p["what"] and p["runs_it"] for p in every)
    assert {p["id"] for p in every} >= {"eitc_assistant", "pa_compass", "benefit_finder", "pa_211"}
    assert "topic must be one of" in call({}, "income_benefit_pointers", topic="cars")["error"]


def test_case14_no_qualify_claims():
    for p in E.pointers():
        assert "you qualify" not in p["what"].lower() and "eligible" not in p["what"].lower()


def test_case15_checklists():
    r = call({}, "income_help_checklist", topic="withholding")
    assert len(r["steps"]) == 3 and "https://www.irs.gov/individuals/tax-withholding-estimator" in r["steps"][1]
    for topic in E.TOPICS:
        assert len(call({}, "income_help_checklist", topic=topic)["steps"]) >= 3
    assert "error" in call({}, "income_help_checklist", topic="luck")


def test_case16_tool_names():
    for t in T.TOOLS:
        assert t.name.startswith("income_")
        assert len(t.description.split()) < 15
        for bad in ("apply", "submit", "file", "send"):
            assert bad not in t.name.split("_")


def test_registry_loads_income():
    names = {t.name for t in all_tools(["income"])}
    assert {"income_side_setaside", "income_compare_offers"} <= names
