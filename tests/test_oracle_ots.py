"""SPEC case 11: OpenTaxSolver 2025 v23.07 on the eval cases (and the UntoCaesar golden returns).

tools/ots_adapter.py fills OTS's own templates from our facts, runs the binaries and maps OTS's
lines to our keys. Every line both sides print must be equal, except the pairs listed in KNOWN,
each explained in docs/EVALS-oracles.md. A KNOWN entry is exact: if the difference changes or
goes away, the test fails so the list stays true. Skips when the OTS binaries are absent (set
ERASTUS_OTS_DIR to the OpenTaxSolver2025_23.07_linux64 folder).
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import ots_adapter as O  # noqa: E402
import untocaesar_adapter as U  # noqa: E402

from erastus.finance.taxes.engine import compute  # noqa: E402

pytestmark = pytest.mark.skipif(not O.available(), reason=f"OpenTaxSolver binaries not found under {O.ots_dir()}/mybin")

CASES = {json.loads(p.read_text())["id"]: json.loads(p.read_text()) for p in sorted((ROOT / "evals/tax/cases").glob("*.json"))}
RUNNABLE = sorted(k for k, c in CASES.items() if c["expected"]["outcome"] != "needs_human")

# Lines that must be compared on every federal return and every PA-40.
CORE = ("f1040.9", "f1040.11a", "f1040.12e", "f1040.15", "f1040.16", "f1040.24", "f1040.33", "pa40.9", "pa40.12", "pa40.24")

# {case: {line: (ours, ots)}}; reasons in docs/EVALS-oracles.md.
D1 = {"s8812.27": (306, 225), "f1040.28": (306, 225), "f1040.32": (306, 225), "f1040.33": (306, 225), "f1040.34": (306, 225)}
R2 = {"pa40.29": (0, 1), "pa40.30": (0, 1)}
KNOWN = {
    "mfj-3-children-part-iib-binds": D1,  # OTS skips Part II-B when line 16b is exactly $5,100
    "pub970-aotc-phase": R2,  # OTS subtracts PA-40 line 12 with cents ($5,065.50)
    "pub970-sli-ex1": R2,
    "pub970-sli-ex2": R2,
}
R1_TP = {"sse_tp.13": (3752, 3751), "s1.15": (3752, 3751), "s1.26": (3752, 3751), "f1040.10": (3752, 3751),
         "f1040.11a": (49348, 49349), "f1040.11b": (49348, 49349), "f1040.15": (26878, 26879)}
KNOWN_GOLDEN = {  # OTS Schedule SE keeps cents on lines 4a to 13 (R1)
    "freelancer-schedule-c": R1_TP,
    "mfj-one-business-each": {"sse_sp.12": (1483, 1484), "s2.4": (3927, 3928), "s2.21": (3927, 3928), "f1040.23": (3927, 3928),
                              "f1040.24": (8031, 8032), "f1040.37": (5031, 5032)},
    "w2-plus-side-business": {"sse_sp.12": (1483, 1484), "s2.4": (1483, 1484), "s2.21": (1483, 1484), "f1040.23": (1483, 1484),
                              "f1040.24": (4045, 4046), "f1040.37": (1045, 1046)},
}


def check(facts, known):
    out = compute(facts)
    ours = out["lines"]
    theirs = O.compute_ots(facts, ours)
    shared = [k for k in theirs if k in ours]
    assert not [k for k in CORE if k not in shared], "a core line was not compared"
    assert O.compare(ours, theirs) == known
    return len(shared)


@pytest.mark.parametrize("cid", RUNNABLE)
def test_eval_case_matches_ots(cid):
    assert check(CASES[cid]["facts"], KNOWN.get(cid, {})) >= 40


GOLDEN = [c for c in (sorted(p.name for p in U.golden_dir().iterdir()) if U.golden_dir().is_dir() else [])
          if U.load_case(c)["expected"]["outcome"] == "prepared"]


@pytest.mark.parametrize("name", GOLDEN)
def test_untocaesar_golden_matches_ots(name):
    facts = U.convert(U.load_case(name)["input"])
    assert check(facts, KNOWN_GOLDEN.get(name, {})) >= 40


def test_known_lists_name_real_cases():
    assert set(KNOWN) <= set(RUNNABLE)


def test_template_fill_keeps_order_and_rejects_unknown_labels():
    t = "Title:  X\n\nStatus  Single  { a }\nL1  { gross }\n\t\t;\nL2  ;  { multi\n line }\nL3\t;\n"
    got = O.fill_template(t, {"Status": "Married/Joint", "L1": "10 ;", "L2": "5 ;"})
    assert got.splitlines() == ["Title:  X", "", "Status\tMarried/Joint", "L1\t10 ;", "L2\t5 ; {", " line }", "L3\t;"]
    with pytest.raises(O.OTSError):
        O.fill_template(t, {"L9": "1 ;"})
