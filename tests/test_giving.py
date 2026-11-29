"""docs/SPEC-giving.md section 4, cases 1 to 40, with exact expected values."""

import pytest

from erastus.core.registry import by_name
from erastus.finance.giving import engine as E
from erastus.finance.giving import tools as T

TOOLS = by_name(T.TOOLS)


def call(name, args=None, session=None):
    return TOOLS[name].call(args or {}, session if session is not None else {})


def cash(amount, **kw):
    return {"date": "2025-05-01", "organization": "Church", "kind": "cash", "amount": amount, **kw}


def noncash(amount, **kw):
    return {"date": "2025-05-01", "organization": "Thrift", "kind": "noncash", "amount": amount, **kw}


def rules(d):
    return {f["rule"]: f["level"] for f in E.donation_findings(d)}


def year_rules(donations):
    return {f["rule"]: f["level"] for f in E.check(donations, 2025)["year_findings"]}


def test_case1_small_cash_with_bank_record():
    d = cash(100, bank_record=True)
    assert E.deductible(d) == 100 and rules(d) == {}


def test_case2_cash_300_unknown_records():
    assert rules(cash(300)) == {"cash_record": "info", "cwa_250": "info"}


def test_case3_cash_300_no_acknowledgment():
    assert rules(cash(300, acknowledgment=False, bank_record=True)) == {"cwa_250": "review"}


def test_case4_quid_pro_quo_met():
    d = cash(100, goods_value=30, acknowledgment=True)
    assert E.deductible(d) == 70 and rules(d) == {}


def test_case5_quid_pro_quo_unknown():
    d = cash(100, goods_value=30, bank_record=True)
    assert E.deductible(d) == 70 and rules(d) == {"qpq_75": "info"}


def test_case6_payment_80_is_over_75():
    d = cash(80, goods_value=10, bank_record=True)
    assert E.deductible(d) == 70 and "qpq_75" in rules(d)


def test_case7_payment_75_is_not_over_75():
    assert "qpq_75" not in rules(cash(75, goods_value=10, bank_record=True))


def test_case8_separate_gifts_not_combined():
    s = {}
    for _ in range(3):
        call("give_add", cash(100, bank_record=True), s)
    out = call("give_check", {"year": 2025}, s)
    assert all(not d["findings"] for d in out["donations"])
    assert out["cash_total"] == 300


def test_case9_noncash_over_500_needs_8283_a():
    items = [noncash(300, item_group="clothing", household_item=True, good_used_condition=True, acknowledgment=True)] * 2
    assert year_rules(items) == {"form_8283_a": "info"}


def test_case10_similar_items_across_charities():
    books = [noncash(a, organization=o, item_group="books", acknowledgment=True)
             for a, o in ((2000, "School A"), (2500, "School B"), (900, "School C"))]
    yr = year_rules(books)
    assert yr == {"form_8283_a": "info", "appraisal_5000": "review"}
    f = [f for f in E.check(books, 2025)["year_findings"] if f["rule"] == "appraisal_5000"][0]
    assert "$5400" in f["message"] and "page 10" in f["also"]


def test_case11_publicly_traded_no_appraisal():
    d = noncash(6000, publicly_traded=True, capital_gain_property=True, acknowledgment=True)
    assert year_rules([d]) == {"form_8283_a": "info"}


def test_case12_vehicle_limited_to_proceeds():
    d = noncash(6000, vehicle=True, vehicle_proceeds=2900, form_1098c=True, acknowledgment=True)
    assert E.deductible(d) == 2900
    assert rules(d) == {}
    assert "appraisal_5000" not in year_rules([d])


def test_case13_vehicle_sold_for_500_or_less():
    d = noncash(3000, vehicle=True, vehicle_proceeds=400, acknowledgment=True)
    assert E.deductible(d) == 500
    assert rules(d) == {"vehicle_1098c": "info"}


def test_case14_vehicle_450_no_1098c_rule():
    d = noncash(450, vehicle=True, acknowledgment=True)
    assert E.deductible(d) == 450 and "vehicle_1098c" not in rules(d)


def test_case15_poor_condition_not_deductible():
    d = noncash(200, household_item=True, good_used_condition=False, acknowledgment=True)
    assert E.deductible(d) == 0
    assert rules(d) == {"condition": "review"}


def test_case16_poor_condition_over_500_with_appraisal():
    d = noncash(800, household_item=True, good_used_condition=False, appraisal=True, acknowledgment=True)
    assert E.deductible(d) == 800
    assert rules(d) == {"clothing_over_500_poor": "info"}


def test_case17_pub526_page26_example():
    out = E.agi_limits(50000, {"cash_60": 2000, "capgain_30": 28000, "other_30": 5000})
    assert out["allowed_total"] == 17000
    assert out["carryover"] == {"capgain_30": 13000, "other_30": 5000}
    assert out["binds"] is True
    assert [f["level"] for f in out["flags"]] == ["info", "review"]


def test_case18_pub526_page26_election_example():
    out = E.agi_limits(50000, {"cash_60": 2000, "noncash_50": 22000, "other_30": 5000})
    assert out["allowed_total"] == 25000
    assert out["allowed"]["other_30"] == 1000
    assert out["carryover"] == {"other_30": 4000}


def test_case19_under_twenty_percent():
    out = E.agi_limits(50000, {"cash_60": 10000})
    assert out["binds"] is False and out["allowed_total"] == 10000 and out["carryover"] == {}
    assert out["flags"][0]["code"] == "tip_20"


def test_case20_cash_over_sixty_percent():
    out = E.agi_limits(10000, {"cash_60": 7000})
    assert out["allowed_total"] == 6000 and out["carryover"] == {"cash_60": 1000}
    assert [f["level"] for f in out["flags"]] == ["info"]


def test_case21_prior_carryover_review():
    out = E.agi_limits(50000, {"cash_60": 1000}, carryover_from_prior=500)
    assert any(f["code"] == "prior_carryover" and f["level"] == "review" for f in out["flags"])


def test_case22_itemize_versus_standard():
    s = {"tax_facts": {"filing_status": "single", "taxpayer": {"dob": "1990-01-01"}, "w2": [{"box1": 60000}],
                       "deductions": {"mortgage_interest": 9000, "real_estate_tax": 3000}}}
    call("give_add", cash(5000, date="2025-03-01", bank_record=True, acknowledgment=True), s)
    call("give_add", cash(700, date="2024-12-01", bank_record=True, acknowledgment=True), s)
    out = call("give_compare", {}, s)
    assert out["standard_path"]["deduction_f1040_12e"] == 15750
    assert out["itemize_path"]["deduction_f1040_12e"] == 17000
    assert out["better"] == "itemize"
    assert out["savings"] == out["standard_path"]["net_federal"] - out["itemize_path"]["net_federal"] == 150
    assert out["charity_cash_used"] == 5000 and out["ignored_other_years"] == 1
    assert s["tax_facts"]["deductions"] == {"mortgage_interest": 9000, "real_estate_tax": 3000}


def test_case22b_small_gift_standard_wins():
    s = {"tax_facts": {"filing_status": "single", "taxpayer": {"dob": "1990-01-01"}, "w2": [{"box1": 30000}]}}
    call("give_add", cash(500, bank_record=True), s)
    out = call("give_compare", {}, s)
    assert out["better"] == "standard" and out["savings"] < 0


def test_case23_compare_needs_tax_facts():
    assert "tax_start" in call("give_compare", {}, {})["error"]


def test_case24_2026_floor_and_non_itemizer():
    out = call("give_2026", {"agi": 80000, "cash_gifts": 1500, "filing_status": "single"})
    assert out["floor_dollars"] == 400 and out["non_itemizer_deduction"] == 1000
    assert all(n["year"] == 2026 for n in out["notes"])


def test_case25_2026_joint():
    assert call("give_2026", {"cash_gifts": 1500, "filing_status": "mfj"})["non_itemizer_deduction"] == 1500


def gifts(items, **kw):
    return call("gift_check", {"gifts": items, **kw})


def test_case26_under_exclusion():
    out = gifts([{"donee": "Ann", "amount": 15000}])
    assert out["form_709_required"] is False and out["taxable_gifts_this_year"] == 0


def test_case27_over_exclusion():
    out = gifts([{"donee": "Ann", "amount": 20000}])
    assert out["form_709_required"] is True
    assert out["per_donee"][0]["taxable_gift"] == 1000
    assert out["lifetime"] == {"basic_exclusion": 13990000, "prior_taxable_gifts": 0, "lifetime_used": 1000,
                               "lifetime_left": 13989000, "tax_owed_now": "none"}
    assert "owed only after" in out["say"]


def test_case28_direct_tuition_and_medical():
    out = gifts([{"donee": "Kid", "amount": 40000, "kind": "tuition_direct"},
                 {"donee": "Gran", "amount": 10000, "kind": "medical_direct"}])
    assert out["form_709_required"] is False and out["taxable_gifts_this_year"] == 0


def test_case29_future_interest():
    out = gifts([{"donee": "Trust", "amount": 5000, "kind": "future_interest"}])
    assert out["form_709_required"] is True and out["taxable_gifts_this_year"] == 5000


def test_case30_citizen_spouse():
    assert gifts([{"donee": "Spouse", "amount": 500000, "kind": "spouse_citizen"}])["form_709_required"] is False


def test_case31_noncitizen_spouse_2025():
    out = gifts([{"donee": "Spouse", "amount": 200000, "kind": "spouse_noncitizen"}])
    assert out["form_709_required"] is True and out["taxable_gifts_this_year"] == 10000


def test_case32_noncitizen_spouse_2026():
    out = gifts([{"donee": "Spouse", "amount": 194000, "kind": "spouse_noncitizen"}], year=2026)
    assert out["form_709_required"] is False
    assert out["lifetime"]["basic_exclusion"] == 15000000


def test_case33_529_five_year_election_pat_example():
    out = gifts([{"donee": "Max", "amount": 100000, "kind": "qtp_529", "elect_5yr": True}])
    row = out["per_donee"][0]
    assert out["form_709_required"] is True
    assert row["counted_this_year"] == 24000 and row["taxable_gift"] == 5000


def test_case34_split_requires_709():
    out = gifts([{"donee": "Ann", "amount": 10000}], split_with_spouse=True)
    assert out["form_709_required"] is True
    assert out["per_donee"][0]["counted_this_year"] == 5000 and out["taxable_gifts_this_year"] == 0


def test_case35_charity_only():
    assert gifts([{"donee": "Red Cross", "amount": 50000, "kind": "charity"}])["form_709_required"] is False


def test_case36_lifetime_used_up():
    out = gifts([{"donee": "Ann", "amount": 20000}], prior_taxable_gifts=13989500)
    assert out["lifetime"]["lifetime_left"] == 0
    assert any(f["level"] == "refuse" for f in out["flags"])


def test_case37_unsupported_year():
    assert "error" in gifts([{"donee": "Ann", "amount": 1}], year=2024)


@pytest.mark.parametrize("bad", [{"amount": -5}, {"amount": 100, "goods_value": 150}, {"kind": "stock"}, {"date": "May 1"}])
def test_case38_39_bad_donation_input(bad):
    out = call("give_add", {**cash(100), **bad})
    assert "error" in out


def test_case40_no_action_tools():
    for t in T.TOOLS:
        for bad in ("file", "submit", "send", "pay", "transmit"):
            assert bad not in t.name


def test_received_notes_cite_sources():
    notes = call("gift_received")["notes"]
    assert [n["topic"] for n in notes] == ["federal", "pa_schedule_sp", "pa_inheritance"]
    assert "Line 5" in notes[1]["cite"]


def test_every_figure_has_a_source():
    d = E.data()
    for key in ("2025", "2026"):
        assert d["gift"][key]["src"] in d["sources"]
    assert d["gift"]["2025"]["annual_exclusion"] == 19000
    assert d["gift"]["2025"]["basic_exclusion"] == 13990000
    assert "IRS.gov/TEOS" in call("give_find_charity", {"name": "x"})["cite"]
