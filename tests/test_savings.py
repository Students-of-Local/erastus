"""docs/SPEC-savings.md section 4, cases 1 to 23, with hand-checked values."""

from decimal import Decimal

import pytest

from erastus.core.registry import by_name
from erastus.finance.savings import engine as E
from erastus.finance.savings import tools as T

TOOLS = by_name(T.TOOLS)


def call(name, args=None, session=None):
    return TOOLS[name].call(args or {}, session if session is not None else {})


@pytest.mark.parametrize("start,monthly,years,rate,expected", [
    (0, 100, 1, 12, "1268.25"),     # 100 x (1.01^12 - 1) / 0.01 = 1268.2503
    (1000, 0, 1, 12, "1126.83"),    # 1000 x 1.01^12 = 1126.8250
    (1000, 100, 1, 12, "2395.08"),  # 1126.8250 + 1268.2503 = 2395.0753
    (500, 50, 10, 0, "6500.00"),    # 500 + 50 x 120
])
def test_cases1_to_4_future_value(start, monthly, years, rate, expected):
    assert E.future_value(start, monthly, years, rate) == Decimal(expected)


def test_case4_zero_rate_one_scenario():
    out = call("save_future_value", {"start": 500, "monthly": 50, "years": 10, "annual_rate": 0})
    assert len(out["scenarios"]) == 1 and out["scenarios"][0]["future_value"] == "6500.00"


def test_case5_always_shows_zero_and_chosen_rate():
    out = call("save_future_value", {"monthly": 100, "years": 1, "annual_rate": 12})
    s0, s12 = out["scenarios"]
    assert (s0["annual_rate"], s0["future_value"], s0["growth"]) == (0, "1200.00", "0.00")
    assert (s12["annual_rate"], s12["future_value"], s12["deposited"], s12["growth"]) == (12, "1268.25", "1200.00", "68.25")
    assert all(s["label"] == "assumption, not a prediction" for s in out["scenarios"])


def test_case6_years_zero():
    assert "error" in call("save_future_value", {"years": 0, "annual_rate": 5})


def test_case7_rate_out_of_range():
    assert "error" in call("save_future_value", {"years": 5, "annual_rate": 25})


def test_case8_high_rate_flag():
    out = call("save_future_value", {"years": 5, "annual_rate": 12, "monthly": 10})
    assert out["flags"][0]["level"] == "info"


def test_case9_college_zero_return():
    out = call("save_college_goal", {"cost_today": 10000, "years": 10, "inflation": 3, "annual_rate": 0})
    assert out["future_cost"] == "13439.16"     # 10000 x 1.03^10 = 13439.1638
    assert out["monthly_needed"] == "112.00"    # 13439.1638 / 120 = 111.993, up to the cent


def test_case10_college_six_percent():
    out = call("save_college_goal", {"cost_today": 10000, "years": 10, "inflation": 3, "annual_rate": 6})
    assert out["monthly_needed"] == "82.01"     # 13439.1638 / 163.879347 = 82.0065, up
    assert out["monthly_needed_at_0"] == "112.00"


def test_case11_already_on_track():
    out = call("save_college_goal", {"cost_today": 1000, "years": 1, "inflation": 0, "saved": 2000, "annual_rate": 0})
    assert out["monthly_needed"] == "0.00" and "on track" in out["note"]


def account(out, name):
    return [a for a in out["accounts"] if a["account"] == name][0]


def test_case12_roth_with_earned_income():
    a = account(call("save_compare", {"child_earned_income": 3000}), "Custodial Roth IRA")
    assert a["fits"] is True and a["numbers"]["limit_2025"] == 3000


def test_case12b_roth_limit_caps_at_7000():
    a = account(call("save_compare", {"child_earned_income": 9000}), "Custodial Roth IRA")
    assert a["numbers"]["limit_2025"] == 7000


def test_case13_roth_without_earned_income():
    assert account(call("save_compare", {"child_earned_income": 0}), "Custodial Roth IRA")["fits"] is False


def test_case14_trump_pilot_fits():
    a = account(call("save_compare", {"child_birth_year": 2026, "us_citizen": True, "has_ssn": True}), "Trump account")
    assert a["pilot_1000_fits"] is True and a["fits"] is True


def test_case15_trump_pilot_born_2024():
    a = account(call("save_compare", {"child_birth_year": 2024, "us_citizen": True, "has_ssn": True}), "Trump account")
    assert a["pilot_1000_fits"] is False and a["fits"] is True


def test_case16_unknowns_ask():
    out = call("save_compare")
    assert account(out, "Trump account")["pilot_1000_fits"] == "ask"
    assert account(out, "Custodial Roth IRA")["fits"] == "ask"


def test_case17_facts_and_no_advice():
    out = call("save_compare", {"pa_resident": True})
    assert "fee-only fiduciary" in out["no_advice"] and "FINRA Rule 2111" in out["no_advice_cite"]
    assert account(out, "529 plan")["numbers"] == {"pa_deduction_2025": 19000, "roth_rollover_lifetime": 35000}
    assert account(out, "Coverdell ESA")["numbers"]["annual_limit"] == 2000
    assert account(out, "UTMA/UGMA custodial account")["numbers"]["kiddie_threshold_2025"] == 2700
    for a in out["accounts"]:
        for f in a["facts"]:
            assert f["cite"] or f.get("unverified")


def test_case18_pa_529_per_beneficiary_cap():
    out = call("save_pa_529_deduction", {"contributions": [{"beneficiary": "A", "amount": 12000}, {"beneficiary": "A", "amount": 10000}]})
    assert out["per_owner"]["taxpayer"]["beneficiaries"]["A"] == 19000
    assert out["deduction_total"] == 19000 and out["pa_tax_saved_estimate"] == 583


def test_case19_each_spouse_separately():
    out = call("save_pa_529_deduction", {"contributions": [
        {"owner": "taxpayer", "beneficiary": "A", "amount": 19000}, {"owner": "spouse", "beneficiary": "A", "amount": 19000}]})
    assert out["deduction_total"] == 38000


def test_case20_limited_to_own_income():
    out = call("save_pa_529_deduction", {"contributions": [{"beneficiary": "A", "amount": 5000}], "pa_income_taxpayer": 3000})
    assert out["deduction_total"] == 3000


def test_case21_bad_owner():
    assert "error" in call("save_pa_529_deduction", {"contributions": [{"owner": "kid", "beneficiary": "A", "amount": 5}]})


def test_case22_tie_in_to_tax_add_529():
    from erastus.finance.taxes import tools as tax_tools
    out = call("save_pa_529_deduction", {"contributions": [{"beneficiary": "A", "amount": 12000}, {"beneficiary": "A", "amount": 10000}]})
    assert [{k: v for k, v in c.items() if k != "text"} for c in out["tax_add_529_calls"]] == [{"owner": "taxpayer", "beneficiary": "A", "amount": 22000.0}]
    assert "tax_add_529" in out["next"]
    tax = by_name(tax_tools.TOOLS)
    s = {}
    tax["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1985-01-01", "text": "Single, born 1985-01-01."}, s)
    tax["tax_read_document"].call({"text": "W-2 from Acme: box 1 wages 50,000.00; box 16 state wages 50,000.00; box 18 local wages 50,000.00."}, s)
    for c in out["tax_add_529_calls"]:
        assert tax["tax_add_529"].call(c, s)["ok"]
    tax["tax_compute"].call({}, s)
    assert s["tax_result"]["lines"]["pa40.10"] == out["deduction_total"] == 19000


def test_case23_no_trading_tools():
    for t in T.TOOLS:
        for bad in ("buy", "sell", "trade", "invest", "transfer"):
            assert bad not in t.name
