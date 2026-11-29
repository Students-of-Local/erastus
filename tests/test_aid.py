"""Aid skill: official worked examples, every printed limit cell, and the safety wording.

Fixtures in tests/fixtures/aid are excerpts of the official pages (Federal Register text, PA DHS
pages, the CHIP chart and the FNS SNAP page). Tests parse the printed cells from them, so a wrong
figure in a data file fails here. Case numbers refer to docs/SPEC-aid.md.
"""

import copy
import re
from decimal import ROUND_CEILING, Decimal
from pathlib import Path

import pytest

from erastus.core.registry import by_name
from erastus.finance.aid import benefits as B
from erastus.finance.aid import guide as G
from erastus.finance.aid import sai as S
from erastus.finance.aid import tools as T

FIX = Path(__file__).parent / "fixtures" / "aid"
TOOLS = by_name(T.TOOLS)
AID = Path(S.__file__).parent


def call(session, tool, **args):
    return TOOLS[tool].call(args, session)


def ceil(x) -> int:
    return int(Decimal(x).to_integral_value(rounding=ROUND_CEILING))


def dollars(s: str) -> list[int]:
    return [int(x.replace(",", "")) for x in re.findall(r"\$\s*([0-9][0-9,]*)", s)]


# ---- HHS poverty guidelines: every printed cell (cases P1 to P3) ----

def parse_fpg(name: str) -> dict:
    text = (FIX / name).read_text()
    out = {}
    for area, head in (("other", "48 Contiguous"), ("alaska", "for Alaska"), ("hawaii", "for Hawaii")):
        block = text[text.index(head):]
        rows = [int(m.group(2).replace(",", "")) for m in re.finditer(r"^([1-8])\.+\s+\$?([0-9,]+)\s*$", block, re.M)][:8]
        add = int(re.search(r"more than 8 persons, add \$([0-9,]+)", block).group(1).replace(",", ""))
        out[area] = (rows, add)
    return out


@pytest.mark.parametrize("year,name", [(2026, "fr2026-00755.txt"), (2025, "fr2025-01377.txt"), (2024, "fr2024-00796.txt")])
def test_poverty_guidelines_match_every_printed_cell(year, name):
    """P1-P3. HHS poverty guidelines, Federal Register (2026: 91 FR 1797; 2025: FR Doc 2025-01377;
    2024: 89 FR 2961), the 48-state, Alaska and Hawaii tables: 8 rows plus the add-on, 27 cells each."""
    printed = parse_fpg(name)
    data = S.data("poverty")["fpg"][str(year)]
    for area, (rows, add) in printed.items():
        assert len(rows) == 8
        assert data[area] == rows, (year, area)
        assert data[f"{area}_add"] == add, (year, area)
        for n in range(1, 9):
            assert S.poverty(year, n, area) == rows[n - 1]
        assert S.poverty(year, 10, area) == rows[7] + 2 * add


def test_poverty_line_tool():
    """P4. 2026 FPG for 4 people in Pennsylvania (48-state table, 91 FR 1797) is 33,000; 185% is 61,050 exactly."""
    r = call({}, "aid_poverty_line", year=2026, household_size=4, state="PA", percent=185)
    assert r["guideline"] == 33000 and r["area"] == "other" and Decimal(r["exact"]) == Decimal("61050")
    assert call({}, "aid_poverty_line", year=2026, household_size=1, state="AK")["guideline"] == 19950
    assert "error" in call({}, "aid_poverty_line", year=2023, household_size=1)


# ---- WIC 2026-27: every printed cell, and the method (cases W1, W2) ----

def parse_wic():
    text = (FIX / "fr2026-08323_wic.txt").read_text()
    rows = {}
    area = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("48 Contiguous"):
            area = "other"
        elif s == "Alaska":
            area = "alaska"
        elif s == "Hawaii":
            area = "hawaii"
        m = re.match(r"^(\d+)\.+\s+(.*)$", s)
        if m and area:
            nums = [int(x.replace(",", "")) for x in re.findall(r"[0-9][0-9,]*", m.group(2))]
            rows[(area, int(m.group(1)))] = nums
    return rows


def test_wic_table_every_cell_follows_published_method():
    """W1. FR 2026-08323 (91 FR 23050-23051): all 480 printed cells (3 areas x 16 sizes x 10 columns).
    Annual 185% = 2026 FPG x 1.85 rounded up; monthly, twice-monthly, biweekly and weekly are annual
    / 12, 24, 26, 52 rounded up. The 100% columns use the FPG itself."""
    rows = parse_wic()
    assert len(rows) == 48
    for (area, size), cells in rows.items():
        assert len(cells) == 10
        fpg = S.poverty(2026, size, area)
        a185 = ceil(Decimal(fpg) * Decimal("1.85"))
        expect = [fpg] + [ceil(Decimal(fpg) / d) for d in (12, 24, 26, 52)] + [a185] + [ceil(Decimal(a185) / d) for d in (12, 24, 26, 52)]
        assert cells == expect, (area, size)


def test_wic_data_matches_printed_table():
    """W2. FR 2026-08323, 48-state 185% annual and monthly columns, sizes 1 to 8 and the add-on row."""
    rows = parse_wic()
    w = S.data("benefits_pa")["wic"]
    for n in range(1, 9):
        assert w["annual_185"][n - 1] == rows[("other", n)][5]
        assert w["monthly_185"][n - 1] == rows[("other", n)][6]
    text = (FIX / "fr2026-08323_wic.txt").read_text()
    add = [int(x.replace(",", "")) for x in re.findall(r"\$([0-9,]+)", text.split("Add per family member")[1].splitlines()[0])]
    assert w["annual_185_add"] == add[5] and w["monthly_185_add"] == add[6]


def test_school_meals_reduced_matches_wic_and_free_follows_method():
    """M1. FR 2026-06842 (91 FR 17933): reduced-price = 185% and free = 130% of the 2026 FPG, rounded up,
    monthly = annual / 12 rounded up. The printed table is an image, so the reduced column is checked
    against the WIC table (same 185% method, FR 2026-08323) and free is checked by the method."""
    rows = parse_wic()
    for n in range(1, 17):
        lim = B.meals_limits(n)
        assert lim["reduced_annual"] == rows[("other", n)][5]
        assert lim["reduced_monthly"] == rows[("other", n)][6]
        assert lim["free_annual"] == ceil(Decimal(S.poverty(2026, n)) * Decimal("1.30"))
    assert B.meals_limits(4)["free_annual"] == 42900 and B.meals_limits(4)["free_monthly"] == 3575


# ---- SNAP (cases N1 to N4) ----

def test_fns_snap_table_matches_page_and_method():
    """N1. FNS SNAP Eligibility, Table 1 (Oct. 1, 2026 to Sept. 30, 2027): 18 cells. Gross = 2026 FPG x 1.30 / 12
    rounded up; net = FPG / 12 rounded up."""
    text = (FIX / "fns_snap.txt").read_text()
    f = S.data("benefits_pa")["snap_fns"]
    for n in range(1, 9):
        g, net = dollars(re.search(rf"^{n} \|(.*)$", text, re.M).group(1))
        assert (f["gross_130"][n - 1], f["net_100"][n - 1]) == (g, net)
        assert g == ceil(Decimal(S.poverty(2026, n)) * Decimal("1.30") / 12)
        assert net == ceil(Decimal(S.poverty(2026, n)) / 12)
    assert dollars(re.search(r"^Each additional member(.*)$", text, re.M).group(1)) == [f["gross_130_add"], f["net_100_add"]]


def test_fns_snap_net_income_worked_example():
    """N2. FNS SNAP Eligibility, Table 3 example (4 people): 2,050 gross, 1,500 earned, 217 standard deduction,
    362 dependent care, 700 shelter -> 1,171 adjusted, 585.50 half, 114.50 excess shelter, 1,056.50 net, under 2,750.
    The page prints "$1,165 - $114.50 = $1,056.50"; 1,171 - 114.50 = 1,056.50, so 1,165 is a typo on the page."""
    r = B.snap_net(4, 1500, 550, 362, 0, 0, 700, False, standard_deduction=217)
    assert r["gross"] == 2050 and r["after_earned"] == 1750 and r["after_standard"] == 1533
    assert r["adjusted"] == 1171 and r["half_adjusted"] == 585.5 and r["excess_shelter"] == 114.5
    assert r["net"] == 1056.5 and r["net_limit"] == 2750 and r["meets_net_test"] is True
    text = (FIX / "fns_snap.txt").read_text()
    assert "$1,056.50 net monthly income" in text and "$1,171 adjusted income" in text


def test_snap_net_tool_refuses_unprinted_standard_deduction():
    """N3. FNS prints the standard deduction ($217) only for 1 to 3 people; larger sizes get a review flag, no number."""
    r = call({}, "aid_snap_net_income", household_size=4, earned=1500, unearned=550, shelter=700)
    assert r["net"] is None and r["flags"][0]["level"] == "review"
    r = call({}, "aid_snap_net_income", household_size=2, earned=1000, shelter=2000)
    # 1000 - 200 - 217 = 583; half 291.50; excess 1708.50 capped at 769; net -186
    assert r["excess_shelter"] == 769 and r["net"] == -186


def parse_pa_fpig():
    text = (FIX / "pa_dhs_fpig.txt").read_text()
    snap = dollars(text[text.index("Maximum Gross Monthly Income"):text.index("Effective October 1, 2026")])
    kids = dollars(text[text.index("Under Age 19"):text.index("Medicaid Income Requirements")])
    adult = dollars(text[text.index("Annual Income Limits"):text.index("Effective: January 13, 2026")])
    return snap, kids, adult


def test_pa_snap_table_matches_page_and_is_twice_fns_net():
    """N4. PA DHS SNAP Income Guidelines (Oct. 2026 to Oct. 2027), 11 cells. Each equals twice the FNS 100% net
    limit (the PA press release labels the table 200% FPIG)."""
    snap, _, _ = parse_pa_fpig()
    pa = S.data("benefits_pa")["snap_pa"]
    assert snap == pa["gross_max"] + [pa["gross_max_add"]]
    f = S.data("benefits_pa")["snap_fns"]
    for n in range(1, 11):
        assert pa["gross_max"][n - 1] == 2 * B.sized(f["net_100"], f["net_100_add"], n)


# ---- PA Medicaid, CHIP, LIHEAP (cases H1 to H5) ----

def test_pa_medicaid_tables_match_page_and_method():
    """H1. PA DHS FPIG page: children and pregnant women monthly limits (27 cells) and adult 138% annual
    limits (9 cells). Monthly = 2026 FPG x percent / 12 rounded up; adult = FPG x 1.38 rounded up."""
    _, kids, adult = parse_pa_fpig()
    m = S.data("benefits_pa")["medicaid_children"]
    keys = (("pregnant_infant_215", "2.15"), ("age_1_to_5_157", "1.57"), ("age_6_to_18_133", "1.33"))
    for n in range(1, 9):
        for j, (k, pct) in enumerate(keys):
            assert m[k][n - 1] == kids[(n - 1) * 3 + j]
            assert m[k][n - 1] == ceil(Decimal(S.poverty(2026, n)) * Decimal(pct) / 12)
    assert [m[f"{k}_add"] for k, _ in keys] == kids[24:27]
    a = S.data("benefits_pa")["medicaid_adult"]
    assert adult == a["annual_138"] + [a["annual_138_add"]]
    for n in range(1, 9):
        assert a["annual_138"][n - 1] == ceil(Decimal(S.poverty(2026, n)) * Decimal("1.38"))


def parse_chip():
    rows = {}
    for line in (FIX / "pa_chip_chart.txt").read_text().splitlines():
        m = re.match(r"^\s*(\d+)\s*\$\s*([0-9,]+)\s+-\s+(.*)$", line)
        if m:
            rows[int(m.group(1))] = [int(m.group(2).replace(",", ""))] + dollars(m.group(3))
    return rows


def test_chip_chart_every_cell():
    """H2. PA CHIP Income Guidelines Chart (income effective March 1, 2026), sizes 1 to 10, 13 printed
    amounts per row (130 cells). Each equals the 2026 FPG times 157, 208, 133, 215, 262, 288 or 314
    percent, rounded up."""
    rows = parse_chip()
    assert sorted(rows) == list(range(1, 11))
    c = S.data("benefits_pa")["chip"]
    for n, cells in rows.items():
        i = n - 1
        expect = [c["free_low_1_5"][i], c["free_upper"][i], c["free_low_6_18"][i], c["free_upper"][i],
                  c["infant_low"][i], c["low_65_upper"][i], c["free_upper"][i], c["low_65_upper"][i],
                  c["low_65_upper"][i], c["low_91_upper"][i], c["low_91_upper"][i], c["low_104_upper"][i], c["low_104_upper"][i]]
        assert cells == expect, n
        fpg = Decimal(S.poverty(2026, n))
        for key, pct in (("free_low_1_5", "1.57"), ("free_low_6_18", "1.33"), ("infant_low", "2.15"), ("free_upper", "2.08"),
                         ("low_65_upper", "2.62"), ("low_91_upper", "2.88"), ("low_104_upper", "3.14")):
            assert c[key][i] == ceil(fpg * Decimal(pct)), (n, key)


def test_chip_chart_worked_example():
    """H3. CHIP chart example: "A four-person household with an annual income of $69,840 will have an average
    monthly premium of $65 per child"."""
    text = (FIX / "pa_chip_chart.txt").read_text()
    assert "annual income of $69,840 will have an average monthly premium of $65 per child" in text
    assert B.chip_band(4, 69840, 8) == ("low_65", 65)
    assert B.chip_band(4, 69840, 3) == ("low_65", 65)
    r = call({}, "aid_benefit_screen", household_size=4, monthly_gross=5820, children_ages=[8])
    chip = [p for p in r["programs"] if p["program"] == "CHIP"][0]
    assert chip["your_amount"] == 69840 and chip["children"][0]["average_monthly_premium"] == 65


def test_liheap_table_matches_page_and_method():
    """H4. PA LIHEAP Income Requirements (effective Feb. 1, 2026): 11 cells, each 2026 FPG x 1.50."""
    text = (FIX / "pa_liheap.txt").read_text()
    printed = dollars(text)
    h = S.data("benefits_pa")["liheap"]
    assert printed == h["annual_max"] + [h["annual_max_add"]]
    for n in range(1, 11):
        assert h["annual_max"][n - 1] == ceil(Decimal(S.poverty(2026, n)) * Decimal("1.5"))
    assert "November 2, 2026 through April 23, 2027" in text and h["season"] == "November 2, 2026 through April 23, 2027"


def test_screener_wording_links_and_sources():
    """H5. Every program result carries its limit, source and apply link; under-limit results say the agency decides."""
    r = call({}, "aid_benefit_screen", household_size=3, monthly_gross=2000, children_ages=[0, 4, 7], pregnant=True)
    assert r["say"] == "You may be eligible; the agency decides."
    assert r["apply"]["url"] == "https://www.compass.dhs.pa.gov/home/#/"
    names = [p["program"] for p in r["programs"]]
    assert {"SNAP (food assistance)", "WIC", "School meals", "LIHEAP (heating help)", "CHIP", "Medicaid, adults"} <= set(names)
    for p in r["programs"]:
        assert p["cite"] and p["source_url"].startswith("https://") and p["apply"]["url"].startswith("https://")
        if p["status"] == "under_limit":
            assert p["message"].startswith("You may be eligible; the agency decides.")
        assert "qualif" not in p["message"].lower() or "agency decides" in p["message"]
    by = {p["program"]: p for p in r["programs"]}
    assert by["SNAP (food assistance)"]["limit"] == 4554 and by["SNAP (food assistance)"]["status"] == "under_limit"
    assert by["WIC"]["limit"] == 4212 and by["School meals"]["limit"] == 4212
    assert by["LIHEAP (heating help)"]["limit"] == 40980 and by["LIHEAP (heating help)"]["your_amount"] == 24000
    assert by["Medicaid, pregnant woman"]["limit"] == 4895 and by["Medicaid, child age 6 to 18"]["limit"] == 3028


def test_screener_over_limit_and_elderly_net_rule():
    """H6. Over the PA gross guideline: over_limit, still told they may apply. With a member 60+, FNS says only
    the net limit applies (net 1,800 for 2 people is under 1,804)."""
    r = call({}, "aid_benefit_screen", household_size=2, monthly_gross=4000)
    snap = r["programs"][0]
    assert snap["status"] == "over_limit" and "agency decides" in snap["message"]
    r = call({}, "aid_benefit_screen", household_size=2, monthly_gross=4000, monthly_net=1800, age_60_plus=True)
    assert r["programs"][0]["status"] == "under_limit"
    r = call({}, "aid_benefit_screen", household_size=2, monthly_gross=4000, age_60_plus=True)
    assert r["programs"][0]["status"] == "review"
    assert "error" in call({}, "aid_benefit_screen", household_size=0, monthly_gross=100)
    assert "error" in call({}, "aid_benefit_screen", household_size=2, monthly_gross="$1,000")


# ---- SAI (cases S1 to S12) ----

EXEMPLAR = {
    "a": 166332, "d": 1000, "1": 167332, "2": 0, "3": 167332, "4": 40326, "5a": 2617, "5b": 11188, "6": 71550,
    "7_35pct": 63160, "7": 5200, "8": 130881, "9": 36451, "11": 24789, "12": 48574, "14": 73363, "15": 0,
    "17": 8804, "18": 45255, "19": 12198, "20": 5723, "22": 5723, "24a": 98, "24b": 419, "25": 12220, "26": 0,
    "27": 12737, "28": -7014, "30": 0, "34": 0, "36": 0, "37": 12198,
}


def exemplar_session():
    s = {}
    call(s, "aid_sai_start", award_year="2027-28", dependent=True, married=True, family_size=7, state="PA")
    call(s, "aid_sai_add_person", role="parent", filed_taxes=True, filing_status="single", agi=86334, untaxed_ira=2000,
         ira_rollover=1000, income_earned_from_work=95456, income_tax_paid=28334)
    call(s, "aid_sai_add_person", role="parent_spouse", filed_taxes=True, filing_status="qss", agi=79998, untaxed_ira=1000,
         ira_rollover=2000, income_earned_from_work=85002, income_tax_paid=11992)
    call(s, "aid_sai_add_person", role="student", filed_taxes=True, filing_status="single", agi=5723,
         income_earned_from_work=6755, income_tax_paid=0)
    call(s, "aid_sai_add_assets", group="parents", cash=24789, investments=48574)
    call(s, "aid_sai_add_assets", group="student", cash=0)
    return s


def test_sai_2027_28_formula_a_exemplar():
    """S1. 2027-28 SAI and Pell Grant Eligibility Guide, Appendix L, Table 10 (inputs) and Table 11 (Formula A
    exemplar), pp 46-56: 32 line values, SAI 12,198."""
    r = call(exemplar_session(), "aid_sai_compute")
    L = r["lines"]
    for k, v in EXEMPLAR.items():
        assert L[k] == v, k
    assert L["5a_parts"] == ["1384.112", "1232.529"] and L["5b_parts"] == ["5918.272", "5270.124"]
    assert L["24a_parts"] == ["97.948"] and L["24b_parts"] == ["418.810"]
    assert r["sai"] == 12198 and r["formula"] == "A" and r["assets_counted"] is True


def test_sai_exemplar_pell_is_review_without_2027_28_maximum():
    """S2. No 2027-28 maximum Pell is published (data/pell.toml unverified = true): the tool gives a review flag
    and no award amount. The exemplar family is above both Pell lines: 175% of the 2025 FPG for 7 (48,650) is
    85,138 and 275% is 133,788 (guide Steps 1 and 3), while AGI is 166,332."""
    r = call(exemplar_session(), "aid_sai_compute")
    assert r["pell"]["scheduled_award"] is None
    assert any(f["level"] == "review" and "has not been announced" in f["message"] for f in r["flags"])
    assert r["max_pell_line"] == {"percent": "175", "amount": 85138} and r["min_pell_line"] == {"percent": "275", "amount": 133788}
    assert r["max_pell_indicator"] is None and r["min_pell_indicator"] is None


def test_payroll_hi_example_2026_27():
    """S3. 2026-27 guide, Table A1 Step 1 example, pp 10-11: parent MFJ IEFW 350,000 -> 3,625 + 2,350 = 5,975;
    spouse MFS 96,000 -> 1,392; total HI 7,367."""
    p = S.payroll(S.year("2026-27"), [("mfj", 350000), ("mfs", 96000)])
    assert p["hi_parts"] == ["5975.000", "1392.000"] and p["hi"] == 7367


def test_payroll_oasdi_example_2026_27():
    """S4. 2026-27 guide, Table A1 Step 2 example, p 11: parent MFJ 250,400 -> 15,524.8; spouse Single 150,200 ->
    9,312.4; 24,837.2 rounds to 24,837."""
    p = S.payroll(S.year("2026-27"), [("mfj", 250400), ("single", 150200)])
    assert p["oasdi_parts"] == ["15524.800", "9312.400"] and p["oasdi"] == 24837


def test_payroll_two_mfj_returns_combine():
    """S5. Guide note for Table A1: two returns both MFJ are added together first. 2027-28: 300,000 + 100,000 at MFJ
    gives HI 1.45% x 250,000 + 2.35% x 150,000 = 7,150 and OASDI 6.2% x 352,200 = 21,836.4 -> 21,836."""
    p = S.payroll(S.year("2027-28"), [("mfj", 300000), ("mfj", 100000)])
    assert p["hi"] == 7150 and p["oasdi"] == 21836


def test_rounding_rule():
    """S6. Guide, Notes for Calculating the SAI: 11.549 -> 12, 11.449 -> 11, -11.549 -> -12, -11.449 -> -11."""
    assert [S.rnd(x) for x in ("11.549", "11.449", "-11.549", "-11.449")] == [12, 11, -12, -11]


@pytest.mark.parametrize("yr,value,expect", [
    ("2027-28", -9000, -1958), ("2027-28", -8900, -1958), ("2027-28", 22600, 4972), ("2027-28", 22601, 4972),
    ("2027-28", 45255, 12198), ("2027-28", 50000, 14404), ("2026-27", -8500, -1870), ("2026-27", 21800, 4796),
    ("2026-27", 43901, 11870), ("2026-27", 10000, 2200),
])
def test_aai_table_bands(yr, value, expect):
    """S7. Tables A5/C6 (2026-27 p 13; 2027-28 p 13): band edges. 2027-28 45,255 -> 10,056 + 40% x 5,355 = 12,198
    (Table 11 line 19); 50,000 -> 12,336 + 47% x 4,400 = 14,404. Below -8,900 (2027-28) the table value is -1,958."""
    assert S.aai_contribution(S.year(yr), value) == expect


@pytest.mark.parametrize("yr,value,expect", [
    ("2026-27", 0, 0), ("2026-27", 100000, 40000), ("2026-27", 200000, 82500), ("2026-27", 600000, 290500),
    ("2026-27", 900000, 482500), ("2027-28", 180000, 72000), ("2027-28", 600000, 288000),
])
def test_business_farm_adjustment(yr, value, expect):
    """S8. Tables A3/B2/C4: 2026-27 200,000 -> 70,000 + 50% x 25,000; 600,000 -> 242,500 + 60% x 80,000;
    900,000 -> 452,500 + 30,000. 2027-28 600,000 -> 252,000 + 60% x 60,000."""
    assert S.business_adjust(S.year(yr), value) == expect


def test_max_pell_single_parent_2026_27():
    """S9. Step 1 indicator 2 and GEN-26-01: unmarried HoH parent, family of 3 in PA, AGI 32,000 (2024 FPG 25,820 x
    2.25 = 58,095). SAI = min(calculated, 0), floored at -1,500; scheduled award is the maximum 7,395."""
    s = {}
    call(s, "aid_sai_start", award_year="2026-27", dependent=True, married=False, family_size=3)
    call(s, "aid_sai_add_person", role="parent", filed_taxes=True, filing_status="hoh", agi=32000, income_earned_from_work=32000)
    call(s, "aid_sai_add_person", role="student", filed_taxes=False)
    r = call(s, "aid_sai_compute")
    assert r["single_parent"] is True and r["max_pell_indicator"] == 2 and r["max_pell_line"]["amount"] == 58095
    assert r["sai"] == -1500 and r["pell"]["scheduled_award"] == 7395 and r["assets_counted"] is False


def test_nonfiler_parents_get_minus_1500():
    """S10. Step 1 indicator 1: parents who did not file get SAI -1,500 and no formula."""
    s = {}
    call(s, "aid_sai_start", award_year="2026-27", dependent=True, married=True, family_size=4)
    call(s, "aid_sai_add_person", role="parent", filed_taxes=False)
    call(s, "aid_sai_add_person", role="parent_spouse", filed_taxes=False)
    call(s, "aid_sai_add_person", role="student", filed_taxes=False)
    r = call(s, "aid_sai_compute")
    assert r["max_pell_indicator"] == 1 and r["sai"] == -1500 and r["formula"] == "none"


def test_formula_b_independent_single():
    """S11. Formula B, 2026-27 (pp 14-16), invented student: unmarried, family 1, AGI 30,000, IEFW 30,000, tax 1,200,
    cash 2,000, no benefits. HI 435, OASDI 1,860, IPA 18,310, EEA 0 -> StAI 8,195; 50% = 4,098 (4,097.5 rounds up);
    assets counted (AGI under 60,000 exempts them: 0). Max Pell? 175% of 15,060 = 26,355 < 30,000, so no."""
    s = {}
    call(s, "aid_sai_start", award_year="2026-27", dependent=False, married=False, family_size=1)
    call(s, "aid_sai_add_person", role="student", filed_taxes=True, filing_status="single", agi=30000,
         income_earned_from_work=30000, income_tax_paid=1200)
    call(s, "aid_sai_add_assets", group="student", cash=2000)
    r = call(s, "aid_sai_compute")
    L = r["lines"]
    assert r["formula"] == "B" and L["5a"] == 435 and L["5b"] == 1860 and L["6"] == 18310 and L["7"] == 0
    assert L["9"] == 8195 and L["11"] == 4098 and L["20"] == 0 and r["sai"] == 4098
    assert r["assets_counted"] is False
    assert r["pell"]["status"] == "sai_calculated" and r["pell"]["scheduled_award"] == 3295


def test_formula_c_independent_parent():
    """S12. Formula C, 2027-28 (pp 19-21), invented student: unmarried, HoH, family 2, AGI 70,000, IEFW 70,000,
    tax 4,000, cash 10,000. HI 1,015, OASDI 4,340, IPA (Table C3, 2) 57,050, EEA min(24,500, 5,200) = 5,200 ->
    StAI -1,605; assets 10,000 x 7% = 700; AAI -905; 22% = -199.1 -> -199. Min Pell: single parent, 400% of
    21,150 = 84,600 >= 70,000, indicator 3."""
    s = {}
    call(s, "aid_sai_start", award_year="2027-28", dependent=False, married=False, family_size=2)
    call(s, "aid_sai_add_person", role="student", filed_taxes=True, filing_status="hoh", agi=70000,
         income_earned_from_work=70000, income_tax_paid=4000)
    call(s, "aid_sai_add_assets", group="student", cash=10000)
    r = call(s, "aid_sai_compute")
    L = r["lines"]
    assert r["formula"] == "C" and L["6"] == 57050 and L["7"] == 5200 and L["9"] == -1605
    assert L["18"] == 700 and L["19"] == -905 and L["20"] == -199 and r["sai"] == -199
    assert r["single_parent"] is True and r["min_pell_indicator"] == 3 and r["min_pell_line"]["amount"] == 84600
    assert r["max_pell_indicator"] is None  # 225% of 21,150 = 47,588 < 70,000


# ---- Pell schedule 2026-27 (cases G1 to G8) ----

@pytest.mark.parametrize("sai,mx,mn,status,award", [
    (-1500, False, False, "maximum_pell", 7395), (0, False, False, "maximum_pell", 7395),
    (1000, False, False, "sai_calculated", 6395), (2003, False, False, "sai_calculated", 5390),
    (6655, False, False, "sai_calculated", 740), (6656, False, False, "not_eligible", 0),
    (6656, False, True, "minimum_pell", 740), (14789, False, True, "minimum_pell", 740),
    (14790, False, True, "not_eligible", 0), (20000, True, False, "maximum_pell", 7395),
])
def test_pell_schedule_2026_27(sai, mx, mn, status, award):
    """G1-G10. GEN-26-01: max 7,395, min 740; SAI-calculated Pell = max minus SAI rounded to the nearest $5, only
    while SAI <= max minus min (guide Table 2); minimum Pell needs SAI < 14,790 (twice the max, Pub. L. 119-21)."""
    r = call({}, "aid_pell", award_year="2026-27", sai=sai, max_pell_indicator=mx, min_pell_indicator=mn)
    assert (r["status"], r["scheduled_award"]) == (status, award)


def test_pell_2027_28_is_review():
    """G11. 2027-28 maximum Pell not published: review flag, no number."""
    r = call({}, "aid_pell", award_year="2027-28", sai=1000)
    assert r["scheduled_award"] is None and r["flags"][0]["level"] == "review"


# ---- Dependency, taxes mapping, tools (cases D1 to D3, X1 to X3) ----

def test_dependency_birth_cutoff():
    """D1. Appendix B: 2026-27 independent if born before Jan. 1, 2003; 2027-28 before Jan. 1, 2004."""
    assert call({}, "aid_dependency_check", award_year="2026-27", birth_date="2002-12-31")["status"] == "independent"
    assert call({}, "aid_dependency_check", award_year="2026-27", birth_date="2003-01-01")["status"] == "dependent"
    assert call({}, "aid_dependency_check", award_year="2027-28", birth_date="2003-06-01")["status"] == "independent"
    assert call({}, "aid_dependency_check", award_year="2027-28", birth_date="2004-01-01")["status"] == "dependent"
    r = call({}, "aid_dependency_check", award_year="2027-28", birth_date="2008-01-01", unusual_circumstances=True)
    assert r["status"] == "provisionally_independent"


def test_sai_from_taxes_maps_2025_return_to_2027_28():
    """X1. 2027-28 FAFSA form, 2025 tax return questions: AGI line 11a, income tax paid line 24, earned income line 1z
    + Schedule 1 lines 3 and 6, EITC line 27a. Only 2027-28 takes 2025 returns."""
    facts = {"filing_status": "hoh", "taxpayer": {"dob": "1985-07-01"},
             "w2": [{"owner": "taxpayer", "employer": "Main job", "box1": 32000, "box3": 32000, "box5": 32000}],
             "dependents": [{"name": f"Child {i}", "dob": "2015-07-01", "relationship": "child"} for i in (1, 2)]}
    s = {"tax_facts": copy.deepcopy(facts)}
    call(s, "aid_sai_start", award_year="2026-27", dependent=True, married=False, family_size=3)
    assert "error" in call(s, "aid_sai_from_taxes", role="parent")
    call(s, "aid_sai_start", award_year="2027-28", dependent=True, married=False, family_size=3)
    r = call(s, "aid_sai_from_taxes", role="parent")
    m = {x["field"]: x["value"] for x in r["mapping"]}
    assert m["agi"] == 32000 and m["income_earned_from_work"] == 32000 and m["eitc"] is True
    assert "2027-28 FAFSA" in r["label"] and r["tax_year"] == 2025
    assert s["tax_facts"] == facts


def test_joint_return_blocks_spouse_entry():
    """X2. A joint return entered on the parent already includes the spouse."""
    s = {}
    call(s, "aid_sai_start", award_year="2027-28", dependent=True, married=True, family_size=4)
    call(s, "aid_sai_add_person", role="parent", filed_taxes=True, filing_status="mfj", joint_return=True, agi=90000)
    assert "error" in call(s, "aid_sai_add_person", role="parent_spouse", filed_taxes=True, filing_status="mfj")
    assert "error" in call({}, "aid_sai_compute")
    assert "error" in call(s, "aid_sai_add_person", role="student", filed_taxes=True, filing_status="widow")


def test_pa_state_grant_and_checklist():
    """X3. PHEAA July 30, 2026 release: 2026-27 maximum 6,000. 2027-28 FAFSA form, PA deadlines: Aug. 1, 2027 for
    first-time community college and similar programs, May 1, 2027 for all others; federal deadline June 30, 2028.
    The award formula is not public: always a review flag."""
    r = call({}, "aid_pa_state_grant", award_year="2026-27", first_time=True, program_type="community_college")
    assert r["published_maximum"] == 6000 and r["deadline"] == "2026-08-01"
    assert any(f["level"] == "review" for f in r["flags"])
    r = call({}, "aid_pa_state_grant", award_year="2027-28", first_time=False, program_type="community_college")
    assert r["deadline"] == "2027-05-01" and r["published_maximum"] is None
    c = call({}, "aid_checklist", award_year="2027-28")
    dates = {d["what"]: d["date"] for d in c["dates"]}
    assert dates["FAFSA opens"] == "2026-10-01" and dates["Federal FAFSA deadline (must be received)"] == "2028-06-30"
    assert any(f["level"] == "review" and "corrections" in f["message"] for f in c["flags"])
    c = call({}, "aid_checklist", award_year="2026-27")
    assert {d["what"]: d["date"] for d in c["dates"]}["Last day for FAFSA corrections"] == "2027-09-11"


# ---- Scholarships and scams (cases F1 to F3) ----

def test_scam_check_matches_ftc_signs():
    """F1. FTC, How To Avoid Scholarship and Financial Aid Scams and Government Grant Scams: fees, guarantees,
    account numbers, FSA ID, unentered contests and gift-card payment are warning signs."""
    r = call({}, "aid_scam_check", text="You're a finalist! Your scholarship is guaranteed. Pay the $25 processing fee with a gift card and send your FSA ID and bank account number.")
    ids = {m["id"] for m in r["matched"]}
    assert {"fee", "guarantee", "account_number", "fsa_id", "unentered_contest", "odd_payment"} <= ids
    assert r["verdict"] == "warning_signs_found" and r["report"]["url"] == "https://reportfraud.ftc.gov/"
    for m in r["matched"]:
        assert m["url"].startswith("https://consumer.ftc.gov/")
    clean = call({}, "aid_scam_check", text="The admissions office posted the merit award rules on its website.")
    assert clean["verdict"] == "no_listed_signs_found" and "does not prove" in clean["message"]
    assert "error" in call({}, "aid_scam_check", text="  ")


def test_search_terms_never_invent_scholarships():
    """F2. The helper returns search phrases and official pointers only, never names or amounts."""
    r = call({}, "aid_search_terms", field_of_study="nursing", county="Erie", traits=["first_generation"], affiliations=["4-H"])
    assert "nursing scholarship Pennsylvania" in r["search_terms"]
    assert "Erie County Pennsylvania community foundation scholarship" in r["search_terms"]
    assert not any("$" in t or re.search(r"\d{3,}", t) for t in r["search_terms"])
    urls = {p["url"] for p in r["pointers"]}
    assert "https://www.careeronestop.org/Toolkit/Training/find-scholarships.aspx" in urls
    assert any(p.get("unverified") for p in r["pointers"])
    assert "error" in call({}, "aid_search_terms", traits=["rich"])


def test_no_tool_submits_and_files_are_clean():
    """F3. No aid tool sends or submits; every source URL is https; no em or en dash in any aid file."""
    for t in T.TOOLS:
        assert t.name.startswith("aid_") and len(t.description.split()) < 15
    for key, s in S.data("sources")["sources"].items():
        assert s["url"].startswith("https://"), key
    files = list(AID.rglob("*.py")) + list(AID.rglob("*.toml")) + list(AID.rglob("*.md")) + list(FIX.glob("*.txt"))
    files += [Path(__file__), AID.parents[3] / "docs" / "SPEC-aid.md"]
    for f in files:
        text = f.read_text()
        assert chr(0x2013) not in text and chr(0x2014) not in text, f
    assert "no tool here applies for, sends or submits anything" in " ".join((AID / "SKILL.md").read_text().lower().split())


def test_every_src_key_exists():
    """F4. Each data table's src names a source in sources.toml."""
    keys = set(S.data("sources")["sources"])
    found = []

    def walk(d):
        if isinstance(d, dict):
            for k, v in d.items():
                if k.endswith("src") and isinstance(v, str):
                    found.append(v)
                walk(v)
        elif isinstance(d, list):
            for v in d:
                walk(v)
    for name in ("sai", "pell", "poverty", "benefits_pa", "college"):
        walk(S.data(name))
    assert found and set(found) <= keys
