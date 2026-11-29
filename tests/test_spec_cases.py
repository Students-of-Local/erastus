"""SPEC-taxes.md section 4, cases 3 to 9 and 13, plus hand-checked returns with every key line."""

import pytest

from erastus.finance.taxes import yeardata
from erastus.finance.taxes.engine import compute
from erastus.finance.taxes.pa import forgiveness_percent

FG = yeardata.load(2025).pa["forgiveness"]


def base(**kw):
    f = {"filing_status": "single", "taxpayer": {"dob": "1990-05-05"}}
    f.update(kw)
    return f


@pytest.mark.parametrize("married", [False, True])
def test_case3_every_sp_cell(married):
    rows = FG["table2" if married else "table1"]["rows"]
    for kids, row in enumerate(rows):
        for i, limit in enumerate(row):
            assert forgiveness_percent(limit, kids, married, FG) == 100 - 10 * i
            assert forgiveness_percent(limit + 1, kids, married, FG) == 90 - 10 * i


def test_case3_rule_matches_table_beyond_nine():
    assert forgiveness_percent(101500, 10, False, FG) == 100
    assert forgiveness_percent(101501, 10, False, FG) == 90


def test_case4_unknown_key():
    out = compute(base(w2=[{"box99": 1}]))
    assert out["outcome"] == "invalid"
    assert "facts.w2[0].box99: unknown key" in out["errors"][0]
    assert "box1" in out["errors"][0]


def test_case5_ssa1099_refused():
    out = compute(base(unsupported_documents=["SSA-1099"], w2=[{"box1": 1000}]))
    assert out["outcome"] == "needs_human"
    flag = [f for f in out["flags"] if f["code"] == "unsupported:ssa-1099"][0]
    assert flag["level"] == "refuse" and "6a" in flag["cite"]


def test_case6_erie_eit():
    out = compute(base(w2=[{"box1": 40000, "box16": 40000, "box18": 40000, "box19": 660}]))
    assert out["lines"]["eit.9"] == 660
    assert out["lines"]["eit.16"] == 0
    assert out["notes"]["local.collector"] == "Berkheimer Tax Administrator"
    assert out["notes"]["local.psd"] == "250201"


def test_case7_lst_low_income():
    out = compute(base(w2=[{"box1": 11000, "box16": 11000, "box18": 11000, "lst_withheld": 52}]))
    assert out["lines"]["lst.owed"] == 5
    assert out["lines"]["lst_tp.refund_claim"] == 47
    assert any(f["code"] == "lst_refund" and f["level"] == "review" for f in out["flags"])


def test_case8_business_loss_isolated():
    out = compute(base(
        w2=[{"box1": 30000, "box16": 30000, "box18": 30000}],
        businesses=[{"name": "Crafts", "gross_receipts": 1000, "supplies": 3000}],
    ))
    L = out["lines"]
    assert L["sc1.31"] == -2000
    assert L["pa40.4"] == -2000 and L["pa40.9"] == 30000
    assert L["eit.6"] == 2000 and L["eit.7"] == 0 and L["eit.4"] == 30000 and L["eit.8"] == 30000
    assert L["f1040.9"] == 28000


def test_case9_sp_full_forgiveness():
    out = compute(base(
        filing_status="hoh",
        dependents=[{"name": "K", "dob": "2015-01-01"}],
        w2=[{"box1": 16000, "box16": 16000, "box17": 491.2, "box18": 16000}],
    ))
    L = out["lines"]
    assert L["pasp.11"] == 16000
    assert L["pasp.15_pct"] == 100
    assert L["pa40.21"] == L["pa40.12"] == 491
    assert L["pa40.29"] == 491


def test_case13_no_filing_tool():
    from erastus.finance.taxes import tools
    names = {t["name"] for t in tools.SCHEMAS}
    for bad in ("file", "submit", "efile", "e_file", "send", "transmit"):
        assert not any(bad in n for n in names)


def test_hand_checked_mfj_two_kids_and_side_business():
    """Every value worked by hand from the 2025 forms (see docs/EVALS.md case H1)."""
    out = compute({
        "filing_status": "mfj", "taxpayer": {"dob": "1988-04-02"}, "spouse": {"dob": "1990-06-10"},
        "dependents": [{"name": "A", "dob": "2018-03-01"}, {"name": "B", "dob": "2021-07-09"}],
        "w2": [{"employer": "X", "box1": 38000, "box2": 1200, "box3": 38000, "box4": 2356, "box5": 38000, "box6": 551,
                "box16": 38000, "box17": 1166.6, "box18": 38000, "box19": 627, "lst_withheld": 52}],
        "f1099int": [{"payer": "Bank", "box1": 120}],
        "businesses": [{"owner": "spouse", "name": "Cleaning", "gross_receipts": 14000, "supplies": 900, "business_miles": 1000}],
        "deductions": {"charity_cash": 400},
        "pa": {"contributions_529": [{"beneficiary": "A", "amount": 1000}]},
    })
    L = out["lines"]
    expect = {
        "sc1.9": 700, "sc1.31": 12400, "sse_sp.4a": 11451, "sse_sp.12": 1752, "s1.15": 876,
        "f1040.11a": 49644, "f1040.12e": 31500, "f1040.13a": 2305, "f1040.15": 15839, "f1040.16": 1583,
        "f1040.19": 1583, "f1040.27a": 3118, "f1040.28": 2817, "f1040.24": 1752, "f1040.34": 5383,
        "pa40.9": 50520, "pa40.10": 1000, "pa40.12": 1520, "pa40.26": 353,
        "eit_tp.9": 627, "eit_sp.9": 205, "eit.16": 205,
    }
    assert {k: L[k] for k in expect} == expect


def test_wptc_is_ten_percent_of_eic_capped():
    out = compute(base(filing_status="hoh", dependents=[{"name": "K", "dob": "2015-01-01"}, {"name": "L", "dob": "2017-01-01"}, {"name": "M", "dob": "2019-01-01"}],
                       w2=[{"box1": 20000, "box16": 20000, "box18": 20000}]))
    L = out["lines"]
    assert L["f1040.27a"] == 8046 and L["pa.wptc_estimate"] == 805
    assert L["pa40.24"] == L["pa40.21"] == 614  # forgiveness only; the WPTC is not on Line 24
    out = compute(base(filing_status="hoh", dependents=[{"name": "K", "dob": "2015-01-01"}], w2=[{"box1": 30000, "box16": 30000, "box18": 30000}]))
    eic = out["lines"]["f1040.27a"]
    assert out["lines"]["pa.wptc_estimate"] == int(eic * 0.10 + 0.5)


def test_pa_529_cap_is_per_child_per_taxpayer():
    """PA-40 instructions Line 10: at most $19,000 per beneficiary, per taxpayer, for 2025."""
    w2 = [{"box1": 80000, "box16": 80000, "box18": 80000}]
    two_entries_one_child = compute(base(w2=w2, pa={"contributions_529": [{"beneficiary": "Ann", "amount": 10000}, {"beneficiary": "ann", "amount": 10000}]}))
    assert two_entries_one_child["lines"]["pa40.10"] == 19000
    two_children = compute(base(w2=w2, pa={"contributions_529": [{"beneficiary": "Ann", "amount": 10000}, {"beneficiary": "Ben", "amount": 10000}]}))
    assert two_children["lines"]["pa40.10"] == 20000


def test_required_fields_inside_lists_are_validation_errors_not_crashes():
    out = compute(base(w2=[{"box1": 1000}], pa={"contributions_529": [{"beneficiary": "Ann"}]}))
    assert out["outcome"] == "invalid" and "contributions_529[0].amount: required" in out["errors"][0]
    out = compute(base(w2=[{"box1": 1000}], dependents=[{"name": "K"}]))
    assert out["outcome"] == "invalid" and "dependents[0].dob: required" in out["errors"][0]


@pytest.mark.parametrize("w2", [
    {"box1": 1000, "box12": [{"code": "D"}]},
    {"box1": 1000, "box12": [{"amount": 50}]},
    {"box1": 1000, "box12": [{"code": 7, "amount": 50}]},
    {"box1": 1000, "box12": [{"code": "D", "amount": "50"}]},
    {"box1": float("nan")},
    {"box1": float("inf")},
    {"box1": 1e300},
])
def test_case14_broken_numbers_and_box12_are_invalid_not_crashes(w2):
    out = compute(base(w2=[w2]))
    assert out["outcome"] == "invalid", out
    assert any("w2[0].box1" in e for e in out["errors"]), out["errors"]


def test_case15_compute_never_raises_on_broken_facts():
    import json
    import random
    from pathlib import Path

    from erastus.finance.taxes import facts as F

    root = Path(__file__).resolve().parents[1] / "evals/tax/cases"
    sets = [json.loads(p.read_text())["facts"] for p in sorted(root.glob("*.json"))]
    junk = [None, "", "abc", -5, 0, 3.5, 1e12, 1e300, float("nan"), float("inf"), True, [], {}, [{}],
            "2025-13-45", [{"code": "D"}], [{"amount": 5}], [{"code": 7, "amount": 5}],
            [{"beneficiary": "A", "amount": "x"}]]

    def break_once(f, rng):
        node, spec = f, F.TOP
        while isinstance(node, (dict, list)):
            if isinstance(spec, list):
                if not isinstance(node, list) or not node:
                    return
                node, spec = rng.choice(node), spec[0]
                continue
            if not isinstance(spec, dict) or not isinstance(node, dict):
                return
            k = rng.choice(list(spec))
            if k in node and isinstance(node[k], (dict, list)) and rng.random() < 0.6:
                node, spec = node[k], spec[k]
                continue
            if k in node and rng.random() < 0.5:
                del node[k]
            else:
                node[k] = rng.choice(junk)
            return

    rng = random.Random(15)
    for n in range(3000):
        f = json.loads(json.dumps(rng.choice(sets)))
        for _ in range(rng.randint(1, 4)):
            break_once(f, rng)
        try:
            compute(f)
        except Exception as e:  # noqa: BLE001
            raise AssertionError(f"break {n} raised {type(e).__name__}: {e}\n{json.dumps(f, default=str)[:400]}")
