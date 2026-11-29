"""Convert an UntoCaesar golden case (TaxCalcBench-style input.json) to this engine's facts, and
map UntoCaesar line keys to ours.

UntoCaesar golden returns live at <UntoCaesar>/tests/golden/2025/<case>/{input.json,expected.json}.
Set ERASTUS_UNTOCAESAR_DIR to the UntoCaesar checkout (default ~/Projects/UntoCaesar).

Usage: python3 -I tools/untocaesar_adapter.py <case_dir>   prints the converted facts as JSON.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import date
from pathlib import Path

DEFAULT_DIR = Path.home() / "Projects" / "UntoCaesar"

STATUS = {
    "single": "single", "married_jointly": "mfj", "married_separately": "mfs",
    "head_of_household": "hoh", "qualifying_widow": "qss", "qualifying_surviving_spouse": "qss",
}
# Relationships that can make a qualifying child (Pub 501, Qualifying Child relationship test).
CHILD_RELATIONSHIPS = {
    "son", "daughter", "child", "stepson", "stepdaughter", "stepchild", "foster child", "brother",
    "sister", "half brother", "half sister", "stepbrother", "stepsister", "grandchild", "grandson",
    "granddaughter", "niece", "nephew",
}
SCHC_EXPENSES = {
    "advertising": "advertising", "car_truck": "car_actual", "commissions": "commissions",
    "contract_labor": "contract_labor", "depreciation": "depreciation", "insurance": "insurance",
    "interest_mortgage": "interest_mortgage", "interest_other": "interest_other",
    "legal_professional": "legal_professional", "office_expense": "office",
    "rent_vehicles": "rent_vehicles", "rent_other": "rent_other", "repairs": "repairs",
    "supplies": "supplies", "taxes_licenses": "taxes_licenses", "travel": "travel",
    "meal_entertainment": "meals", "utilities": "utilities", "wages": "wages", "other": "other",
}


def golden_dir() -> Path:
    return Path(os.environ.get("ERASTUS_UNTOCAESAR_DIR", DEFAULT_DIR)) / "tests" / "golden" / "2025"


def _v(node, default=None):
    """TaxCalcBench wraps most answers as {"label", "value"}."""
    if isinstance(node, dict) and "value" in node:
        return node["value"]
    return default if node is None else node


def _num(x) -> float | int:
    x = _v(x, 0) or 0
    return int(x) if float(x).is_integer() else float(x)


class Unconvertible(ValueError):
    """The input uses a field this engine's facts cannot hold."""


def convert(case: dict) -> dict:
    rd = case["input"]["return_data"]
    extra = case.get("untocaesar", {})
    p = rd["irs1040"]
    status = STATUS[_v(p["filing_status"])]
    facts: dict = {
        "filing_status": status,
        "taxpayer": {"dob": _v(p["tp_date_of_birth"]), "blind": bool(_v(p.get("tp_blind"), False)),
                     "can_be_claimed": bool(_v(p.get("tp_dependent"), False))},
    }
    if not _v(rd.get("has_ssn"), True):
        facts["taxpayer"]["ssn_valid"] = False
    if _v(p.get("sp_date_of_birth")):
        facts["spouse"] = {"dob": _v(p["sp_date_of_birth"]), "blind": bool(_v(p.get("sp_blind"), False)),
                           "can_be_claimed": bool(_v(p.get("sp_dependent"), False))}
    deps = []
    for d in p.get("dependent_detail", []):
        dob = _v(d["dependent_date_of_birth"])
        rel = str(_v(d.get("dependent_relationship"), "child")).lower()
        age = 2025 - date.fromisoformat(dob).year
        kind = "qualifying_child" if rel in CHILD_RELATIONSHIPS and age < 19 else "qualifying_relative"
        deps.append({"name": _v(d.get("dependent_first_name"), "dependent"), "dob": dob, "relationship": rel,
                     "months_lived": int(_v(d.get("dependent_months_lived"), 12)),
                     "ssn_valid": bool(_v(d.get("dependent_ssn"), "")), "kind": kind})
    if deps:
        facts["dependents"] = deps
    w2s = []
    for w in rd.get("w2", []):
        for k in ("allocated_tips", "dependent_care_benefits"):
            if _num(w.get(k)):
                raise Unconvertible(f"W-2 {k} is not a fact this engine takes")
        w2s.append({
            "owner": _v(w.get("who_applies_to"), "taxpayer"), "employer": _v(w.get("employer_name"), "employer"),
            "box1": _num(w.get("wages")), "box2": _num(w.get("withholding")),
            "box3": _num(w.get("social_security_wages")), "box4": _num(w.get("social_security_tax")),
            "box5": _num(w.get("medicare_wages_and_tips")), "box6": _num(w.get("medicare_tax_withheld")),
            "box7": _num(w.get("social_security_tips")),
            "statutory_employee": bool(_v(w.get("statutory_employee"), False)),
        })
    if w2s:
        facts["w2"] = w2s
    sb = rd.get("irs1040_scheduleb", {})
    ints = [{"owner": _v(i.get("interest_1099int_who_applies_to"), "taxpayer"), "payer": _v(i.get("interest_1099int_payer"), "payer"),
             "box1": _num(i.get("interest_1099int_interest")), "box2": _num(i.get("interest_1099int_early_withdrawal")),
             "box3": _num(i.get("interest_1099int_us_saving_bond_treasury_obligations")),
             "box4": _num(i.get("interest_1099int_fed_inc_tax_withheld")), "box8": _num(i.get("interest_1099int_tax_exempt"))}
            for i in sb.get("irs1099_int", [])]
    if ints:
        facts["f1099int"] = ints
    divs = [{"owner": _v(d.get("dividend_1099div_who_applies_to"), "taxpayer"), "payer": _v(d.get("dividend_1099div_payer"), "payer"),
             "box1a": _num(d.get("dividend_1099div_ordinary_div")), "box1b": _num(d.get("dividend_1099div_qualified_div")),
             "box2a": _num(d.get("dividend_1099div_capital_gain_distr")), "box4": _num(d.get("dividend_1099div_federal_inc_tax_withheld"))}
            for d in sb.get("irs1099_div", [])]
    if divs:
        facts["f1099div"] = divs
    gs = [{"payer": _v(g.get("g_payer_name"), "state"), "box1": _num(g.get("g_unemployment_comp")), "box4": _num(g.get("g_fed_wh"))}
          for g in rd.get("irs1040_schedule1", {}).get("irs1099_g", [])]
    if gs:
        facts["f1099g"] = gs
    businesses, necs = [], []
    extras = extra.get("business", [])
    for n, c in enumerate(rd.get("irs1040_schedulec", [])):
        owner = _v(c.get("who_applies_to"), "taxpayer")
        b = {"owner": owner, "name": _v(c.get("business_name"), f"business {n + 1}"),
             "gross_receipts": _num(c.get("gross_receipts_cash")), "returns": _num(c.get("returns_allowances")),
             "other_income": _num(c.get("other_income"))}
        for theirs, ours in SCHC_EXPENSES.items():
            if _num(c.get(theirs)):
                b[ours] = _num(c.get(theirs))
        for k, v in (extras[n] if n < len(extras) else {}).items():
            b[k] = v
        businesses.append(b)
        for nec in c.get("irs1099_nec", []):
            # Gross receipts already include the 1099-NEC pay; carry the form for its withholding only.
            necs.append({"owner": owner, "payer": nec.get("nec_payer_name", "payer"), "box1": nec.get("nec_comp", 0), "box4": nec.get("nec_fed_wh", 0)})
    if businesses:
        facts["businesses"] = businesses
    if necs:
        facts["f1099nec"] = necs
    est = sum(_num(p.get(f"estimated_tax_payment_{q}")) for q in range(1, 5))
    prior = _num(p.get("applied_from_prior_year"))
    if est or prior:
        facts["payments"] = {"federal_estimated": est, "federal_prior_overpayment": prior}
    unsupported = []
    if rd.get("irs1099_r"):
        unsupported.append("1099-R")
    if rd.get("ssa_1099", {}).get("ssa_1099_grp"):
        unsupported.append("SSA-1099")
    if unsupported:
        facts["unsupported_documents"] = unsupported
    return facts


def our_key(key: str, facts: dict) -> str | None:
    """UntoCaesar line key to ours (SPEC rule 8), or None when we keep no such line."""
    form, _, line = key.partition(".")
    if form == "1040":
        return f"f1040.{line}"
    if form in ("s1", "s2", "s3", "s1a", "eiw", "clwa"):
        return key
    if form == "8812":
        return f"s8812.{line}"
    if form == "8995":
        return f"f8995.{line}"
    m = re.fullmatch(r"(schc|se|8995)-(taxpayer|spouse)", form)
    if m:
        kind, owner = m.groups()
        if kind == "se":
            return ("sse_tp." if owner == "taxpayer" else "sse_sp.") + line
        idx = [i for i, b in enumerate(facts.get("businesses", [])) if b.get("owner", "taxpayer") == owner]
        if len(idx) != 1:
            return None
        if kind == "schc":
            return f"sc{idx[0] + 1}.{line}"
        return f"f8995.1c_{idx[0] + 1}" if line == "1" else None
    return None


def load_case(name: str) -> dict:
    d = golden_dir() / name
    return {"input": json.loads((d / "input.json").read_text()), "expected": json.loads((d / "expected.json").read_text())}


if __name__ == "__main__":
    case = json.loads((Path(sys.argv[1]) / "input.json").read_text())
    print(json.dumps(convert(case), indent=2))
