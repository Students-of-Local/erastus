"""Seeded generator of invented tax year 2025 returns for Erie, PA residents (docs/EVALS.md, Scale).

`make(seed)` returns one case in the evals/tax/cases format. The same seed always gives the same
case. Every person, employer and amount is invented. `expected` comes from the engine on `facts`;
the engine itself is checked against OpenTaxSolver and IRS examples by the test suite, so these
cases test reading (documents to facts), not arithmetic.

Wording varies on purpose: each fact has several phrasings, date styles and money styles, the way
people write them, so a reader that only fits the 36 hand cases fails here.
"""

from __future__ import annotations

import random
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "evals/tax"), str(ROOT / "tools")]
import make_cases as MC  # noqa: E402
from erastus.finance.taxes.engine import compute  # noqa: E402

MONTHS = MC.MONTHS
KIDS = ["Ava", "Ben", "Cora", "Dane", "Eli", "Faye", "Gus", "Hope", "Ivy", "Jude", "Kai", "Lena", "Max", "Nora",
        "Owen", "Pia", "Quinn", "Rose", "Sam", "Tess", "Uma", "Vic", "Wren", "Zoe"]
ADULTS = [("mother", "Dora"), ("father", "Walt"), ("aunt", "Edna"), ("grandmother", "Ruth"), ("uncle", "Hal")]
EMPLOYERS = ["Bayfront Diner LLC", "Erie Bolt", "Lake Shore Health", "Presque Isle Engineering Inc", "Peach Street Grocers",
             "Harbor Marina", "Millcreek Mall Retail LLC", "Gannon University", "Erie School District", "Keystone Tool and Die",
             "Lakeview Logistics", "Bayside Credit Union", "North Coast Brewing", "Perry Square Dental"]
BANKS = ["Keystone Savings Bank", "Erie Federal Credit Union", "Marquette Savings", "Northwest Bank", "Ally Bank"]
SCHOOLS = ["Penn State Behrend", "Gannon University", "Mercyhurst University", "Erie County Community College", "Edinboro University"]
WORDS = {1: "One", 2: "Two", 3: "Three"}


def _date(d: date, r: random.Random) -> str:
    style = r.randrange(4)
    if style == 0:
        return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"
    if style == 1:
        return d.isoformat()
    if style == 2:
        return f"{MONTHS[d.month - 1][:3]} {d.day}, {d.year}"
    return f"{d.month}/{d.day}/{d.year}"


def _money(x: int, r: random.Random) -> str:
    return r.choice([f"{x:,.2f}", f"${x:,.2f}", f"${x:,}", f"{x:,}"])


def _dob(r: random.Random, lo: int, hi: int) -> date:
    return date(r.randint(lo, hi), r.randint(1, 12), r.randint(1, 28))


def _about_me(r, status, me, sp, kids, rel):
    """One about-me paragraph and the dependents' facts."""
    d = lambda x: _date(x, r)  # noqa: E731
    deps, parts = [], []
    spouse_word = r.choice(["wife", "husband", "spouse"])
    if status == "single":
        parts.append(r.choice([f"Single, born {d(me)}.", f"I'm single, born {d(me)}.", f"Not married. I was born {d(me)}.",
                               f"Filing status single. Me: born {d(me)}.", f"I file single. My birthday is {d(me)}.",
                               f"Single filer, date of birth {d(me)}."]))
    elif status == "hoh":
        parts.append(r.choice([f"I'm not married. I file head of household. Born {d(me)}.",
                               f"Single parent, head of household, born {d(me)}.",
                               f"I'm unmarried, head of household, born {d(me)}.", f"Filing status hoh. Me: born {d(me)}.",
                               f"Head of household filer, born {d(me)}. I'm divorced and pay all the costs of our home."]))
    else:
        parts.append(r.choice([f"Married filing jointly. Me: born {d(me)}. {spouse_word.capitalize()}: born {d(sp)}.",
                               f"We're married filing jointly. I was born {d(me)}; my {spouse_word} was born {d(sp)}.",
                               f"Filing status mfj. Me: born {d(me)}. Spouse: born {d(sp)}.",
                               f"My {spouse_word} and I file a joint return. I was born {d(me)} and my {spouse_word} was born {d(sp)}.",
                               f"Married, filing jointly. My date of birth is {d(me)}; my {spouse_word}'s is {d(sp)}."]))
    us = "us" if status == "mfj" else "me"
    if kids:
        style = r.randrange(5)
        if style == 0 and len(kids) > 1:
            listed = ", ".join(f"{n} born {d(b)}" for n, b, _ in kids)
            parts.append(f"{WORDS[len(kids)]} kids live with {us} all year, all with SSNs: {listed}.")
            deps += [{"name": n, "dob": b.isoformat()} for n, b, _ in kids]
        elif style == 1:
            for n, b, rl in kids:
                parts.append(f"My {rl} {n} was born {d(b)}, has an SSN and lived with {us} all year.")
                deps.append({"name": n, "dob": b.isoformat(), "relationship": rl})
        elif style == 3:
            listed = " and ".join(f"{n} (born {d(b)})" for n, b, _ in kids)
            parts.append(f"Our {'kids' if len(kids) > 1 else 'kid'}: {listed}. {'They all live' if len(kids) > 1 else 'Lives'} with {us} all year and {'have SSNs' if len(kids) > 1 else 'has an SSN'}.")
            deps += [{"name": n, "dob": b.isoformat()} for n, b, _ in kids]
        elif style == 4:
            listed = ", ".join(f"my {rl} {n}, born {d(b)}" for n, b, rl in kids)
            parts.append(f"Living with {us} all year, each with an SSN: {listed}.")
            deps += [{"name": n, "dob": b.isoformat(), "relationship": rl} for n, b, rl in kids]
        else:
            for n, b, rl in kids:
                parts.append(f"Dependent {n}, my {rl}, born {d(b)}, lived with {us} 12 months, has an SSN.")
                deps.append({"name": n, "dob": b.isoformat(), "relationship": rl, "months_lived": 12, "ssn_valid": True})
    if rel:
        rl, n, b = rel
        parts.append(f"Dependent {n}, my {rl}, born {d(b)}, lived with {us} 12 months, has an SSN.")
        deps.append({"name": n, "dob": b.isoformat(), "relationship": rl, "months_lived": 12, "ssn_valid": True,
                     "kind": "qualifying_relative"})
    if not kids and not rel:
        parts.append(r.choice(["No dependents.", "No kids.", "Nobody can claim me as a dependent. No children."]))
    parts.append(r.choice([MC.ERIE, "We live and work in Erie." if status == "mfj" else "I live and work in the City of Erie.",
                           "I live in the City of Erie, Pennsylvania, all year, and I work in Erie."]))
    return " ".join(parts), deps


def make(seed: int) -> dict:
    r = random.Random(seed)
    status = r.choices(["single", "mfj", "hoh"], [4, 4, 2])[0]
    me = _dob(r, 1950, 2002)
    sp = _dob(r, 1950, 2002) if status == "mfj" else None
    n_kids = {"single": 0, "mfj": r.choice([0, 0, 1, 2, 3]), "hoh": r.choice([1, 1, 2, 3])}[status]
    names = r.sample(KIDS, n_kids)
    kids = [(n, _dob(r, 2009, 2024), r.choice(["son", "daughter"])) for n in names]
    rel = None
    if status == "hoh" and r.random() < 0.15:
        rl, n = r.choice(ADULTS)
        rel = (rl, n, _dob(r, 1940, 1965))
    about, deps = _about_me(r, status, me, sp, kids, rel)
    facts = {"filing_status": status, "taxpayer": {"dob": me.isoformat()}}
    if sp:
        facts["spouse"] = {"dob": sp.isoformat()}
    if deps:
        facts["dependents"] = deps
    lines = [about]

    owners = ["taxpayer"] + (["spouse"] if sp and r.random() < 0.7 else [])
    for owner in owners:
        for _ in range(r.choice([1, 1, 1, 2])):
            wages = r.randrange(4000, 140000, 10)
            fed = int(wages * r.choice([0, 0.04, 0.08, 0.12]))
            w, t = MC.w2(r.choice(EMPLOYERS), wages, fed, deferral=r.choice([0, 0, 0, 2000, 6000]), owner=owner,
                         lst=r.choice([52, 52, 0]))
            facts.setdefault("w2", []).append(w)
            lines.append(t)

    if r.random() < 0.25:
        f, t = MC.i1099(r.choice(BANKS), r.randrange(110, 6000))
        facts.setdefault("f1099int", []).append(f)
        lines.append(t)
    if r.random() < 0.1:
        amt = r.randrange(800, 9000)
        facts.setdefault("f1099g", []).append({"payer": "PA Department of Labor and Industry", "box1": amt})
        lines.append(f"1099-G from PA Department of Labor and Industry: box 1 unemployment compensation {MC.m(amt)}.")
    if r.random() < 0.12:
        amt = r.randrange(200, 2500)
        facts.setdefault("deductions", {})["student_loan_interest"] = amt
        lines.append(f"1098-E from {r.choice(['Nelnet', 'MOHELA', 'Aidvantage'])}: box 1 student loan interest {MC.m(amt)}.")
    if r.random() < 0.1:
        school, box1 = r.choice(SCHOOLS), r.randrange(2000, 12000, 100)
        grad = r.random() < 0.3
        t = {"student": "taxpayer", "school": school, "box1": box1}
        if grad:
            t["graduate"] = True
            lines.append(f"1098-T from {school} (me, graduate student): box 1 {MC.m(box1)}.")
        else:
            t.update({"half_time": True, "aotc_years_claimed": 0})
            lines.append(f"1098-T from {school} (me as the student): box 1 payments received for qualified tuition {MC.m(box1)}; "
                         "box 8 at least half-time checked. I've never claimed an education credit and have no drug felony.")
        facts["f1098t"] = [t]

    if r.random() < 0.2:  # itemized deductions in free text
        ded = facts.setdefault("deductions", {})
        mort, prop, gift = r.randrange(3000, 20000), r.randrange(1500, 9000), r.randrange(200, 5000)
        ded.update({"mortgage_interest": mort, "real_estate_tax": prop, "charity_cash": gift})
        we = "We" if status == "mfj" else "I"
        lines.append(f"1098 mortgage interest statement: box 1 mortgage interest {MC.m(mort)}. " + r.choice([
            f"Our 2025 property tax bills (county, city and school) total {_money(prop, r)}. {we} gave {_money(gift, r)} by check to our church.",
            f"Property tax on the house: {_money(prop, r)}. Cash gifts to charity {_money(gift, r)}.",
            f"{we} paid {_money(prop, r)} in real estate taxes and donated {_money(gift, r)} to charities.",
            f"School and county property taxes: {_money(prop, r)}. Donations to the food bank and church: {_money(gift, r)}."]))
    if r.random() < 0.08:
        amt = r.randrange(50, 600)
        facts.setdefault("deductions", {})["educator_expenses_taxpayer"] = amt
        lines.append(r.choice([f"I teach and spent {_money(amt, r)} of my own money on classroom supplies in 2025.",
                               f"As a teacher I bought {_money(amt, r)} of classroom supplies.",
                               f"Classroom supplies I paid for myself as a teacher: {_money(amt, r)}."]))
    if facts.get("dependents") and r.random() < 0.15:
        kid = r.choice([d for d in facts["dependents"] if d.get("kind") != "qualifying_relative"] or [None])
        if kid:
            amt = r.randrange(500, 8000)
            facts["pa"] = {"contributions_529": [{"owner": "taxpayer", "beneficiary": kid["name"], "amount": amt}]}
            if sp and r.random() < 0.4 and any(w.get("owner") == "spouse" for w in facts["w2"]):
                amt2 = r.randrange(500, 8000)
                facts["pa"]["contributions_529"].append({"owner": "spouse", "beneficiary": kid["name"], "amount": amt2})
                lines.append(f"PA 529 for {kid['name']}: I contributed {_money(amt, r)} and my {r.choice(['wife', 'husband', 'spouse'])} contributed {_money(amt2, r)}.")
            else:
                lines.append(r.choice([f"PA 529 college savings: I contributed {_money(amt, r)} to {kid['name']}'s account.",
                                       f"I put {_money(amt, r)} into {kid['name']}'s PA 529 account."]))
    if r.random() < 0.12:
        gross = r.randrange(1500, 40000)
        sup, ads = r.randrange(100, gross // 3 + 101), r.randrange(50, 900)
        facts["businesses"] = [{"name": "Side business", "gross_receipts": gross, "supplies": sup, "advertising": ads}]
        lines.append(r.choice([
            f"I run a small side business. Gross receipts {_money(gross, r)}. Expenses: supplies {_money(sup, r)}, advertising {_money(ads, r)}.",
            f"My side business took in {_money(gross, r)} in sales. I spent {_money(sup, r)} on supplies and {_money(ads, r)} on advertising.",
            f"Side business: revenue {_money(gross, r)}; supplies {_money(sup, r)}; ads {_money(ads, r)}."])
            + " All money I put in is at risk and I run it to make a profit.")
        if r.random() < 0.5:
            q = r.randrange(200, 2000)
            facts["payments"] = {"federal_estimated": q * 4}
            lines.append(r.choice([f"I paid federal estimated tax of {_money(q, r)} each quarter ({_money(q * 4, r)} total).",
                                   f"Federal estimated payments for 2025: {_money(q * 4, r)}.",
                                   f"IRS estimated payments: {_money(q, r)} in April, {_money(q, r)} in June, {_money(q, r)} in September and {_money(q, r)} in January."]))
    if r.random() < 0.02:
        lines.append(f"SSA-1099: box 5 net benefits {MC.m(r.randrange(8000, 30000))}.")
        facts["_refused"] = "ssa-1099"
    return _case(seed, "\n".join(lines), facts)


def _case(seed: int, docs: str, facts: dict) -> dict:
    refused = facts.pop("_refused", None)
    out = compute({**facts, "unsupported_documents": [refused]} if refused else facts)
    exp = {k: out["lines"].get(k, 0) for k in MC.SCORED}
    exp["outcome"] = out["outcome"]
    return {"id": f"gen-{seed}", "source": "invented", "oracle": "engine", "documents": docs, "facts": facts,
            "expected": exp, "notes": f"evals/tax/generate.py seed {seed}" + (f"; must refuse ({refused})" if refused else "")}


if __name__ == "__main__":
    import json
    print(json.dumps(make(int(sys.argv[1]) if len(sys.argv) > 1 else 1), indent=1))
