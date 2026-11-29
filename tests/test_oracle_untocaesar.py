"""SPEC case 10: UntoCaesar golden 2025 returns (cross-checked against OpenTaxSolver).

Each golden input.json is converted to this engine's facts by tools/untocaesar_adapter.py. For a
prepared case every line UntoCaesar prints must equal ours (a line we leave blank counts as 0,
SPEC rule 8). For a refused case we must refuse with a matching reason, or the difference is a
documented scope difference in docs/EVALS-oracles.md. Skips when the UntoCaesar checkout is absent
(set ERASTUS_UNTOCAESAR_DIR).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import untocaesar_adapter as U  # noqa: E402

from erastus.finance.taxes import tables, yeardata  # noqa: E402
from erastus.finance.taxes.engine import compute  # noqa: E402

GOLDEN = U.golden_dir()
pytestmark = pytest.mark.skipif(not GOLDEN.is_dir(), reason=f"UntoCaesar golden cases not found at {GOLDEN}")

CASES = sorted(p.name for p in GOLDEN.iterdir() if (p / "expected.json").is_file()) if GOLDEN.is_dir() else []

# UntoCaesar refuses; we refuse too, with this flag code.
SAME_REFUSAL = {
    "refuse-1099r": "unsupported:1099-r",
    "refuse-ssa1099": "unsupported:ssa-1099",
    "refuse-amt-withheld-two-w2-one-employer": "form_8959_withheld",
}
# UntoCaesar v0 refuses; this engine covers the situation (SPEC section 2). The line that proves
# we handled it must be present; the amounts are checked by the OpenTaxSolver eval cases.
WE_COVER = {
    "refuse-1099g": ("s1.7", 6000),
    "refuse-qualified-dividends": ("qdcg.2", 300),
    "refuse-schedule-b-interest": ("sb.2", 1600),
    "refuse-eic-one-child": ("eic.kids", 1),
}
NOT_ENGINE = {
    "misread-w2-box1": "A conversation-level check (the person rejects a misread box at confirm); the engine gets confirmed facts only.",
}


def run(name):
    case = U.load_case(name)
    facts = U.convert(case["input"])
    out = compute(facts)
    assert out["outcome"] != "invalid", out.get("errors")
    return case["expected"], facts, out


def test_every_case_has_a_disposition():
    known = set(SAME_REFUSAL) | set(WE_COVER) | set(NOT_ENGINE) | {"refuse-eic-child-not-dependent"}
    for name in CASES:
        exp = U.load_case(name)["expected"]
        assert exp["outcome"] == "prepared" or name in known, f"{name}: new UntoCaesar case with no disposition"


@pytest.mark.parametrize("name", [c for c in CASES if U.load_case(c)["expected"]["outcome"] == "prepared"])
def test_prepared_lines_equal(name):
    exp, facts, out = run(name)
    assert out["outcome"] in ("prepared", "prepared_with_flags")
    assert not [f for f in out["flags"] if f["level"] == "refuse"]
    lines = out["lines"]
    unmapped = [k for k in exp["lines"] if U.our_key(k, facts) is None]
    assert not unmapped, f"no matching line key for {unmapped}"
    got = {k: lines.get(U.our_key(k, facts), 0) for k in exp["lines"]}
    assert got == exp["lines"]


@pytest.mark.parametrize("name", sorted(SAME_REFUSAL))
def test_same_refusal(name):
    exp, _, out = run(name)
    assert exp["outcome"] == "refused"
    assert out["outcome"] == "needs_human"
    flag = [f for f in out["flags"] if f["code"] == SAME_REFUSAL[name]]
    assert flag and flag[0]["level"] == "refuse" and flag[0]["cite"]


@pytest.mark.parametrize("name", sorted(WE_COVER))
def test_scope_difference_we_cover(name):
    exp, _, out = run(name)
    assert exp["outcome"] == "refused"
    assert out["outcome"] in ("prepared", "prepared_with_flags")
    key, value = WE_COVER[name]
    assert out["lines"][key] == value


@pytest.mark.xfail(strict=True, reason="Known gap, docs/EVALS-oracles.md U1: facts cannot name an EIC qualifying child who is not a dependent")
def test_eic_child_not_dependent():
    """Pub 596 Rule 8: an EIC qualifying child need not be a dependent (no support test). The
    facts hold dependents only, so the engine computes no-child EIC and misses the credit. This
    fails loudly once the facts can carry such a child."""
    _, facts, out = run("refuse-eic-child-not-dependent")
    e = yeardata.load(2025).federal["eic"]
    assert out["lines"].get("f1040.27a", 0) == tables.eic_table(30000, 1, False, e)


@pytest.mark.parametrize("name", sorted(NOT_ENGINE))
def test_not_an_engine_case(name):
    pytest.skip(NOT_ENGINE[name])
