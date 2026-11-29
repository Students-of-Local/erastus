"""Run OpenTaxSolver 2025 (v23.07) on this engine's facts and return OTS's lines under our keys.

OTS binaries: $ERASTUS_OTS_DIR/mybin/{US_1040_Sched_C,US_1040_Sched_SE,US_1040,f8812,PA_40}.
The order follows how a person would use OTS:

1. Schedule C for each business, then Schedule SE for each owner, from OTS's own Schedule C.
2. Form 1040 a first time without credits, to get line 18.
3. Form 8812 from that line 18 (Credit Limit Worksheet A), then Form 1040 again with OTS's
   child tax credit (line 19) and additional child tax credit (line 28).
4. PA-40.

OTS does not compute these, so they are fed in from our engine and are not independent checks:
EIC (1040 line 27a), Form 8863 (Schedule 3 line 3 and 1040 line 29), the QBI deduction (line 13a),
excess Social Security (Schedule 3 line 11), the 50 percent meals limit and the simplified home
office (Schedule C lines 24b and 30), PA Schedule O (PA-40 line 10) and PA Schedule SP (line 21).
Every amount fed to OTS is a whole-dollar line total. OTS keeps cents in what it computes, and
each OTS result is rounded half up to whole dollars before comparing.

Usage: python3 -I tools/ots_adapter.py <facts.json>   prints OTS lines (our keys) as JSON.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

DEFAULT_DIR = ("/tmp/claude-1000/-home-baney75--t3-scratch-2026-11-27-you-are-building-the-financial-978c9401/"
               "56de6e1c-638f-43f4-ad3d-4b62e933f03b/scratchpad/src/ots/x/OpenTaxSolver2025_23.07_linux64")
BINARIES = ("US_1040_Sched_C", "US_1040_Sched_SE", "US_1040", "f8812", "PA_40")

STATUS = {"single": "Single", "mfj": "Married/Joint", "mfs": "Married/Sep", "hoh": "Head_of_House", "qss": "Widow(er)"}
PA_STATUS = {"single": "Single", "mfj": "Married/Joint", "mfs": "Married/Sep", "hoh": "Single", "qss": "Widow(er)"}
SCHC_LINES = {  # our fact key -> OTS Schedule C line
    "advertising": "L8", "commissions": "L10", "contract_labor": "L11", "depreciation": "L13",
    "insurance": "L15", "interest_mortgage": "L16a", "interest_other": "L16b", "legal_professional": "L17",
    "office": "L18", "rent_vehicles": "L20a", "rent_other": "L20b", "repairs": "L21", "supplies": "L22",
    "taxes_licenses": "L23", "travel": "L24a", "utilities": "L25", "wages": "L26",
}
F1040_OUT = {
    "L1z": "f1040.1z", "L2a": "f1040.2a", "L2b": "f1040.2b", "L3a": "f1040.3a", "L3b": "f1040.3b",
    "L7a": "f1040.7", "L8": "f1040.8", "L9": "f1040.9", "L10": "f1040.10", "L11a": "f1040.11a",
    "L11b": "f1040.11b", "L12": "f1040.12e", "L13a": "f1040.13a", "L13b": "f1040.13b", "L14": "f1040.14",
    "L15": "f1040.15", "L16": "f1040.16", "L18": "f1040.18", "L19": "f1040.19", "L20": "f1040.20",
    "L21": "f1040.21", "L22": "f1040.22", "L23": "f1040.23", "L24": "f1040.24", "L25a": "f1040.25a",
    "L25b": "f1040.25b", "L25d": "f1040.25d", "L26": "f1040.26", "L27a": "f1040.27a", "L28": "f1040.28",
    "L29": "f1040.29", "L32": "f1040.32", "L33": "f1040.33", "L34": "f1040.34", "L37": "f1040.37",
    "S1_3": "s1.3", "S1_7": "s1.7", "S1_10": "s1.10", "S1_11": "s1.11", "S1_15": "s1.15", "S1_18": "s1.18",
    "S1_21": "s1.21", "S1_26": "s1.26", "S1A_31": "s1a.31", "S1A_35": "s1a.35", "S1A_37": "s1a.37",
    "S1A_38": "s1a.38", "S2_4": "s2.4", "S2_21": "s2.21", "S3_3": "s3.3", "S3_8": "s3.8",
    "A1": "sa.1", "A3": "sa.3", "A4": "sa.4", "A5a": "sa.5a", "A5b": "sa.5b", "A5d": "sa.5d", "A5e": "sa.5e",
    "A7": "sa.7", "A8a": "sa.8a", "A8e": "sa.8e", "A10": "sa.10", "A11": "sa.11", "A12": "sa.12", "A14": "sa.14",
    "A17": "sa.17", "B2": "sb.2", "B4": "sb.4", "B6": "sb.6",
}
F8812_OUT = {"L3": "s8812.3", "L4": "s8812.4", "L5": "s8812.5", "L6": "s8812.6", "L7": "s8812.7", "L8": "s8812.8",
             "L9": "s8812.9", "L10": "s8812.10", "L11": "s8812.11", "L12": "s8812.12", "L13": "s8812.13",
             "L14": "s8812.14", "L16a": "s8812.16a", "L16b": "s8812.16b", "L17": "s8812.17", "L18a": "s8812.18a",
             "L19": "s8812.19", "L20": "s8812.20", "L21": "s8812.21", "L23": "s8812.23", "L25": "s8812.25",
             "L26": "s8812.26", "L27": "s8812.27"}
SE_OUT = ("2", "3", "4a", "4c", "6", "8a", "8d", "9", "10", "11", "12", "13")
SC_OUT = ("1", "2", "3", "5", "6", "7", "8", "9", "10", "11", "13", "15", "16a", "16b", "17", "18", "20a", "20b",
          "21", "22", "23", "24a", "24b", "25", "26", "28", "29", "30", "31")
PA_OUT = ("1a", "1b", "1c", "2", "3", "4", "9", "10", "11", "12", "13", "18", "21", "24", "25", "26", "28", "29", "30")

LINE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_]*)\s*=\s*(-?\d+(?:\.\d+)?)")


class OTSError(RuntimeError):
    pass


def ots_dir() -> Path:
    return Path(os.environ.get("ERASTUS_OTS_DIR", DEFAULT_DIR))


def available() -> bool:
    return all((ots_dir() / "mybin" / b).is_file() for b in BINARIES)


def whole(x) -> int:
    return int(Decimal(str(x)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _n(x) -> str:
    """An amount entered on an OTS line, in whole dollars: the forms are filled in whole dollars,
    adding with cents and rounding only the line total (i1040 Rounding Off to Whole Dollars;
    PA-40 instructions, Recording dollar amounts)."""
    return str(whole(x))


TEMPLATES = {
    "US_1040_Sched_C": "US_1040_Sched_C/US_1040Sched_C_2025_template.txt",
    "US_1040_Sched_SE": "US_1040_Sched_SE/US_1040_Sched_SE_template.txt",
    "US_1040": "US_1040/US_1040_template.txt",
    "f8812": "Form_8812/Form_8812_template.txt",
    "PA_40": "PA_40/PA_40_2025_template.txt",
}


def _strip(line: str, depth: int) -> tuple[str, int]:
    """Text outside {comments}, and the comment depth at the end of the line."""
    out = []
    for ch in line:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth = max(depth - 1, 0)
        elif depth == 0:
            out.append(ch)
    return "".join(out), depth


def fill_template(template: str, values: dict[str, str]) -> str:
    """Put each value on its label's line in an OTS template, keeping the template's order.

    OTS reads labels in template order, so the input file is the template with values filled in.
    A value ending in ";" replaces a numeric entry (which may span lines up to its ";")."""
    lines = template.splitlines()
    out, i, depth, missing = [], 0, 0, set(values)
    while i < len(lines):
        line = lines[i]
        text, end_depth = _strip(line, depth)
        tok = text.split()[0] if depth == 0 and text.split() else ""
        if tok in values:
            missing.discard(tok)
            value = values[tok]
            j, d = i, end_depth
            if value.endswith(";") and ";" not in text:
                k, dk = i + 1, d
                while k < len(lines):
                    t, dk2 = _strip(lines[k], dk)
                    if ";" in t:
                        j, d = k, dk2
                        break
                    if t.strip():
                        break
                    k, dk = k + 1, dk2
            out.append(f"{tok}\t{value}" + (" {" if d > 0 else ""))
            i, depth = j + 1, d
            continue
        out.append(line)
        i, depth = i + 1, end_depth
    if missing:
        raise OTSError(f"labels not in the OTS template: {sorted(missing)}")
    return "\n".join(out) + "\n"


def _run(binary: str, body: list[str], work: Path, name: str) -> dict[str, Decimal]:
    """Fill the binary's template with `body` ("LABEL value" strings), run it, parse its lines."""
    values = dict(entry.split(None, 1) for entry in body)
    path = work / f"{name}.txt"
    template = (ots_dir() / "tax_form_files" / TEMPLATES[binary]).read_text()
    path.write_text(fill_template(template, values))
    proc = subprocess.run([str(ots_dir() / "mybin" / binary), str(path)], capture_output=True, text=True, timeout=60)
    out = work / f"{name}_out.txt"
    if proc.returncode != 0 or not out.is_file():
        raise OTSError(f"{binary} failed ({proc.returncode}): {proc.stdout[-500:]} {proc.stderr[-500:]}")
    text = out.read_text()
    if "ERROR" in text.upper().replace("ERROR FLAG", ""):
        raise OTSError(f"{binary} reported: " + "; ".join(l for l in text.splitlines() if "error" in l.lower()))
    vals: dict[str, Decimal] = {}
    for line in text.splitlines():
        m = LINE.match(line)
        if m:  # OTS echoes some inputs before working them (Schedule 1 line 21); the last print is the result
            vals[m.group(1)] = Decimal(m.group(2))
    if binary == "PA_40" and "Check_4Loss" in text:
        vals["L4"] = -vals["L4"]  # PA-40 prints a business loss as a positive amount with a loss box
    return vals


def _sum(items, key) -> Decimal:
    return sum((Decimal(str(i.get(key, 0))) for i in items), Decimal(0))


def _yn(b) -> str:
    return "Y" if b else "N"


def _senior(dob: str) -> bool:
    return dob < "1961-01-02"


def schedule_c(b: dict, work: Path, n: int) -> dict[str, Decimal]:
    body = [f"L1 {_n(b.get('gross_receipts', 0))} ;", f"L2 {_n(b.get('returns', 0))} ;", f"L6 {_n(b.get('other_income', 0))} ;"]
    for key, line in SCHC_LINES.items():
        if b.get(key):
            body.append(f"{line} {_n(b[key])} ;")
    car = Decimal(str(b.get("car_actual", 0))) + Decimal(str(b.get("parking_tolls", 0)))
    if car:
        body.append(f"L9 {_n(car)} ;")
    if b.get("meals"):
        body.append(f"L24b {_n(Decimal(str(b['meals'])) / 2)} ;")  # OTS takes the deductible amount
    if b.get("other"):
        body += ["L48a_descr: Other", f"L48a_amnt {_n(b['other'])} ;"]
    if b.get("cogs"):
        body.append(f"L36 {_n(b['cogs'])} ;")
    if b.get("business_miles"):
        body.append(f"L44a {_n(b['business_miles'])} ;")
    if b.get("home_office_sqft"):
        body.append(f"L30 {_n(min(Decimal(str(b['home_office_sqft'])), Decimal(300)) * 5)} ;")
    body.append("L32a Y")
    return _run("US_1040_Sched_C", body, work, f"schc{n}")


def compute_ots(facts: dict, ours: dict[str, int]) -> dict[str, int]:
    """OTS's lines under our keys. `ours` supplies the inputs OTS does not compute (see module doc)."""
    if not available():
        raise OTSError(f"OpenTaxSolver binaries not found under {ots_dir()}/mybin")
    status = facts["filing_status"]
    people = ["taxpayer"] + (["spouse"] if status == "mfj" else [])
    w2 = facts.get("w2", [])
    res: dict[str, int] = {}
    with tempfile.TemporaryDirectory(prefix="ots_", dir=os.environ.get("ERASTUS_OTS_WORK")) as tmp:
        work = Path(tmp)
        profit = {"taxpayer": Decimal(0), "spouse": Decimal(0)}
        businesses = list(facts.get("businesses", []))
        for o in ("taxpayer", "spouse"):
            nec = _sum([x for x in facts.get("f1099nec", []) if x.get("owner", "taxpayer") == o], "box1")
            if nec and not any(b.get("owner", "taxpayer") == o for b in businesses):
                businesses.append({"owner": o, "gross_receipts": nec})
        for i, b in enumerate(businesses):
            c = schedule_c(b, work, i + 1)
            profit[b.get("owner", "taxpayer")] += c["L31"]
            for line in SC_OUT:
                if f"L{line}" in c:
                    res[f"sc{i + 1}.{line}"] = whole(c[f"L{line}"])
        se_tax, se_ded, se_net = Decimal(0), Decimal(0), Decimal(0)
        for o in ("taxpayer", "spouse"):
            if not any(b.get("owner", "taxpayer") == o for b in businesses):
                continue
            ssw = _sum([w for w in w2 if w.get("owner", "taxpayer") == o], "box3") + _sum([w for w in w2 if w.get("owner", "taxpayer") == o], "box7")
            se = _run("US_1040_Sched_SE", [f"L2 {_n(profit[o])} ;", f"L8a {_n(ssw)} ;"], work, f"se_{o}")
            p = "sse_tp." if o == "taxpayer" else "sse_sp."
            for line in SE_OUT:
                if f"L{line}" in se:
                    res[p + line] = whole(se[f"L{line}"])
            se_tax += se.get("L12", Decimal(0))
            se_ded += se.get("L13", Decimal(0))
            se_net += se.get("L3", Decimal(0))

        kids, others = _dependent_counts(facts)

        def f1040(name: str, l19: Decimal, l28: Decimal) -> dict[str, Decimal]:
            return _run("US_1040", _f1040_body(facts, ours, profit, se_tax, se_ded, l19, l28, kids + others), work, name)

        first = f1040("f1040_pass1", Decimal(0), Decimal(0))
        l19 = l28 = Decimal(0)
        if kids or others:
            clwa = max(first["L18"] - ours.get("s3.3", 0), Decimal(0))
            earned = first["L1z"] + se_net - se_ded
            body = [f"Status {STATUS[status]}", f"L1 {_n(first['L11a'])} ;", f"L4 {kids} ;", f"L6 {others} ;", f"L13 {_n(clwa)} ;",
                    f"L18a {_n(earned)} ;", f"L21 {_n(_sum(w2, 'box4') + _sum(w2, 'box6'))} ;", f"L22 {_n(se_ded)} ;",
                    f"L24 {ours.get('f1040.27a', 0) + ours.get('s3.11', 0)} ;"]
            k8812 = _run("f8812", body, work, "f8812")
            for k, ours_key in F8812_OUT.items():
                if k in k8812:
                    res[ours_key] = whole(k8812[k])
            l19 = k8812.get("L14", Decimal(0))
            l28 = k8812.get("L27", Decimal(0))
        final = f1040("f1040", l19, l28)
        for k, ours_key in F1040_OUT.items():
            if k in final:
                res[ours_key] = whole(final[k])
        if "L37" in final:
            res["f1040.34"] = 0
        elif "L34" in final:
            res["f1040.37"] = 0

        pa = _run("PA_40", _pa_body(facts, ours, profit, people), work, "pa40")
        for line in PA_OUT:
            if f"L{line}" in pa:
                res[f"pa40.{line}"] = whole(pa[f"L{line}"])
        if "L26" in pa and pa["L26"] > 0:
            res["pa40.29"] = 0
        else:
            res.setdefault("pa40.26", 0)
    return res


def _dependent_counts(facts: dict) -> tuple[int, int]:
    """Schedule 8812 lines 4 and 6: qualifying children under 17 with an SSN, and other dependents."""
    kids = others = 0
    for d in facts.get("dependents", []):
        age = 2025 - date.fromisoformat(d["dob"]).year
        if d.get("kind", "qualifying_child") == "qualifying_child" and age < 17 and d.get("ssn_valid", True):
            kids += 1
        else:
            others += 1
    return kids, others


def _f1040_body(facts, ours, profit, se_tax, se_ded, l19, l28, ndeps) -> list[str]:
    status = facts["filing_status"]
    tp, sp = facts["taxpayer"], facts.get("spouse", {})
    w2, ints, divs = facts.get("w2", []), facts.get("f1099int", []), facts.get("f1099div", [])
    ded, pay = facts.get("deductions", {}), facts.get("payments", {})
    mfj = status == "mfj"
    b = [f"Status {STATUS[status]}",
         f"You_65+Over? {_yn(_senior(tp['dob']))}", f"You_Blind? {_yn(tp.get('blind'))}",
         f"Spouse_65+Over? {_yn(mfj and _senior(sp.get('dob', '2000-01-01')))}", f"Spouse_Blind? {_yn(mfj and sp.get('blind'))}",
         f"Dependents {ndeps}", "CkHomeInUS Y", "VirtCurr? N",
         f"L1a {_n(_sum(w2, 'box1'))} ;",
         f"L2a {_n(_sum(ints, 'box8') + _sum(divs, 'box12'))} ;",
         f"L2b {_n(_sum(ints, 'box1') + _sum(ints, 'box3'))} ;",
         f"L3a {_n(_sum(divs, 'box1b'))} ;", f"L3b {_n(_sum(divs, 'box1a'))} ;",
         f"L13a {ours.get('f1040.13a', 0)} ;", f"L19 {_n(l19)} ;",
         f"L25a {_n(_sum(w2, 'box2'))} ;",
         f"L25b {_n(_sum(ints, 'box4') + _sum(divs, 'box4') + _sum(facts.get('f1099nec', []), 'box4') + _sum(facts.get('f1099g', []), 'box4'))} ;",
         f"L26 {_n(Decimal(str(pay.get('federal_estimated', 0))) + Decimal(str(pay.get('federal_prior_overpayment', 0))))} ;",
         f"L27 {ours.get('f1040.27a', 0)} ;", f"L28 {_n(l28)} ;", f"L29 {ours.get('f1040.29', 0)} ;",
         f"D13 {_n(_sum(divs, 'box2a'))} ;",
         f"S1_3 {_n(profit['taxpayer'] + profit['spouse'])} ;",
         f"S1_7 {_n(_sum(facts.get('f1099g', []), 'box1'))} ;",
         f"S1_15 {_n(se_ded)} ;", f"S1_18 {_n(_sum(ints, 'box2'))} ;",
         f"S2_4 {_n(se_tax)} ;", f"S3_3 {ours.get('s3.3', 0)} ;", f"S3_11 {ours.get('s3.11', 0)} ;"]
    edu = min(Decimal(str(ded.get("educator_expenses_taxpayer", 0))), Decimal(300))
    if mfj:
        edu += min(Decimal(str(ded.get("educator_expenses_spouse", 0))), Decimal(300))
    b.append(f"S1_11 {_n(edu)} ;")
    if ded.get("student_loan_interest") and status != "mfs" and not tp.get("can_be_claimed"):
        b.append(f"S1_21 {_n(ded['student_loan_interest'])} ;")
    income_tax = _sum(w2, "box17") + _sum(w2, "box19") + Decimal(str(ded.get("state_local_tax_paid_other", 0)))
    income_tax += sum(Decimal(str(pay.get(k, 0))) for k in ("pa_estimated", "local_estimated_taxpayer", "local_estimated_spouse"))
    b += [f"A1 {_n(ded.get('medical', 0))} ;", f"A5a {_n(income_tax)} ;", "CheckBoxA5a N ;",
          f"A5b {_n(ded.get('real_estate_tax', 0))} ;", f"A5c {_n(ded.get('personal_property_tax', 0))} ;",
          f"A8a {_n(ded.get('mortgage_interest', 0))} ;", f"A11 {_n(ded.get('charity_cash', 0))} ;",
          f"A12 {_n(ded.get('charity_noncash', 0))} ;", f"A18 {_yn(ded.get('force_itemize'))} ;",
          "B7a N ;", "B8 N ;"]
    return b


def _pa_body(facts, ours, profit, people) -> list[str]:
    w2, pa = facts.get("w2", []), facts.get("pa", {})
    comp = []
    for o in people:
        total = Decimal(0)
        for w in w2:
            if w.get("owner", "taxpayer") != o:
                continue
            if Decimal(str(w.get("box16", 0))) > 0:
                total += Decimal(str(w["box16"]))
            else:
                total += Decimal(str(w.get("box1", 0))) + sum(Decimal(str(c["amount"])) for c in w.get("box12", []) if c["code"].upper() in ("D", "E", "F", "G", "S"))
        comp.append(_n(total))
    ints = [i for i in facts.get("f1099int", []) if i.get("owner", "taxpayer") in people]
    divs = [d for d in facts.get("f1099div", []) if d.get("owner", "taxpayer") in people]
    ue = sum(Decimal(str(pa.get(f"ue_expenses_{o}", 0))) for o in people)
    pay = facts.get("payments", {})
    business = sum((profit[o] for o in people), Decimal(0))
    return [f"Status {PA_STATUS[facts['filing_status']]}",
            "L1a " + " ".join(comp) + " ;", f"L1b {_n(ue)} ;",
            f"L2 {_n(_sum(ints, 'box1') + Decimal(str(pa.get('out_of_state_muni_interest', 0))))} ;",
            f"L3 {_n(_sum(divs, 'box1a') + _sum(divs, 'box2a'))} ;",
            f"L4 {_n(business)} ;", "L5 0 ;", "L6 0 ;", "L7 0 ;", "L8 0 ;",
            f"L10 {ours.get('pa40.10', 0)} ;", f"L13 {_n(_sum(w2, 'box17'))} ;",
            f"L14 {_n(pay.get('pa_prior_credit', 0))} ;", f"L15 {_n(pay.get('pa_estimated', 0))} ;",
            f"L16 {_n(pay.get('pa_extension', 0))} ;", "L17 0 ;",
            f"L21 {ours.get('pa40.21', 0)} ;", "L22 0 ;", "L23 0 ;",
            f"L25 {_n(pa.get('use_tax', 0))} ;", "L27 0 ;"]


def compare(ours: dict[str, int], theirs: dict[str, int]) -> dict[str, tuple[int, int]]:
    """Lines present in both with different values: {key: (ours, ots)}."""
    return {k: (ours[k], v) for k, v in theirs.items() if k in ours and ours[k] != v}


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from erastus.finance.taxes.engine import compute

    facts = json.loads(Path(sys.argv[1]).read_text())
    facts = facts.get("facts", facts)
    ours = compute(facts)["lines"]
    theirs = compute_ots(facts, ours)
    print(json.dumps({"ots": theirs, "mismatches": compare(ours, theirs)}, indent=2))
