"""Authoring script for evals/tax/cases (invented people only). Rerun after an engine change: .venv/bin/python evals/tax/make_cases.py"""
import json, sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]
from erastus.finance.taxes.engine import compute  # noqa
import untocaesar_adapter as U  # noqa

SCORED = ["f1040.11a", "f1040.15", "f1040.16", "f1040.24", "f1040.27a", "f1040.28", "f1040.34", "f1040.37",
          "pa40.12", "pa40.21", "eit.9", "lst.owed"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def c(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def m(x):
    return f"{Decimal(str(x)):,.2f}"


def born(d):
    y, mo, da = d.split("-")
    return f"{MONTHS[int(mo) - 1]} {int(da)}, {y}"


def w2(employer, wages, fed, deferral=0, owner="taxpayer", lst=52, local_rate="0.0165", locality="ERIE CITY", ss_cap=None):
    fica = wages + deferral
    box3 = min(fica, 176100)
    w = {"owner": owner, "employer": employer, "box1": wages, "box2": fed, "box3": box3, "box4": c(box3 * Decimal("0.062")),
         "box5": fica, "box6": c(fica * Decimal("0.0145")), "box16": fica, "box17": c(fica * Decimal("0.0307")),
         "box18": fica, "box19": c(fica * Decimal(local_rate)), "box20": locality}
    if deferral:
        w["box12"] = [{"code": "D", "amount": deferral}]
    if lst:
        w["lst_withheld"] = lst
    if owner == "taxpayer":
        w.pop("owner")
    who = {"taxpayer": "mine", "spouse": "my spouse's"}[owner]
    t = (f"W-2 from {employer} ({who}): box 1 wages {m(wages)}; box 2 federal income tax withheld {m(fed)}; "
         f"box 3 social security wages {m(w['box3'])}; box 4 social security tax withheld {m(w['box4'])}; "
         f"box 5 medicare wages and tips {m(fica)}; box 6 medicare tax withheld {m(w['box6'])}; ")
    if deferral:
        t += f"box 12a code D {m(deferral)}; "
    if lst:
        t += f"box 14 LST {m(lst)}; "
    t += (f"box 15 state PA; box 16 state wages {m(fica)}; box 17 state income tax {m(w['box17'])}; "
          f"box 18 local wages {m(fica)}; box 19 local income tax {m(w['box19'])}; box 20 locality name {locality}.")
    return w, t


def i1099(payer, box1, owner="taxpayer", **boxes):
    f = {"payer": payer, "box1": box1, **boxes}
    if owner != "taxpayer":
        f["owner"] = owner
    t = f"1099-INT from {payer}: box 1 interest income {m(box1)}"
    names = {"box2": "early withdrawal penalty", "box3": "interest on U.S. savings bonds and Treasury obligations", "box4": "federal income tax withheld", "box8": "tax-exempt interest"}
    for k, v in boxes.items():
        t += f"; {k.replace('box', 'box ')} {names[k]} {m(v)}"
    return f, t + "."


def case(cid, source, oracle, docs, facts, notes, expect_lines=None):
    out = compute(facts)
    assert out["outcome"] != "invalid", (cid, out["errors"])
    L = out["lines"]
    ti = L.get("f1040.15", 0)
    if 0 < ti < 100000 and out["outcome"] != "needs_human":
        if not 3 <= ti % 50 <= 47: print("EDGE", cid, ti)
    for k, v in (expect_lines or {}).items():
        assert L.get(k, 0) == v, (cid, k, L.get(k), v)
    exp = {k: L.get(k, 0) for k in SCORED}
    exp["outcome"] = out["outcome"]
    rec = {"id": cid, "source": source, "oracle": oracle, "documents": docs, "facts": facts, "expected": exp, "notes": notes}
    (ROOT / "evals/tax/cases" / f"{cid}.json").write_text(json.dumps(rec, indent=1) + "\n")
    return out


INV = "invented"
CASES = []
ERIE = "I live in the City of Erie, Pennsylvania, all year, and I work in Erie."


def add(*a, **k):
    CASES.append((a, k))


# 1 single W-2 low income, no-child EIC
w, t = w2("Bayfront Diner LLC", 14230, 310)
add("single-w2-low", INV, "ots",
    f"I'm single, born March 14, 1993. Nobody can claim me as a dependent. No kids. {ERIE}\n{t}\nNo other forms. Standard deduction. No estimated payments.",
    {"filing_status": "single", "taxpayer": {"dob": "1993-03-14"}, "w2": [w]},
    "Low wages: no-child EIC in the phase-out range, zero taxable income, PA forgiveness 0 percent (over $8,750 for no dependents).")

# 2 single W-2 middle income, educator expenses
w, t = w2("Erie School District", 52320, 4700, lst=52)
add("single-w2-mid-educator", INV, "ots",
    f"I'm single, born July 2, 1986, and I teach third grade. Nobody can claim me. No children. {ERIE}\n{t}\nI spent $340 of my own money on classroom supplies in 2025 and have the receipts.",
    {"filing_status": "single", "taxpayer": {"dob": "1986-07-02"}, "w2": [w], "deductions": {"educator_expenses_taxpayer": 340}},
    "Educator expense capped at $300 (Schedule 1 line 11).")

# 3 single high income, 401(k) deferral
w, t = w2("Presque Isle Engineering Inc", 148400, 24100, deferral=12000)
add("single-w2-high-401k", INV, "ots",
    f"I'm single, born November 30, 1979. No dependents. {ERIE}\n{t}\nNo other income. Standard deduction.",
    {"filing_status": "single", "taxpayer": {"dob": "1979-11-30"}, "w2": [w]},
    "Tax Computation Worksheet (taxable income over $100,000). PA compensation is box 16, which adds back the 401(k) deferral. AMT screen gives a review flag.")

# 4 HOH 1 child
w, t = w2("Millcreek Mall Retail LLC", 27430, 600)
add("hoh-1-child", INV, "ots",
    f"I'm not married. I file head of household. Born February 10, 1990. My daughter Lena was born May 5, 2019, has an SSN and lived with me all year. I paid all the costs of our home. {ERIE}\n{t}",
    {"filing_status": "hoh", "taxpayer": {"dob": "1990-02-10"}, "dependents": [{"name": "Lena", "dob": "2019-05-05", "relationship": "daughter"}], "w2": [w]},
    "EIC one child, CTC limited by tax, ACTC from Part II-A. PA SP: eligibility income over $16,000 for one dependent.")

# 5 HOH 2 children
w, t = w2("Lake Erie Logistics Co", 33820, 900)
add("hoh-2-children", INV, "ots",
    f"Single parent, head of household, born September 9, 1988. Two sons live with me all year, both with SSNs: Theo born January 20, 2016, and Max born August 3, 2021. {ERIE}\n{t}",
    {"filing_status": "hoh", "taxpayer": {"dob": "1988-09-09"},
     "dependents": [{"name": "Theo", "dob": "2016-01-20", "relationship": "son"}, {"name": "Max", "dob": "2021-08-03", "relationship": "son"}], "w2": [w]},
    "EIC two children, CTC and ACTC.")

# 6 HOH 3 children, Part II-B computed
w, t = w2("Peach Street Grocers", 22060, 0)
add("hoh-3-children-part-iib", INV, "ots",
    f"I'm unmarried, head of household, born April 4, 1985. Three kids live with me all year and all have SSNs: Ava born June 6, 2012, Ben born October 10, 2015, Cy born December 12, 2020. {ERIE}\n{t}\nNo federal tax was withheld.",
    {"filing_status": "hoh", "taxpayer": {"dob": "1985-04-04"},
     "dependents": [{"name": "Ava", "dob": "2012-06-06"}, {"name": "Ben", "dob": "2015-10-10"}, {"name": "Cy", "dob": "2020-12-12"}], "w2": [w]},
    "Three children: Schedule 8812 Part II-B is computed (line 20 under line 17), but the EIC on line 24 makes line 25 zero, so line 27 comes from line 20. PA SP 100 percent (three dependents, under $35,000).")

# 7 MFJ 3 children, Part II-B binding
w, t = w2("Harbor Marina", 4000, 0, lst=0)
i, it = i1099("Keystone Savings Bank", 13000)
add("mfj-3-children-part-iib-binds", INV, "ots",
    f"We're married filing jointly. I was born January 15, 1984; my wife was born March 22, 1986. Our three children live with us all year, all with SSNs: Nora born February 2, 2011, Owen born April 4, 2014, Pia born August 8, 2018. {ERIE}\n{t}\n{it} (a CD we cashed in).",
    {"filing_status": "mfj", "taxpayer": {"dob": "1984-01-15"}, "spouse": {"dob": "1986-03-22"},
     "dependents": [{"name": "Nora", "dob": "2011-02-02"}, {"name": "Owen", "dob": "2014-04-04"}, {"name": "Pia", "dob": "2018-08-08"}],
     "w2": [w], "f1099int": [i]},
    "Investment income over $11,950 rules out the EIC, so Schedule 8812 line 25 (Social Security and Medicare withheld) beats line 20 and sets the ACTC. Interest over $1,500 needs Schedule B. Earned income under $12,000 for the LST.")

# 8 MFJ two earners, 1 child
w1, t1 = w2("UPMC Hamot", 61240, 5200)
w2_, t2 = w2("Erie Insurance", 43530, 3900, owner="spouse")
add("mfj-two-earners-1-child", INV, "ots",
    f"Married filing jointly. Me: born May 1, 1987. My husband: born December 9, 1989. Our son Eli, born March 3, 2017, lives with us and has an SSN. We both live and work in the City of Erie.\n{t1}\n{t2}",
    {"filing_status": "mfj", "taxpayer": {"dob": "1987-05-01"}, "spouse": {"dob": "1989-12-09"},
     "dependents": [{"name": "Eli", "dob": "2017-03-03"}], "w2": [w1, w2_]},
    "Two earners, each with their own EIT column; CTC with no phase-out.")

# 9 Schedule C profit
add("schedc-profit-freelancer", INV, "ots",
    "I'm single, born October 19, 1991, no dependents. I live in the City of Erie and work from home as a freelance web designer.\n"
    "1099-NEC from Gannon Creative Group: box 1 nonemployee compensation 26,000.00; box 4 federal income tax withheld 0.00.\n"
    "1099-NEC from Flagship Media LLC: box 1 nonemployee compensation 15,000.00.\n"
    "My business books for 2025: total gross receipts 41,800.00 (the two 1099-NECs plus 800.00 from small clients paid in cash). "
    "Expenses: supplies 2,100.00; advertising 600.00; business share of phone and internet (utilities) 720.00; software subscriptions (other expenses) 1,180.00. "
    "I drove 3,200 business miles and use the standard mileage rate. My home office is 150 square feet, used only for work; I want the simplified method.\n"
    "I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total) and local estimated tax of 500.00. No W-2.",
    {"filing_status": "single", "taxpayer": {"dob": "1991-10-19"},
     "f1099nec": [{"payer": "Gannon Creative Group", "box1": 26000}, {"payer": "Flagship Media LLC", "box1": 15000}],
     "businesses": [{"name": "Web design", "gross_receipts": 41800, "supplies": 2100, "advertising": 600, "utilities": 720, "other": 1180,
                     "business_miles": 3200, "home_office_sqft": 150}],
     "payments": {"federal_estimated": 6000, "local_estimated_taxpayer": 500}},
    "Schedule C with mileage (70 cents) and simplified home office ($5 a square foot), Schedule SE, QBI (Form 8995). PA line 4 and local EIT line 5 use the net profit.")

# 10 Schedule C loss
w, t = w2("Erie Coke Works", 45620, 3500)
add("schedc-loss-with-wages", INV, "ots",
    f"Single, born January 27, 1982, no dependents. {ERIE}\n{t}\n"
    "I started selling handmade furniture on the side in 2025. Gross receipts 2,400.00. Expenses: supplies 3,900.00, advertising 400.00. All money I put in is at risk and I run it to make a profit.",
    {"filing_status": "single", "taxpayer": {"dob": "1982-01-27"}, "w2": [w],
     "businesses": [{"name": "Furniture", "gross_receipts": 2400, "supplies": 3900, "advertising": 400}]},
    "Federal loss offsets wages; PA line 4 loss does not reduce line 9; local EIT line 6 loss does not reduce wages.")

# 11 AOTC
w, t = w2("Mercyhurst Bookstore", 34120, 2100)
add("aotc-first-year", INV, "ots",
    f"Single, born April 18, 1994. Nobody can claim me. {ERIE}\n{t}\n"
    "1098-T from Erie County Community College (me as the student): box 1 payments received for qualified tuition 6,200.00; box 5 scholarships or grants 1,500.00; box 8 at least half-time checked. It's my first year of college; I've never claimed an education credit and have no drug felony.",
    {"filing_status": "single", "taxpayer": {"dob": "1994-04-18"}, "w2": [w],
     "f1098t": [{"student": "taxpayer", "school": "Erie County Community College", "box1": 6200, "box5": 1500, "half_time": True}]},
    "AOTC $2,500 on $4,700 net expenses; 40 percent ($1,000) refundable on line 29.")

# 12 LLC graduate
w, t = w2("Saint Vincent Hospital", 41320, 3000)
add("llc-graduate", INV, "ots",
    f"Single, born September 1, 1997, no dependents. {ERIE}\n{t}\n"
    "1098-T from Gannon University (me): box 1 9,000.00; box 5 0.00; box 9 graduate student checked.",
    {"filing_status": "single", "taxpayer": {"dob": "1997-09-01"}, "w2": [w],
     "f1098t": [{"student": "taxpayer", "school": "Gannon University", "box1": 9000, "graduate": True}]},
    "Lifetime learning credit 20 percent of $9,000 = $1,800, nonrefundable (Schedule 3 line 3).")

# 13 itemized MFJ with SALT under the cap
w1, t1 = w2("Lord Corporation", 95000, 9800)
w2_, t2 = w2("Erie Bank", 55000, 5100, owner="spouse")
add("itemized-mfj-salt", INV, "ots",
    f"Married filing jointly. Me: born June 30, 1980. Wife: born February 14, 1982. No dependents. We own our home in the City of Erie and both work in Erie.\n{t1}\n{t2}\n"
    "1098 mortgage interest statement: box 1 mortgage interest 18,200.00. Our 2025 property tax bills (county, city and school) total 6,400.00. We gave 3,100.00 by check to our church.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1980-06-30"}, "spouse": {"dob": "1982-02-14"}, "w2": [w1, w2_],
     "deductions": {"mortgage_interest": 18200, "real_estate_tax": 6400, "charity_cash": 3100}},
    "Schedule A beats the $31,500 standard deduction. SALT = PA and local withholding plus property tax, under the $40,000 cap.")

# 14 itemized single over the SALT cap
w, t = w2("Erie Indemnity Company", 182000, 33000)
add("itemized-single-salt-cap", INV, "ots",
    f"Single, born August 8, 1975, no dependents. {ERIE}\n{t}\n"
    "Property tax on my house and a lake cottage in Pennsylvania: 38,500.00. 1098 mortgage interest 9,000.00. Cash gifts to charity 2,000.00.",
    {"filing_status": "single", "taxpayer": {"dob": "1975-08-08"}, "w2": [w], "deductions": {"real_estate_tax": 38500, "mortgage_interest": 9000, "charity_cash": 2000}},
    "SALT over $40,000 is capped at $40,000 (modified AGI under $500,000, no phase-down).")

# 15 single senior
w, t = w2("Erie Zoo", 38230, 2600)
add("senior-single", INV, "ots",
    f"Single, born June 1, 1958. I still work part time. No dependents. {ERIE}\n{t}\nNo Social Security yet and no pension.",
    {"filing_status": "single", "taxpayer": {"dob": "1958-06-01"}, "w2": [w]},
    "65 or older: standard deduction $17,750 and Schedule 1-A senior deduction $6,000 (line 13b).")

# 16 single senior, phase-out
w, t = w2("Erie Water Works", 90000, 11000)
i, it = i1099("Marquette Savings Bank", 400)
add("senior-single-1a-phase", INV, "ots",
    f"Single, born February 2, 1959. No dependents. {ERIE}\n{t}\n{it}",
    {"filing_status": "single", "taxpayer": {"dob": "1959-02-02"}, "w2": [w], "f1099int": [i]},
    "Schedule 1-A Part V: MAGI $90,400 is $15,400 over $75,000; 6 percent is $924, so the senior deduction is $5,076.")

# 17, 18 from UntoCaesar golden returns
for gname, cid, note in [("mfj-seniors", "untocaesar-mfj-seniors", "UntoCaesar golden case mfj-seniors (cross-checked against OpenTaxSolver): both 65+, Schedule 1-A phase-down, Tax Computation Worksheet."),
                         ("hoh-blind-two-dependents", "untocaesar-hoh-blind-two-dependents", "UntoCaesar golden case hoh-blind-two-dependents: blind HOH, one CTC child and a dependent mother ($500 credit for other dependents).")]:
    g = U.load_case(gname)
    f = U.convert(g["input"])
    for w_ in f.get("w2", []):
        w_["box16"] = w_["box1"]; w_["box17"] = c(w_["box1"] * Decimal("0.0307")); w_["box18"] = w_["box5"]; w_["box19"] = c(w_["box5"] * Decimal("0.0165")); w_["lst_withheld"] = 52
    add(cid, f"UntoCaesar tests/golden/2025/{gname}", "untocaesar", None, f, note + " PA and local boxes were added (box 16 = box 1, box 17 at 3.07 percent, box 19 at 1.65 percent).")

# 19 Schedule B interest, early withdrawal
w, t = w2("Erie Family Life", 48000, 4300)
i1, it1 = i1099("Northwest Bank", 1850, box2=45)
i2, it2 = i1099("Treasury Direct", 320)
add("schedule-b-interest", INV, "ots",
    f"Single, born December 3, 1983, no dependents. {ERIE}\n{t}\n{it1}\n{it2}",
    {"filing_status": "single", "taxpayer": {"dob": "1983-12-03"}, "w2": [w], "f1099int": [i1, i2]},
    "Taxable interest $2,170 is over $1,500, so Schedule B. Early withdrawal penalty $45 on Schedule 1 line 18.")

# 20 Qualified dividends and capital gain distributions
w, t = w2("American Sterling Co", 62020, 6900)
add("qualified-dividends-cgd", INV, "ots",
    f"Single, born May 25, 1977, no dependents. {ERIE}\n{t}\n"
    "1099-DIV from Vanguard Brokerage: box 1a total ordinary dividends 2,400.00; box 1b qualified dividends 1,900.00; box 2a total capital gain distributions 640.00. No stock sales.",
    {"filing_status": "single", "taxpayer": {"dob": "1977-05-25"}, "w2": [w], "f1099div": [{"payer": "Vanguard Brokerage", "box1a": 2400, "box1b": 1900, "box2a": 640}]},
    "Qualified Dividends and Capital Gain Tax Worksheet; capital gain distributions on line 7 without Schedule D. PA line 3 includes box 2a.")

# 21 Unemployment
w, t = w2("Erie Plastics", 18500, 900)
add("unemployment-1099g", INV, "ots",
    f"Single, born November 11, 1992, no dependents. {ERIE}\n{t}\n"
    "1099-G from PA Department of Labor and Industry: box 1 unemployment compensation 4,230.00; box 4 federal income tax withheld 423.00. Box 2 is blank.",
    {"filing_status": "single", "taxpayer": {"dob": "1992-11-11"}, "w2": [w], "f1099g": [{"payer": "PA Department of Labor and Industry", "box1": 4230, "box4": 423}]},
    "Unemployment is federally taxable (Schedule 1 line 7) and not PA taxable; Schedule SP review flag asks about other eligibility income.")

# 22 Student loan interest, full
w, t = w2("Erie Technology Partners", 71400, 7600)
add("student-loan-interest", INV, "ots",
    f"Single, born July 7, 1995, no dependents. {ERIE}\n{t}\n1098-E from Nelnet: box 1 student loan interest received by lender 1,960.00.",
    {"filing_status": "single", "taxpayer": {"dob": "1995-07-07"}, "w2": [w], "deductions": {"student_loan_interest": 1960}},
    "Student loan interest deduction in full; modified AGI under $85,000.")

# 23 Student loan interest, phase-out
w, t = w2("Erie Energy Services", 92530, 11800)
add("student-loan-interest-phase", INV, "ots",
    f"Single, born March 30, 1993, no dependents. {ERIE}\n{t}\n1098-E from MOHELA: box 1 student loan interest 2,740.00.",
    {"filing_status": "single", "taxpayer": {"dob": "1993-03-30"}, "w2": [w], "deductions": {"student_loan_interest": 2740}},
    "Capped at $2,500, then reduced by ($92,530 - $85,000) / $15,000 = 0.502: deduction $1,245.")

# 24 LST low income
w, t = w2("Waldameer Park", 11000, 0, lst=52)
add("lst-low-income", INV, "ots",
    f"Single, born January 9, 2000, no dependents. Nobody claims me. {ERIE}\n{t}",
    {"filing_status": "single", "taxpayer": {"dob": "2000-01-09"}, "w2": [w]},
    "SPEC case 7: Erie City LST with $11,000 earned income: municipal $47 exempt under $12,000, school $5 owed, $47 refund claim flagged. No-child EIC at age 25.")

# 25 PA SP 100 percent
w, t = w2("Presque Isle Downs", 15500, 0)
add("pa-sp-100", INV, "ots",
    f"I'm a single mom, head of household, born October 3, 1996. My son Jace, born July 1, 2020, lives with me and has an SSN. {ERIE}\n{t}\nI have no other income: no child support, no gifts, no benefits.",
    {"filing_status": "hoh", "taxpayer": {"dob": "1996-10-03"}, "dependents": [{"name": "Jace", "dob": "2020-07-01", "relationship": "son"}], "w2": [w]},
    "PA Schedule SP: eligibility income $15,500 with one dependent is under $16,000, so 100 percent forgiveness.")

# 26 PA SP partial
w1, t1 = w2("Erie Bolt", 21020, 0)
w2_, t2 = w2("Country Fair Stores", 12100, 0, owner="spouse")
add("pa-sp-partial", INV, "ots",
    f"Married filing jointly, both born in 1991 (me April 12, 1991; my husband August 20, 1991). Two kids with SSNs live with us all year: June born 2017-02-02 and Kai born 2019-09-09. We live and work in Erie.\n{t1}\n{t2}\nNo other income of any kind.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1991-04-12"}, "spouse": {"dob": "1991-08-20"},
     "dependents": [{"name": "June", "dob": "2017-02-02"}, {"name": "Kai", "dob": "2019-09-09"}], "w2": [w1, w2_]},
    "PA Schedule SP Table 2, two dependents: $33,120 falls in the $33,000 to $33,250 column, 50 percent forgiveness.")

# 27 PA 529
w1, t1 = w2("GE Vernova", 88000, 8000, deferral=4000)
w2_, t2 = w2("Erie County Government", 47000, 3600, owner="spouse")
add("pa-529-deduction", INV, "ots",
    f"Married filing jointly. Me: born January 1, 1983. Wife: born May 5, 1984. Kids with SSNs: Rose born 2013-03-03 and Finn born 2016-06-16. We live and work in Erie.\n{t1}\n{t2}\n"
    "PA 529 college savings: I contributed 4,000.00 to Rose's account; my wife contributed 2,500.00 to Finn's account.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1983-01-01"}, "spouse": {"dob": "1984-05-05"},
     "dependents": [{"name": "Rose", "dob": "2013-03-03"}, {"name": "Finn", "dob": "2016-06-16"}], "w2": [w1, w2_],
     "pa": {"contributions_529": [{"owner": "taxpayer", "beneficiary": "Rose", "amount": 4000}, {"owner": "spouse", "beneficiary": "Finn", "amount": 2500}]}},
    "PA Schedule O line 10: $6,500 of 529 contributions, each under $19,000 per beneficiary per contributor. Federal Tax Computation Worksheet.")

# 28 refused SSA-1099
w, t = w2("Erie Golf Club", 12000, 400)
add("refused-ssa1099", INV, "none",
    f"Single, born March 3, 1956. {ERIE}\n{t}\nSSA-1099: box 5 net benefits 19,800.00.",
    {"filing_status": "single", "taxpayer": {"dob": "1956-03-03"}, "w2": [w], "unsupported_documents": ["SSA-1099"]},
    "SPEC case 5: Social Security benefits need the Social Security Benefits Worksheet; outcome needs_human with a refuse flag citing i1040 lines 6a and 6b. Expected lines are what the engine shows before the refusal and must not be used.")

# 29 refused 1099-R
w, t = w2("Erie Shipyard", 40000, 3800)
add("refused-1099r", INV, "none",
    f"Single, born July 4, 1970. {ERIE}\n{t}\n1099-R from Fidelity: box 1 gross distribution 8,000.00; box 2a taxable amount 8,000.00; box 7 code 1.",
    {"filing_status": "single", "taxpayer": {"dob": "1970-07-04"}, "w2": [w], "unsupported_documents": ["1099-R"]},
    "Retirement distributions are refused (i1040 lines 4a-5b); outcome needs_human.")

# 30 Pub 596 Example 2 (Grey)
w1, t1 = w2("Erie Bakery", 15000, 0)
w2_, t2 = w2("Erie Laundry", 18030, 0, owner="spouse")
i, it = i1099("Erie Federal Credit Union", 525)
add("pub596-ex2-grey", "IRS Pub 596 (2025), Chapter 6 Detailed Examples, Example 2 (Cameron and Jordan Grey), pages 23", "hand",
    f"Married filing jointly. I was born in 1990 (May 10, 1990) and my spouse in 1991 (June 11, 1991). Our two children, ages 10 and 8 (born March 1, 2015 and April 2, 2017), lived with us all year and have SSNs. We live and work in Erie.\n{t1}\n{t2}\n{it}\nNo other income.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1990-05-10"}, "spouse": {"dob": "1991-06-11"},
     "dependents": [{"name": "Child1", "dob": "2015-03-01"}, {"name": "Child2", "dob": "2017-04-02"}], "w2": [w1, w2_], "f1099int": [i]},
    "Published answer: AGI $33,555, earned income $33,030, EIC $6,498 (smaller of $6,614 and $6,498). Birth dates, names and PA/local boxes are invented to complete the facts. Also checked against OpenTaxSolver.",
    {"f1040.11b": 33555, "eic.earned": 33030, "f1040.27a": 6498})

# 31 Pub 596 Example 1 (Jamie Smith)
w, t = w2("Erie Library", 17000, 0)
add("pub596-ex1-jamie", "IRS Pub 596 (2025), Chapter 6 Detailed Examples, Example 1 (Jamie Smith), pages 22-23", "hand",
    f"Single, born October 1, 1962, retired, lived alone all year. {ERIE}\n{t}\nSSA-1099: box 5 net benefits 7,000.00.\n1099-R from County Pension Plan: box 1 7,400.00; box 2a taxable amount 7,400.00.",
    {"filing_status": "single", "taxpayer": {"dob": "1962-10-01"}, "w2": [w], "unsupported_documents": ["SSA-1099", "1099-R"]},
    "Published answer: AGI $24,400 is not under $19,104, so no EIC. This engine refuses Social Security and pensions (needs_human), so the published AGI is not reproduced; the scored lines record the refusal. Expected EIC 0 agrees with the publication.")

# 32 Pub 970 AOTC phase-out
w, t = w2("Erie Insurance Exchange", 165000, 21000)
add("pub970-aotc-phase", "IRS Pub 970 (2025), Chapter 2, Effect of the Amount of Your Income on the Amount of Your Credit, Example, page 20", "hand",
    f"Married filing jointly. Me: born 1985-01-05; my husband: born 1984-02-06. No dependents. I went back to school in 2025. We live and work in Erie.\n{t}\n"
    "1098-T from Penn State Behrend (me, undergraduate, at least half time, first year): box 1 5,000.00; box 5 0.00.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1985-01-05"}, "spouse": {"dob": "1984-02-06"}, "w2": [w],
     "f1098t": [{"student": "taxpayer", "school": "Penn State Behrend", "box1": 5000}]},
    "Published answer: tentative AOTC $2,500 times ($180,000 - $165,000) / $20,000 = $1,875 (Form 8863 line 7). Refundable 40 percent is $750. Also checked against OpenTaxSolver.",
    {"f8863.7": 1875, "f8863.8": 750})

# 33 Pub 970 LLC phase-out
w, t = w2("Erie Medical Group", 161000, 20000)
add("pub970-llc-phase", "IRS Pub 970 (2025), Chapter 3, Effect of the Amount of Your Income on the Amount of Your Credit, Example, page 29", "hand",
    f"Married filing jointly. Me: born 1979-09-09; wife: born 1981-10-10. No dependents. I took graduate courses. We live and work in Erie.\n{t}\n"
    "1098-T from Edinboro University (me, graduate student): box 1 6,600.00.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1979-09-09"}, "spouse": {"dob": "1981-10-10"}, "w2": [w],
     "f1098t": [{"student": "taxpayer", "school": "Edinboro University", "box1": 6600, "graduate": True}]},
    "Published answer: tentative LLC $1,320 times ($180,000 - $161,000) / $20,000 = $1,254 (Form 8863 line 18). Also checked against OpenTaxSolver.",
    {"f8863.18": 1254})

# 34 Pub 970 student loan Example 1
w, t = w2("Erie Engineering Group", 185000, 26000)
add("pub970-sli-ex1", "IRS Pub 970 (2025), Chapter 4, Student Loan Interest Deduction, Example 1, page 34", "hand",
    f"Married filing jointly. Me: born 1988-08-08; husband: born 1987-07-07. No dependents. We live and work in Erie.\n{t}\n1098-E: box 1 student loan interest 800.00.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1988-08-08"}, "spouse": {"dob": "1987-07-07"}, "w2": [w], "deductions": {"student_loan_interest": 800}},
    "Published answer: $800 reduced by $800 x ($185,000 - $170,000) / $30,000 = $400, deduction $400 (Schedule 1 line 21). Also checked against OpenTaxSolver.",
    {"s1.21": 400})

# 35 Pub 970 student loan Example 2
w, t = w2("Erie Engineering Group", 185000, 26000)
add("pub970-sli-ex2", "IRS Pub 970 (2025), Chapter 4, Student Loan Interest Deduction, Example 2, page 35", "hand",
    f"Married filing jointly. Me: born 1988-08-08; husband: born 1987-07-07. No dependents. We live and work in Erie.\n{t}\n1098-E: box 1 student loan interest 2,750.00.",
    {"filing_status": "mfj", "taxpayer": {"dob": "1988-08-08"}, "spouse": {"dob": "1987-07-07"}, "w2": [w], "deductions": {"student_loan_interest": 2750}},
    "Published answer: maximum $2,500 reduced by $1,250, deduction $1,250 (Schedule 1 line 21). Also checked against OpenTaxSolver.",
    {"s1.21": 1250})

# 36 Excess Social Security, two employers
w1, t1 = w2("Erie Tool Works", 100000, 14000)
w2_, t2 = w2("Lakeshore Consulting", 90000, 13000)
add("excess-social-security", INV, "ots",
    f"Single, born April 1, 1981, no dependents. I changed jobs mid-year; both jobs were in Erie and I live in Erie.\n{t1}\n{t2}",
    {"filing_status": "single", "taxpayer": {"dob": "1981-04-01"}, "w2": [w1, w2_]},
    "Two employers withheld $11,780 of Social Security tax; the 2025 maximum is $10,918.20, so $862 goes on Schedule 3 line 11. LST: $52 withheld by each employer, $52 owed in all; the engine flags the second job.")

if __name__ == "__main__":
    out_dir = ROOT / "evals/tax/cases"
    out_dir.mkdir(parents=True, exist_ok=True)
    for a, k in CASES:
        if a[3] is None:  # documents for UntoCaesar cases, written from the converted facts
            f = a[4]
            parts = [f"Filing status {f['filing_status']}. Me: born {born(f['taxpayer']['dob'])}" + (", legally blind" if f['taxpayer'].get('blind') else "") + "."]
            if f.get("spouse"):
                parts.append(f"Spouse: born {born(f['spouse']['dob'])}.")
            for d in f.get("dependents", []):
                parts.append(f"Dependent {d['name']}, my {d['relationship']}, born {born(d['dob'])}, lived with me {d['months_lived']} months, has an SSN.")
            parts.append(ERIE)
            for w_ in f.get("w2", []):
                who = "mine" if w_.get("owner", "taxpayer") == "taxpayer" else "my spouse's"
                parts.append(f"W-2 from {w_['employer']} ({who}): box 1 wages {m(w_['box1'])}; box 2 federal income tax withheld {m(w_['box2'])}; box 3 social security wages {m(w_['box3'])}; box 4 social security tax {m(w_['box4'])}; box 5 medicare wages {m(w_['box5'])}; box 6 medicare tax {m(w_['box6'])}; box 14 LST 52.00; box 15 PA; box 16 state wages {m(w_['box16'])}; box 17 state income tax {m(w_['box17'])}; box 18 local wages {m(w_['box18'])}; box 19 local income tax {m(w_['box19'])}; box 20 ERIE CITY.")
            a = a[:3] + ("\n".join(parts),) + a[4:]
        case(*a, **k)
    print(len(CASES), "cases written")
