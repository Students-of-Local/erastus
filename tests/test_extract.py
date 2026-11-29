"""docs/SPEC-extract.md case table, plus every line of the eval cases."""

import json
from pathlib import Path

import pytest

from erastus.finance.taxes import facts as F
from erastus.finance.taxes.extract import LINE_KINDS, SPECS, coerce, form_kind, merge, schema_for, split_documents

ROOT = Path(__file__).resolve().parent.parent


def test_split():
    assert split_documents("a\n\n  b  \n") == ["a", "b"]


@pytest.mark.parametrize("line,kind", [
    ("W-2 from X (mine): box 1 ...", "w2"), ("w 2 from X", "w2"), ("W2 from X", "w2"),
    ("W-2G from casino", "unsupported:w-2g"), ("1099-INT from Bank", "f1099int"), ("1099 INT", "f1099int"),
    ("1099-DIV from Vanguard", "f1099div"), ("1099-NEC from Flagship", "f1099nec"), ("1099-G from PA", "f1099g"),
    ("1098-E from MOHELA", "deductions"), ("1098 mortgage interest statement", "deductions"),
    ("1098-T from Gannon", "f1098t"), ("SSA-1099: box 5", "unsupported:ssa-1099"),
    ("1099-R from Fidelity", "unsupported:1099-r"), ("1099-MISC from X", "unsupported:1099-misc"),
    ("1095-A from Pennie", "unsupported:1095-a"), ("K-1 from LP", "unsupported:k-1"),
    ("Property tax on my house: 38,500.00. 1098 mortgage interest 9,000.00.", None),
    ("Single, born April 1, 1981, no dependents.", None),
])
def test_form_kind(line, kind):
    assert form_kind(line) == kind


def test_every_eval_line_classifies_as_expected():
    """Each form line in the eval set gets the kind of the facts the case author wrote for it."""
    for p in sorted((ROOT / "evals/tax/cases").glob("*.json")):
        case = json.loads(p.read_text())
        for line in split_documents(case["documents"]):
            k = form_kind(line)
            if k is None:
                continue
            if k.startswith("unsupported:"):
                assert k.split(":", 1)[1] in [u.lower() for u in case["facts"].get("unsupported_documents", [])], (p.name, line)
            elif k == "deductions":
                assert case["facts"].get("deductions"), (p.name, line)
            else:
                assert case["facts"].get({"business": "businesses"}.get(k, k)), (p.name, line)


def test_schemas_use_strings_for_numbers_and_dates():
    w2 = schema_for("w2")["properties"]
    assert w2["box1"] == {"type": "string"} and w2["owner"]["enum"] == ["taxpayer", "spouse"]
    assert w2["box12"]["items"]["properties"]["amount"] == {"type": "string"}
    me = schema_for("about_me")["properties"]
    assert me["taxpayer"]["properties"]["dob"] == {"type": "string"}
    assert me["taxpayer"]["properties"]["blind"] == {"type": "boolean"}
    assert set(SPECS) >= set(LINE_KINDS) - {"none"}


def test_coerce_numbers():
    out, problems = coerce("w2", {"box1": "31,250.00", "box2": "$1,480", "box3": 31250})
    assert out == {"box1": 31250.0, "box2": 1480.0, "box3": 31250} and problems == []
    out, problems = coerce("w2", {"box1": "about 30k", "employer": ""})
    assert out == {} and len(problems) == 1


@pytest.mark.parametrize("dob", ["March 3, 2014", "3/3/2014", "Mar 3, 2014", "2014-03-03"])
def test_coerce_dates(dob):
    out, _ = coerce("about_me", {"taxpayer": {"dob": dob}, "dependents": [{"name": "Cal", "months_lived": "12"}]})
    assert out == {"taxpayer": {"dob": "2014-03-03"}, "dependents": [{"name": "Cal", "months_lived": 12}]}


def test_merge():
    f = merge([
        ("about_me", {"filing_status": "mfj", "taxpayer": {"dob": "1958-03-01"}}),
        ("about_me", {"spouse": {"dob": "1959-11-11"}, "filing_status": "single"}),
        ("about_me", {"dependents": [{"name": "Eli", "dob": "2017-03-03"}]}), ("about_me", {"dependents": [{"name": "eli"}]}),
        ("w2", {"box1": 1.0}), ("w2", {"box1": 2.0}), ("business", {"gross_receipts": 5.0}),
        ("deductions", {"student_loan_interest": 800.0}), ("deductions", {"student_loan_interest": 1960.0}),
        ("pa", {"contributions_529": [{"beneficiary": "Rose", "amount": 4000.0}]}),
        ("pa", {"contributions_529": [{"beneficiary": "Finn", "amount": 2500.0}]}),
        ("unsupported:ssa-1099", {}), ("unsupported:ssa-1099", {}), ("payments", {}),
    ])
    assert f["filing_status"] == "mfj" and f["spouse"] == {"dob": "1959-11-11"}
    assert f["dependents"] == [{"name": "Eli", "dob": "2017-03-03"}]
    assert [w["box1"] for w in f["w2"]] == [1.0, 2.0] and f["businesses"] == [{"gross_receipts": 5.0}]
    assert f["deductions"] == {"student_loan_interest": 2760.0}
    assert [c["beneficiary"] for c in f["pa"]["contributions_529"]] == ["Rose", "Finn"]
    assert f["unsupported_documents"] == ["ssa-1099"] and "payments" not in f
    assert F.validate(f) == []


from erastus.finance.taxes.extract import LIST_KINDS, coverage, keep, line_coverage, read_form, verify  # noqa: E402

IGNORE = {"employer", "payer", "school", "student", "work_municipality"}


def _norm(item: dict) -> dict:
    out = {k: v for k, v in item.items() if k not in IGNORE and v not in (0, False)}  # absent means 0 or false
    out.setdefault("owner", "taxpayer")
    return {k: (float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v) for k, v in out.items()}


@pytest.mark.parametrize("path", sorted((ROOT / "evals/tax/cases").glob("*.json")), ids=lambda p: p.stem)
def test_read_form_matches_case_facts(path):
    """Code alone reads every labeled form in the eval set exactly as the case author entered it."""
    case = json.loads(path.read_text())
    got: dict = {}
    for line in split_documents(case["documents"]):
        r = read_form(line)
        if r["kind"] in LIST_KINDS:
            assert r["unread"] == [] and r["problems"] == [], (line, r)
            got.setdefault(LIST_KINDS[r["kind"]], []).append(r["facts"])
        elif r["kind"] == "deductions":
            for k, v in r["facts"].items():
                assert case["facts"]["deductions"][k] == v, (line, k)
    for key in ("w2", "f1099int", "f1099div", "f1099nec", "f1099g"):
        want = [_norm(i) for i in case["facts"].get(key, [])]
        have = [_norm(i) for i in got.get(key, [])]
        if key == "w2":
            for w in want:
                w.pop("box20", None)  # case authors leave box 20 out; the engine defaults to the residence
            for h in have:
                h.pop("box20", None)
        assert have == want, (key, have, want)
    for want, have in zip(case["facts"].get("f1098t", []), got.get("f1098t", [])):
        for k in ("box1", "box5"):
            assert float(want.get(k, 0)) == float(have.get(k, 0))


def test_read_form_unread_and_problems():
    base = "W-2 from X (mine): box 1 wages 100.00; "
    assert read_form(base + "box 10 dependent care benefits 3,000.00.")["unread"] == ["W-2 box 10 (X): dependent care benefits 3,000.00"]
    assert read_form(base + "box 15 state OH.")["unread"][0].startswith("W-2 box 15")
    assert read_form(base + "box 14 union dues 300.00.")["unread"][0].startswith("W-2 box 14")
    assert read_form("W-2 from X (mine): box 2 federal income tax withheld 5.00.")["problems"] == ["W-2 box 1 missing"]
    assert read_form(base + "box 13 statutory employee checked.")["facts"]["statutory_employee"] is True


def test_verify_numbers_names_and_flags():
    line = "Our property tax bills: county 2,000.00, city 1,400.00 and school 3,000.00. We gave 3,100.00."
    obj, problems = verify("deductions", {"real_estate_tax": 6400.0, "charity_cash": 3100.0}, line)
    assert obj == {"real_estate_tax": 6400.0, "charity_cash": 3100.0} and problems == []
    obj, problems = verify("deductions", {"charity_cash": 3200.0}, line)
    assert obj == {} and len(problems) == 1
    obj, _ = verify("about_me", {"taxpayer": {"dob": "1980-06-30", "blind": True}}, "Me: born June 30, 1980.")
    assert obj == {"taxpayer": {"dob": "1980-06-30"}}
    obj, problems = verify("pa", {"contributions_529": [{"beneficiary": "Rosa", "amount": 4000.0}]}, "I put 4,000.00 in Rose's 529.")
    assert obj == {} and len(problems) == 1


def test_coverage():
    assert line_coverage([{}], "I spent $340 on classroom supplies") != []
    assert line_coverage([{}, {"educator_expenses_taxpayer": 340.0}], "I spent $340 on classroom supplies") == []
    assert line_coverage([{}], "Single, born April 1, 1981, no dependents.") == []
    assert not keep("business", {"name": "Web design"}) and keep("business", {"gross_receipts": 5.0})
    line = "Kids: Ava born June 6, 2012, Ben born October 10, 2015, Cy born December 12, 2020."
    assert coverage("about_me", {"dependents": [{"dob": "2012-06-06"}, {"dob": "2015-10-10"}]}, line) != []


def test_verify_never_builds_amounts_from_dates():
    line = "Me: born January 1, 1983. Wife: born May 5, 1984. Kids: Rose born 2013-03-03 and Finn born 2016-06-16."
    obj, problems = verify("pa", {"contributions_529": [{"beneficiary": "Rose", "amount": 4000.0}]}, line)
    assert obj == {} and len(problems) == 1
    obj, problems = verify("business", {"business_miles": 3200.0, "home_office_sqft": 150.0}, "I drove 3,200 business miles. My office is 150 square feet.")
    assert obj == {"business_miles": 3200.0, "home_office_sqft": 150.0} and problems == []


def test_tax_read_document_tool_records_forms_and_stops_on_unread():
    from erastus.finance.taxes import tools as T

    by = {t.name: t for t in T.TOOLS}
    s: dict = {}
    by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1994-08-21", "text": "Single, born 1994-08-21, no dependents."}, s)
    r = by["tax_read_document"].call({"text": "W-2 from Lakeview Diner LLC: box 1 wages 31,250.00; box 2 federal income tax withheld 1,480.00; box 16 state wages 31,250.00; box 18 local wages 31,250.00; box 19 local income tax 515.63."}, s)
    assert r["read"]["box1"] == 31250.0 and "not_read" not in r
    r = by["tax_read_document"].call({"text": "1098 mortgage interest statement: box 1 mortgage interest 9,000.00. Property tax 3,000.00."}, s)
    assert r["also_says"] == "Property tax 3,000.00" and s["tax_facts"]["deductions"]["mortgage_interest"] == 9000.0
    assert "error" in by["tax_read_document"].call({"text": "I paid 500 in estimated tax."}, s)
    out = by["tax_compute"].call({}, s)
    assert out["outcome"] != "needs_human"
    r = by["tax_read_document"].call({"text": "W-2 from X: box 1 wages 100.00; box 10 dependent care benefits 3,000.00."}, s)
    assert r["not_read"] and by["tax_compute"].call({}, s)["outcome"] == "needs_human"
    assert by["tax_read_document"].call({"text": "SSA-1099: box 5 net benefits 7,000.00."}, s)["saved"] == "SSA-1099"


from erastus.finance.taxes.extract import about_me_plan, has_amounts, residence_problem  # noqa: E402


def test_about_me_plan():
    assert about_me_plan("I'm not married. I file head of household. Born February 10, 1990. My daughter Lena was born May 5, 2019.", False, False) == [("status", None), ("me", None), ("dependents", 1)]
    assert about_me_plan("Spouse: born November 11, 1959.", True, False) == [("spouse_me", None)]
    assert about_me_plan("Dependent Cal, my son, born March 3, 2014.", True, True) == [("dependents", 1)]
    assert about_me_plan("I live in the City of Erie, Pennsylvania, all year.", True, False) == []
    line = "Married filing jointly, both born in 1991 (me April 12, 1991; my husband August 20, 1991). Two kids: June born 2017-02-02 and Kai born 2019-09-09."
    assert about_me_plan(line, False, False) == [("status", None), ("me", None), ("spouse_me", None), ("dependents", 2)]


def test_no_digit_is_absent_and_ssn_problems_must_be_stated():
    assert coerce("w2", {"box1": ", "}) == ({}, [])
    assert verify("me", {"dob": "1990-05-05", "ssn_valid": False}, "Born May 5, 1990.")[0] == {"dob": "1990-05-05"}
    assert verify("dependents", {"dependents": [{"name": "Al", "dob": "2015-01-01", "ssn_valid": False}]}, "Al, born January 1, 2015, has no SSN yet.")[0]["dependents"][0]["ssn_valid"] is False


def test_residence_guard():
    assert residence_problem("We live in Millcreek Township and work in Erie.")
    assert residence_problem("I live in the City of Erie and work in Harborcreek.")
    for p in sorted((ROOT / "evals/tax/cases").glob("*.json")):
        for line in split_documents(json.loads(p.read_text())["documents"]):
            assert residence_problem(line) is None, (p.name, line)


def test_has_amounts_ignores_dates():
    assert not has_amounts("Single, born April 1, 1981, no dependents.")
    assert has_amounts("I spent $340 on supplies.")


# Rule 16: birth dates by position, dependent kind by words.
from erastus.finance.taxes.extract import about_me_problems, date_roles  # noqa: E402

MFJ = "Married filing jointly. Me: born May 1, 1987. My husband: born December 9, 1989. Our son Eli, born March 3, 2017, lives with us."


def test_roles_mfj_with_child():
    r = date_roles(MFJ, False, False)
    assert (r["me"], r["spouse_me"], [d["dob"] for d in r["dependents"]]) == ("1987-05-01", "1989-12-09", ["2017-03-03"])
    obj = {"dependents": [{"name": "Eli", "dob": "2017-03-03", "kind": "qualifying_relative"}]}
    assert about_me_problems("dependents", obj, MFJ, r) == []
    assert obj["dependents"][0]["kind"] == "qualifying_child"


def test_single_mom_is_not_a_relative_word():
    line = "I'm a single mom, head of household, born October 3, 1996. My son Jace, born July 1, 2020, lives with me."
    obj = {"dependents": [{"name": "Jace", "dob": "2020-07-01"}]}
    assert about_me_problems("dependents", obj, line, date_roles(line, False, False)) == []
    assert obj["dependents"][0]["kind"] == "qualifying_child"


def test_mother_is_a_relative():
    line = "Dependent Dora, my mother, born May 5, 1960."
    obj = {"dependents": [{"name": "Dora", "dob": "1960-05-05", "kind": "qualifying_child"}]}
    assert about_me_problems("dependents", obj, line, date_roles(line, True, True)) == []
    assert obj["dependents"][0]["kind"] == "qualifying_relative"


def test_bare_name_looks_back_to_sons():
    line = "Two sons: Theo born January 20, 2016, and Max born August 3, 2021."
    obj = {"dependents": [{"name": "Theo", "dob": "2016-01-20"}, {"name": "Max", "dob": "2021-08-03"}]}
    assert about_me_problems("dependents", obj, line, date_roles(line, True, True)) == []
    assert [d["kind"] for d in obj["dependents"]] == ["qualifying_child"] * 2


def test_me_as_dependent_is_a_problem():
    assert len(about_me_problems("dependents", {"dependents": [{"name": "Me", "dob": "1987-05-01"}]}, MFJ, date_roles(MFJ, False, False))) >= 2


def test_spouse_given_my_date_is_dropped():
    line = "I was born January 15, 1984; my wife was born March 22, 1986."
    obj = {"dob": "1984-01-15"}
    assert about_me_problems("spouse_me", obj, line, date_roles(line, False, False)) and "dob" not in obj


def test_unstated_relationship_is_a_problem():
    line = "Born May 5, 1990. Lena was born May 5, 2019, and lives with me."
    assert about_me_problems("dependents", {"dependents": [{"name": "Lena", "dob": "2019-05-05"}]}, line, date_roles(line, False, False))


def test_same_day_birth_dates_keep_both_roles():
    line = "Married filing jointly. Me: born May 1, 1987. Wife: born May 1, 1987."
    r = date_roles(line, False, False)
    assert (r["me"], r["spouse_me"], r["dependents"]) == ("1987-05-01", "1987-05-01", [])


def test_tax_add_dependent_guards_rule_17():
    from erastus.finance.taxes.tools import TOOLS
    by = {t.name: t for t in TOOLS}
    s = {}
    by["tax_start"].call({"filing_status": "mfj", "taxpayer_dob": "1987-05-01", "spouse_dob": "1989-12-09", "text": "Married filing jointly. Me: born 1987-05-01. Wife: born 1989-12-09. Our son Eli, born 2017-03-03, and my mother Dora, born 1960-05-05, live with us."}, s)
    add = by["tax_add_dependent"].call
    assert "error" in add({"name": "Me", "dob": "1987-05-01"}, s)
    assert "error" in add({"name": "Pat", "dob": "1989-12-09"}, s)
    assert "error" not in add({"name": "Eli", "dob": "2017-03-03", "relationship": "son", "kind": "qualifying_relative"}, s)
    assert "error" not in add({"name": "Dora", "dob": "1960-05-05", "relationship": "mother"}, s)
    assert [(d["name"], d["kind"]) for d in s["tax_facts"]["dependents"]] == [("Eli", "qualifying_child"), ("Dora", "qualifying_relative")]


def test_half_read_529_item_is_dropped_rule_18():
    line = "PA 529 college savings: my wife contributed 2,500.00 to Rose's account."
    out, problems = verify("pa", {"contributions_529": [{"owner": "spouse", "beneficiary": "Rose"}]}, line)
    assert out == {} and problems


def test_after_self_ends_at_spouse_date():
    line = "We're married filing jointly. I was born January 15, 1984; my wife was born March 22, 1986. Our three children: Nora born February 2, 2011."
    r = date_roles(line, False, False)
    assert line[r["after_self"]:].startswith(". Our three children")


def test_fully_read_rule_19():
    from erastus.finance.taxes.extract import fully_read, inventions
    used = [{"educator_expenses_taxpayer": 340.0}]
    assert fully_read(used, "I spent $340 of my own money on classroom supplies in 2025 and have the receipts.")
    assert not fully_read(used, "I spent $340 on supplies and two hundred on books.")
    assert not fully_read([{"gross_receipts": 41800.0}], "total gross receipts 41,800.00 (plus 800.00 in tips)")
    assert inventions(["a: 1100.0 is not in the text", "pa.contributions_529: an item without amount"]) == ["a: 1100.0 is not in the text"]


def test_date_inside_words_rule_5():
    assert coerce("me", {"dob": "spouse_me.dob: 1991-06-11"})[0] == {"dob": "1991-06-11"}
    assert coerce("me", {"dob": "1990-01-01 or 1991-06-11"})[0] == {}


def test_labels_rule_20():
    from erastus.finance.taxes.extract import label_problems as L
    it = "Property tax on my house and a lake cottage in Pennsylvania: 38,500.00. 1098 mortgage interest 9,000.00. Cash gifts to charity 2,000.00."
    assert L("deductions", {"real_estate_tax": 38500.0, "mortgage_interest": 9000.0, "charity_cash": 2000.0}, it)[1] == []
    assert L("deductions", {"real_estate_tax": 9000.0, "mortgage_interest": 38500.0}, it) == ({"mortgage_interest": 9000.0, "real_estate_tax": 38500.0}, [])
    church = "Our 2025 property tax bills (county, city and school) total 6,400.00. We gave 3,100.00 by check to our church."
    assert L("deductions", {"mortgage_interest": 6400.0, "real_estate_tax": 3100.0}, church) == ({"real_estate_tax": 6400.0, "charity_cash": 3100.0}, [])
    assert L("payments", {"federal_estimated": 500.0}, "I paid local estimated tax of 500.00.")[0] == {}  # two local fields: no move
    est = "I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total) and local estimated tax of 500.00."
    assert L("payments", {"federal_estimated": 1500.0}, est)[0] == {}
    assert L("payments", {"federal_estimated": 6000.0, "local_estimated_taxpayer": 500.0}, est)[1] == []
    assert L("business", {"supplies": 600.0, "advertising": 2100.0}, "Expenses: supplies 2,100.00; advertising 600.00.")[0] == {}


def test_every_amount_must_be_read_rule_10():
    from erastus.finance.taxes.extract import unread_amounts
    line = "Gross receipts 2,400.00. Expenses: supplies 3,900.00, advertising 400.00."
    assert unread_amounts([{"gross_receipts": 2400.0}], line) == [3900.0, 400.0]
    assert unread_amounts([{"gross_receipts": 2400.0, "supplies": 3900.0, "advertising": 400.0}], line) == []
    est = "I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total) and local estimated tax of 500.00."
    assert unread_amounts([{"federal_estimated": 6000.0, "local_estimated_taxpayer": 500.0}], est) == []
    told = "total gross receipts 41,800.00 (the two 1099-NECs plus 800.00 from small clients paid in cash)."
    assert unread_amounts([{"gross_receipts": 41800.0}], told) == []
    assert unread_amounts([{"gross_receipts": 5000.0}], "Receipts 5,000.00 (plus 300.00 in tips).") == [300.0]
    bills = "Property tax bills: county 2,000.00, city 1,400.00 and school 3,000.00."
    assert unread_amounts([{"real_estate_tax": 6400.0}], bills) == []


def test_checked_text_tools_rule_22():
    from erastus.finance.taxes.tools import TOOLS
    by = {t.name: t for t in TOOLS}
    s = {}
    by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1982-01-27", "text": "Single, born January 27, 1982, no dependents."}, s)
    by["tax_read_document"].call({"text": "W-2 from Erie Coke Works: box 1 wages 45,620.00; box 2 federal income tax withheld 3,100.00; box 16 state wages 45,620.00; box 18 local wages 45,620.00; box 19 local income tax 752.73; box 20 locality name ERIE CITY."}, s)
    biz = "Gross receipts 2,400.00. Expenses: supplies 3,900.00, advertising 400.00."
    assert "error" in by["tax_set_deductions"].call({"mortgage_interest": 9000}, s)
    assert "error" in by["tax_add_business"].call({"gross_receipts": 2400, "supplies": 400, "advertising": 3900, "text": biz}, s)
    assert "error" in by["tax_add_business"].call({"gross_receipts": 2500, "text": biz}, s)
    assert "businesses" not in s["tax_facts"]
    assert by["tax_add_business"].call({"gross_receipts": 2400, "text": biz}, s)["ok"]
    assert by["tax_compute"].call({}, s)["outcome"] == "needs_human"  # 3,900.00 and 400.00 never entered
    s2 = {}
    by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1982-01-27", "text": "Single, born January 27, 1982, no dependents."}, s2)
    assert by["tax_add_business"].call({"gross_receipts": 2400, "supplies": 3900, "advertising": 400, "text": biz}, s2)["ok"]
    assert not any(u.startswith("could not read") for u in s2["tax_facts"].get("unsupported_documents", []))
    est = "I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total)."
    assert "error" in by["tax_set_payments"].call({"federal_estimated": 1500, "text": est}, s2)
    assert by["tax_set_payments"].call({"federal_estimated": 6000, "text": est}, s2)["ok"]


def test_before_variants_keep_the_unchecked_tools():
    import importlib.util, sys as _s
    spec = importlib.util.spec_from_file_location("evalrun22", Path(__file__).resolve().parent.parent / "evals/harness/run.py")
    mod = importlib.util.module_from_spec(spec)
    _s.modules["evalrun22"] = mod
    spec.loader.exec_module(mod)
    for t in mod.V1_TOOLS:
        assert "text" not in t.required
        if t.name in ("tax_set_deductions", "tax_add_business", "tax_set_payments", "tax_add_529"):
            assert "text" not in t.parameters


def test_status_from_words_rule_23():
    from erastus.finance.taxes.extract import status_from_words, status_problems
    assert status_from_words("Single parent, head of household, born September 9, 1988.") == "hoh"
    assert status_from_words("We're married filing jointly.") == "mfj"
    assert status_from_words("Filing status mfj. Me: born March 1, 1958.") == "mfj"
    assert status_from_words("I'm not married. I file head of household.") == "hoh"
    assert status_from_words("I'm single, born March 14, 1993.") == "single"
    obj = {"filing_status": "single"}
    assert status_problems("status", obj, "Married filing jointly. Me: born May 1, 1987.") and obj == {}


def test_rule_24_counts_zeros_and_graduate():
    assert read_form("1098-T from Edinboro University (me, graduate student): box 1 6,600.00.")["facts"]["graduate"] is True
    assert "graduate" not in read_form("1098-T from Gannon (me, undergraduate): box 1 6,600.00.")["facts"]
    assert verify("f1098t_notes", {"aotc_years_claimed": 0}, "1098-T from X (me): box 1 5,000.00.")[0] == {}
    assert verify("f1098t_notes", {"aotc_years_claimed": 2}, "An education credit was claimed for me in 2 earlier years.")[0] == {"aotc_years_claimed": 2}
    out, problems = verify("dependents", {"dependents": [{"name": "Cal", "dob": "2014-03-03", "months_lived": 6}]}, "Cal, my son, born March 3, 2014.")
    assert out == {} and problems
    assert verify("deductions", {"student_loan_interest": 0.0, "charity_cash": 3100.0}, "We gave 3,100.00 to our church.") == ({"charity_cash": 3100.0}, [])


def test_bare_years_are_not_amounts_rule_25():
    assert not has_amounts("Married filing jointly, both born in 1991 (me April 12, 1991; my husband August 20, 1991).")
    assert has_amounts("I spent $340 on supplies in 2025.")
    assert verify("payments", {"local_estimated_taxpayer": 2025.0}, "I spent $340 on classroom supplies in 2025.")[0] == {}
    assert verify("payments", {"federal_estimated": 2025.0}, "I paid $2025 in federal estimated tax.")[0] == {"federal_estimated": 2025.0}
    assert coerce("dependents", {"dependents": [{"name": "Cal", "months_lived": "12 months"}]})[0] == {"dependents": [{"name": "Cal", "months_lived": 12}]}


def test_plain_amounts_count_rule_26():
    from erastus.finance.taxes.extract import fully_read, unread_amounts
    assert unread_amounts([], "I gave 500 to our church.") == [500.0]
    assert unread_amounts([], "Our two children, ages 10 and 8, lived with us.") == []
    assert unread_amounts([], "1098 mortgage interest statement, two 1099-NECs, PA 529 plan; I worked 400 hours.") == []
    assert fully_read([], "Our two children, ages 10 and 8, lived with us.")
    assert not fully_read([], "I gave five hundred to church.")


def test_checked_tools_report_a_moved_amount_rule_27():
    from erastus.finance.taxes.tools import TOOLS
    by = {t.name: t for t in TOOLS}
    s = {}
    by["tax_start"].call({"filing_status": "mfj", "taxpayer_dob": "1980-06-30", "spouse_dob": "1982-02-14", "text": "Married filing jointly. Me: born June 30, 1980. Wife: born February 14, 1982. No dependents."}, s)
    line = "Our 2025 property tax bills (county, city and school) total 6,400.00. We gave 3,100.00 by check to our church."
    r = by["tax_set_deductions"].call({"mortgage_interest": 6400, "real_estate_tax": 3100, "text": line}, s)
    assert "error" in r and "belongs under real_estate_tax" in r["error"]
    assert "deductions" not in s["tax_facts"]
    assert by["tax_set_deductions"].call({"real_estate_tax": 6400, "charity_cash": 3100, "text": line}, s)["ok"]


def test_slash_dates_and_spouse_by_nearest_word_rule_16():
    from erastus.finance.taxes.extract import about_me_plan, date_roles
    assert date_roles("Married filing jointly. Me: born 2/16/2002. Spouse: born May 2, 1998.", False, False)["me"] == "2002-02-16"
    r = date_roles("My wife and I file a joint return. I was born 5/12/2001 and my wife was born March 25, 1968.", False, False)
    assert (r["me"], r["spouse_me"]) == ("2001-05-12", "1968-03-25")
    assert ("status", None) in about_me_plan("My wife and I file a joint return. I was born 5/12/2001.", False, False)


def test_about_me_coverage_rules_28_29():
    from erastus.finance.taxes.extract import about_me_coverage
    assert about_me_coverage("I'm unmarried, head of household. My son Hope was born 1/26/2009.", 0)
    assert about_me_coverage("Single. I was born in 1985 and my birthday is in spring.", 0)[0].startswith("a date in the text was not read")
    assert about_me_coverage("Married filing jointly, both born in 1991 (me April 12, 1991; my husband August 20, 1991).", 0) == []
    assert about_me_coverage("Married filing jointly. Me: born 1980-06-30. Nobody can claim me as a dependent. No children.", 0) == []
    assert about_me_coverage("My son Hope was born 1/26/2009.", 1) == []


def test_counts_must_be_stated_rule_30():
    from erastus.finance.taxes.extract import verify
    line = "box 8 at least half-time checked. I've never claimed an education credit and have no drug felony."
    obj, problems = verify("f1098t_notes", {"aotc_years_claimed": 7}, line)
    assert "aotc_years_claimed" not in obj and problems
    assert verify("f1098t_notes", {"aotc_years_claimed": 0}, line)[0] == {"aotc_years_claimed": 0}
    line = "Dependent Cal, my son, born March 3, 2014, lived with me all year, has an SSN."
    assert verify("dependents", {"dependents": [{"name": "Cal", "dob": "2014-03-03", "months_lived": 12}]}, line)[0]["dependents"][0]["months_lived"] == 12
    assert verify("dependents", {"dependents": [{"name": "Cal", "dob": "2014-03-03", "months_lived": 7}]}, line)[1]


def test_label_after_amount_rule_31():
    from erastus.finance.taxes.extract import label_problems
    obj, problems = label_problems("business", {"supplies": 1920, "advertising": 337}, "For my side business I spent $1,920.00 on supplies and 337 on advertising.")
    assert problems == [] and obj == {"supplies": 1920, "advertising": 337}


def test_small_labeled_amounts_count_rule_32():
    from erastus.finance.taxes.extract import unread_amounts
    line = "Gross receipts 2,400.00. Expenses: supplies 300.00, advertising 70."
    assert unread_amounts([{"gross_receipts": 2400, "supplies": 300}], line) == [70.0]
    assert unread_amounts([{"gross_receipts": 2400, "supplies": 300, "advertising": 70}], line) == []
    assert unread_amounts([{}], "Our two children, ages 10 and 8, lived with us.") == []
    assert unread_amounts([{"educator_expenses_taxpayer": 50}], "As a teacher I bought 70 of classroom supplies.") == [70.0]


def test_repeated_summands_rule_10():
    from erastus.finance.taxes.extract import unread_amounts, verify
    line = "IRS estimated payments: 246 in April, 246 in June, $246.00 in September and $246 in January."
    assert verify("payments", {"federal_estimated": 984}, line)[0] == {"federal_estimated": 984}
    assert unread_amounts([{"federal_estimated": 984}], line) == []


def test_owner_from_the_words_before_the_amount_rule_33():
    from erastus.finance.taxes import tools as T
    from erastus.finance.taxes.extract import owner_problems
    one = "I put 6,995.00 into Owen's PA 529 account."
    _, problems = owner_problems("pa", {"contributions_529": [{"owner": "spouse", "beneficiary": "Owen", "amount": 6995}]}, one)
    assert problems
    both = "PA 529 for Owen: I contributed $1,200 and my wife contributed 900.00."
    good = {"contributions_529": [{"owner": "taxpayer", "beneficiary": "Owen", "amount": 1200}, {"owner": "spouse", "beneficiary": "Owen", "amount": 900}]}
    assert owner_problems("pa", good, both) == (good, [])
    assert owner_problems("business", {"owner": "spouse", "gross_receipts": 5000}, "I run a side business. Gross receipts 5,000.00.")[1]
    tool = next(t for t in T.TOOLS if t.name == "tax_add_529")
    out = tool.handler({"owner": "spouse", "beneficiary": "Owen", "amount": 6995, "text": one}, {})
    assert "error" in out


def test_shipped_tools_check_the_household_against_the_words_rule_34():
    from erastus.finance.taxes.tools import TOOLS
    by = {t.name: t for t in TOOLS}
    start, add = by["tax_start"].call, by["tax_add_dependent"].call
    words = "My wife and I file a joint return. I was born 5/12/2001 and my wife was born March 25, 1968. Our kids: Sam (born July 23, 2015) and Ivy (born 2019-02-02)."
    base = {"filing_status": "mfj", "taxpayer_dob": "2001-05-12", "spouse_dob": "1968-03-25", "text": words}
    assert "error" in start({k: v for k, v in base.items() if k != "text"}, {})
    assert "says mfj" in start({**base, "filing_status": "single"}, {})["error"]
    assert "error" in start({**base, "taxpayer_dob": "1968-03-25", "spouse_dob": "2001-05-12"}, {})
    assert "error" in start({**base, "text": words.replace("5/12/2001", "in 2001")}, {})
    s = {}
    assert start(base, s)["ok"]
    assert "error" in add({"name": "Sam", "dob": "2015-07-24"}, s)
    assert "error" in add({"name": "Samuel", "dob": "2015-07-23"}, s)
    assert add({"name": "Sam", "dob": "2015-07-23"}, s)["ok"]
    by["tax_read_document"].call({"text": "W-2 from Acme: box 1 wages 40,000.00; box 16 state wages 40,000.00; box 18 local wages 40,000.00."}, s)
    assert by["tax_compute"].call({}, s)["outcome"] == "needs_human"  # Ivy is in the words and was never added
    assert add({"name": "Ivy", "dob": "2019-02-02"}, s)["ok"]
    assert by["tax_compute"].call({}, s)["outcome"] != "needs_human"
    s2 = {}
    assert start({"filing_status": "hoh", "taxpayer_dob": "1990-02-10", "text": "Head of household, born February 10, 1990. My daughter lives with me."}, s2)["ok"]
    by["tax_read_document"].call({"text": "W-2 from Acme: box 1 wages 30,000.00; box 16 state wages 30,000.00; box 18 local wages 30,000.00."}, s2)
    assert by["tax_compute"].call({}, s2)["outcome"] == "needs_human"  # a child is named and none was added


def test_1098t_answers_are_checked_rule_34():
    from erastus.finance.taxes.tools import TOOLS
    by = {t.name: t for t in TOOLS}
    s = {}
    by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "2004-01-01", "text": "Single, born 2004-01-01."}, s)
    form = "1098-T from Penn State Behrend (me as the student): box 1 5,000.00; box 8 at least half-time checked."
    read = by["tax_read_document"].call
    assert "error" in read({"text": form, "aotc_years_claimed": 7}, s)
    assert "error" in read({"text": form, "aotc_years_claimed": 7, "answers": "I've never claimed an education credit."}, s)
    assert read({"text": form, "aotc_years_claimed": 1, "answers": "I claimed it once, in 2024."}, s)["ok"]
    assert s["tax_facts"]["f1098t"][0]["aotc_years_claimed"] == 1
    # rule 39: the flow note_rest asks for, read first and then again with the answers, is one 1098-T
    s = {}
    by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "2004-01-01", "text": "Single, born 2004-01-01."}, s)
    assert "note_rest" in read({"text": form}, s)
    assert read({"text": form, "aotc_years_claimed": 1, "answers": "I claimed it once, in 2024."}, s)["saved"] == "f1098t answers"
    assert len(s["tax_facts"]["f1098t"]) == 1 and s["tax_facts"]["f1098t"][0]["aotc_years_claimed"] == 1


def test_payment_labels_need_a_payment_word_rule_36():
    from erastus.finance.taxes.extract import label_problems, verify
    salt = "Property tax on my house and a lake cottage in Pennsylvania: 38,500.00. 1098 mortgage interest 9,000.00. Cash gifts to charity 2,000.00."
    for kind, obj, line in [("payments", {"pa_estimated": 38500}, salt),
                            ("payments", {"federal_estimated": 2000}, "I paid 2,000.00 in federal student loan interest."),
                            ("deductions", {"charity_cash": 4280}, "IRS estimated payments: $1,070.00 in April, 1,070 in June, 1,070.00 in September and $1,070 in January.")]:
        o, p = verify(kind, obj, line)
        o, p2 = label_problems(kind, o, line)
        assert o == {} and p + p2, (kind, obj)
    est = "IRS estimated payments: $1,070.00 in April, 1,070 in June, 1,070.00 in September and $1,070 in January."
    assert label_problems("payments", {"federal_estimated": 4280}, est) == ({"federal_estimated": 4280}, [])
    assert label_problems("payments", {"local_estimated_taxpayer": 500}, "I paid local estimated tax of 500.00.")[1] == []


def test_mine_or_my_spouses_field_rule_33():
    from erastus.finance.taxes.extract import owner_problems
    line = "I paid local estimated tax of 500.00 and my husband paid 300.00."
    assert owner_problems("payments", {"local_estimated_taxpayer": 500, "local_estimated_spouse": 300}, line)[1] == []
    obj, problems = owner_problems("payments", {"local_estimated_spouse": 500, "local_estimated_taxpayer": 300}, line)
    assert obj == {} and len(problems) == 2


def test_spec_rows_rules_30_32_33_35_36():
    from erastus.finance.taxes import extract as X
    assert not X.count_stated("months_lived", 2, "ivy was born december 2, 2019 and lived with us.")
    two = "I gave 500 to church and 500 to the food bank."
    assert X.unread_amounts([{"charity_cash": 500}], two) == [500]
    assert X.unread_amounts([{"charity_cash": 1000}], two) == []
    assert X.label_problems("deductions", {"charity_cash": 1500}, "I gave 1,000 to church. I paid 500 in federal estimated tax.")[0] == {}
    assert X.label_problems("payments", {"pa_estimated": 800}, "My Pennsylvania employer withheld tax and I paid 800 in local estimated tax.")[0] == {}


def test_code_reads_a_plainly_labeled_line_rule_37():
    from erastus.finance.taxes.extract import agrees, code_reading
    assert code_reading("I spent $340 of my own money on classroom supplies in 2025 and have the receipts.") == ("deductions", {"educator_expenses_taxpayer": 340})
    assert code_reading("Property tax on my house and a lake cottage in Pennsylvania: 38,500.00. 1098 mortgage interest 9,000.00. "
                        "Cash gifts to charity 2,000.00.") == ("deductions", {"real_estate_tax": 38500, "mortgage_interest": 9000, "charity_cash": 2000})
    assert code_reading("I started selling handmade furniture on the side in 2025. Gross receipts 2,400.00. Expenses: supplies 3,900.00, "
                        "advertising 400.00. All money I put in is at risk and I run it to make a profit.") == ("business", {"gross_receipts": 2400, "supplies": 3900, "advertising": 400})
    assert code_reading("My wife spent 250 on classroom supplies.") == ("deductions", {"educator_expenses_spouse": 250})
    for line in ["I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total) and local estimated tax of 500.00.",
                 "I spent 300 on classroom supplies but the school reimbursed me.",
                 "I gave 500 to church and paid 800 in federal estimated tax.",
                 "Church 500, church 300.",
                 "PA 529: I put 2,000.00 into Rose's account.",
                 "I drove 3,200 business miles. Gross receipts 9,000.00.",
                 "My husband sells crafts: gross receipts 2,000.00, supplies 300.00.",
                 "In 2024 I gave 500 to church.",
                 "I gave five hundred to church and 200 to the food bank."]:
        assert code_reading(line) is None, line
    reading = ("deductions", {"charity_cash": 500})
    assert agrees(reading, []) and agrees(reading, [("deductions", {"charity_cash": 500})])
    assert not agrees(reading, [("deductions", {"charity_cash": 400})])
    assert not agrees(reading, [("payments", {"federal_estimated": 500})])


def test_plain_amount_before_a_comma_counts_rule_32():
    from erastus.finance.taxes.extract import unread_amounts
    assert unread_amounts([], "Church 500, church 300.") == [500, 300]
    assert unread_amounts([], "I gave 12,345.00 in all.") == [12345]


def test_form_numbers_only_beside_form_words_rule_32():
    from erastus.finance.taxes.extract import unread_amounts
    assert unread_amounts([], "Side business: revenue 1,684.00; supplies 529; ads $342.00.") == [1684, 529, 342]
    assert unread_amounts([], "I gave 529 to church.") == [529]
    for line in ["I got two 1099 forms.", "I file a 1040 every year.", "Form 709 was filed.", "1098 mortgage interest statement"]:
        assert unread_amounts([], line) == [], line


def test_shipped_errors_offer_the_code_reading_rule_37():
    from erastus.finance.taxes import tools as T
    tool = next(t for t in T.TOOLS if t.name == "tax_set_deductions")
    session: dict = {}
    out = tool.handler({"charity_cash": 340, "text": "I spent $340 of my own money on classroom supplies in 2025 and have the receipts."}, session)
    assert out["error"].endswith("By its labels the text reads as tax_set_deductions educator_expenses_taxpayer=340.")
    assert "deductions" not in (session.get("facts") or {})


def test_amount_use_and_business_words_rule_38():
    from erastus.finance.taxes.extract import amount_use_problems, label_problems
    line = "1098 mortgage interest 9,000.00."
    assert amount_use_problems([("deductions", {"mortgage_interest": 9000})], line) == []
    assert amount_use_problems([("deductions", {"mortgage_interest": 9000}), ("business", {"interest_mortgage": 9000})], line)
    assert amount_use_problems([("deductions", {"mortgage_interest": 1098})], line)
    assert label_problems("business", {"interest_mortgage": 9000}, line) == ({}, ["business: a business is not in the text"])
    q = "I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total) and local estimated tax of 500.00."
    assert amount_use_problems([("payments", {"federal_estimated": 6000, "local_estimated_taxpayer": 500})], q) == []
    assert amount_use_problems([("payments", {"federal_estimated": 7500})], q)  # a per-period amount is never a summand
    g = "Total gross receipts 41,800.00 (the two 1099-NECs plus 800.00 from small clients paid in cash)."
    assert amount_use_problems([("business", {"gross_receipts": 42600})], g)  # nor is an explanation of a total
    assert amount_use_problems([("deductions", {"charity_cash": 984})], "246 to church, 246 to church, 246 to church and 246 to church.") == []
    m = "Dependent Dora, my mother, born May 5, 1960, lived with me 12 months, has an SSN."
    assert amount_use_problems([("business", {"other": 12})], m)


def test_small_amount_five_words_from_its_label_rule_32():
    from erastus.finance.taxes.extract import amount_use_problems, unread_amounts
    line = "I teach and spent 78 of my own money on classroom supplies in 2025."
    assert unread_amounts([], line) == [78]
    assert amount_use_problems([("deductions", {"educator_expenses_taxpayer": 78})], line) == []


def test_forms_come_only_through_code_rule_39():
    from erastus.finance.taxes import tools as T
    by = {t.name: t for t in T.TOOLS}
    assert not set(T.MANUAL_FORM_TOOLS) & set(by)
    assert set(T.MANUAL_FORM_TOOLS) <= {t.name for t in T.ALL_TOOLS}  # kept for the frozen v0 and v1 evals
    assert "tax_add_w2" not in (ROOT / "src/erastus/finance/taxes/SKILL.md").read_text()
    # pa-sp-partial on the 1.7B v4 run: one W-2 entered twice was a prepared return with doubled wages
    s = {}
    assert by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1991-04-12", "text": "Single, born April 12, 1991."}, s)["ok"]
    w2 = "W-2 from Pizza Barn: box 1 wages 21,020.00; box 2 federal income tax withheld 400.00; box 16 state wages 21,020.00."
    assert by["tax_read_document"].call({"text": w2}, s)["saved"] == "w2"
    again = by["tax_read_document"].call({"text": w2}, s)
    assert again["saved"] == "nothing" and "already read" in again["note"]
    assert len(s["tax_facts"]["w2"]) == 1
    assert by["tax_compute"].call({}, s)["key_lines"]["f1040.11a"] == 21020
    # a form code cannot read is noted, and the return stops for a person
    assert "error" in by["tax_read_document"].call({"text": "my pay stub says 500"}, s)
    by["tax_note_document"].call({"document": "pay stub"}, s)
    assert by["tax_compute"].call({}, s)["outcome"] == "needs_human"


def test_a_yes_is_stated_not_negated_rule_41():
    from erastus.finance.taxes import tools as T
    from erastus.finance.taxes.extract import states_true
    for key, text, want in [("can_be_claimed", "Nobody can claim me as a dependent.", False),
                            ("can_be_claimed", "I claim my two sons.", False),
                            ("can_be_claimed", "My parents claim me as a dependent.", True),
                            ("blind", "I am not blind.", False), ("blind", "I am blind.", True),
                            ("full_time_student", "He is a full-time student and is not working.", True),
                            ("felony_drug", "I have no drug felony.", False)]:
        assert states_true(key, text) is want, (key, text)
    by = {t.name: t for t in T.TOOLS}
    words = ("Single parent, head of household, born September 9, 1988. Two sons live with me all year, "
             "both with SSNs: Theo born January 20, 2016, and Max born August 3, 2021.")
    s = {}
    assert by["tax_start"].call({"filing_status": "hoh", "taxpayer_dob": "1988-09-09", "text": words,
                                 "taxpayer_can_be_claimed": True, "taxpayer_blind": True}, s)["ok"]
    assert s["tax_facts"]["taxpayer"] == {"dob": "1988-09-09"}
    dep = {"name": "Theo", "dob": "2016-01-20", "text": words}
    assert by["tax_add_dependent"].call({**dep, "full_time_student": True, "has_ssn": False}, s)["ok"]
    assert s["tax_facts"]["dependents"][0] == {"name": "Theo", "dob": "2016-01-20"}
    assert "error" in by["tax_add_dependent"].call({"name": "Max", "dob": "2021-08-03", "text": words, "months_lived_with_you": 6}, s)


def test_nothing_the_person_wrote_is_left_out_rule_42():
    from erastus.finance.taxes import tools as T
    by = {t.name: t for t in T.TOOLS}
    about = "Single, born 1990-01-01."
    w2 = "W-2 from Acme: box 1 wages 33,820.00; box 16 state wages 33,820.00."

    def run(words, calls):
        s = {"person_words": [words], "words_required": True}
        assert by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1990-01-01", "text": about}, s)["ok"]
        for name, args in calls:
            assert "error" not in by[name].call(args, s), (name, args)
        return by["tax_compute"].call({}, s)

    out = run(f"{about}\n{w2}\nI paid local estimated tax of 500.00.", [("tax_read_document", {"text": w2})])
    assert out["outcome"] == "needs_human" and any("500.00" in f for f in out["flags"])
    gift = "1098 from Erie Bank: box 1 mortgage interest 9,000.00. I also gave 500.00 to my church."
    words = f"{about}\n{w2}\n{gift}"
    read = [("tax_read_document", {"text": w2}), ("tax_read_document", {"text": gift})]
    assert run(words, read)["outcome"] == "needs_human"  # the also_says gift was never entered
    entered = read + [("tax_set_deductions", {"text": "I also gave 500.00 to my church.", "charity_cash": 500})]
    assert run(words, entered)["outcome"] != "needs_human"
    kid = "My son Sam was born 2016-01-20 and lives with me."
    assert run(f"{about}\n{w2}\n{kid}", read[:1])["outcome"] == "needs_human"
    assert run(f"{about}\n{w2}", read[:1])["outcome"] != "needs_human"


def test_a_reworded_text_gets_the_closest_real_line_rule_40():
    from erastus.finance.taxes import tools as T
    by = {t.name: t for t in T.TOOLS}
    line = ("Single parent, head of household, born September 9, 1988. Two sons live with me all year, both with SSNs: "
            "Theo born January 20, 2016, and Max born August 3, 2021.")
    s = {"person_words": [line + "\nW-2 from Lake Erie Logistics Co (mine): box 1 wages 33,820.00."], "words_required": True}
    start = {"filing_status": "head_of_household", "taxpayer_dob": "1988-09-09",
             "text": "I am a single parent, head of household, born September 9, 1988."}
    out = by["tax_start"].call(start, s)
    assert repr(line) in out["error"]
    assert by["tax_start"].call({**start, "text": line}, s)["ok"]
    assert s["tax_facts"]["filing_status"] == "hoh"


def test_one_form_per_read_rule_43():
    from erastus.finance.taxes import tools as T
    by = {t.name: t for t in T.TOOLS}
    a = "W-2 from UPMC Hamot (mine): box 1 wages 61,240.00; box 2 federal income tax withheld 5,200.00."
    b = "W-2 from Erie Insurance (my spouse's): box 1 wages 43,530.00; box 2 federal income tax withheld 3,900.00."
    s = {"person_words": [f"{a}\n{b}"], "words_required": True}
    read = by["tax_read_document"]
    assert read.call({"text": a}, s)["ok"] and read.call({"text": b}, s)["ok"]
    for both in (f"{a}\n{b}", f"{a} {b}"):  # the 1.7B v4 mfj-two-earners-1-child call, on two lines or one
        out = read.call({"text": both}, {"person_words": [both], "words_required": True})
        assert "one tax_read_document call per form" in out["error"]
        assert "one tax_read_document call per form" in read.call({"text": both}, s)["error"]
    assert read.call({"text": "  " + a.upper().replace(" ", "  ")}, {**s, "words_required": False})["saved"] == "nothing"
    assert [w["box1"] for w in s["tax_facts"]["w2"]] == [61240, 43530]
    twice = read_form("W-2 from A: box 1 wages 10.00; box 2 federal income tax withheld 1.00; box 1 wages 20.00.")
    assert "W-2 box 1 given twice" in twice["problems"]


def test_starting_keeps_what_was_read_rule_44():
    from erastus.finance.taxes import tools as T
    by = {t.name: t for t in T.TOOLS}
    about = "Single, born 1990-01-01."
    w2 = "W-2 from Acme: box 1 wages 33,820.00; box 16 state wages 33,820.00."
    s = {"person_words": [f"{about}\n{w2}"], "words_required": True}
    assert by["tax_read_document"].call({"text": w2}, s)["ok"]  # the 8B v4 single-w2-low order: form first
    assert by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1990-01-01", "text": about}, s)["ok"]
    assert [w["box1"] for w in s["tax_facts"]["w2"]] == [33820]
    assert by["tax_compute"].call({}, s)["key_lines"]["f1040.11a"] == 33820
    mfj = "Married filing jointly. Me: born May 1, 1987. My husband: born December 9, 1989."
    s = {"person_words": [f"{mfj}\n{about}"], "words_required": True}
    assert by["tax_start"].call({"filing_status": "mfj", "taxpayer_dob": "1987-05-01", "spouse_dob": "1989-12-09", "text": mfj}, s)["ok"]
    assert by["tax_start"].call({"filing_status": "single", "taxpayer_dob": "1990-01-01", "text": about}, s)["ok"]
    assert "spouse" not in s["tax_facts"]
