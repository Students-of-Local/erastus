"""The tax eval set (evals/tax/cases) and SPEC case 12 (published IRS worked examples).

Each case's "expected" must be exactly what the engine computes now, so the set stays a true
answer key for model evals. A change that moves a scored line must update the case file (and say
why in its notes) after the oracles agree again.
"""

import json
from pathlib import Path

import pytest

from erastus.finance.taxes.engine import compute

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted((ROOT / "evals/tax/cases").glob("*.json"))
CASES = {p.stem: json.loads(p.read_text()) for p in FILES}
SCORED = ["f1040.11a", "f1040.15", "f1040.16", "f1040.24", "f1040.27a", "f1040.28", "f1040.34", "f1040.37",
          "pa40.12", "pa40.21", "eit.9", "lst.owed"]
ORACLES = {"ots", "untocaesar", "hand", "none"}

# SPEC case 12: the published answer for each worked example (page in the case "source").
PUBLISHED = {
    "pub596-ex2-grey": {"f1040.11b": 33555, "eic.earned": 33030, "f1040.27a": 6498},
    "pub970-aotc-phase": {"f8863.1": 2500, "f8863.7": 1875, "f8863.8": 750},
    "pub970-llc-phase": {"f8863.12": 1320, "f8863.18": 1254},
    "pub970-sli-ex1": {"s1.21": 400},
    "pub970-sli-ex2": {"s1.21": 1250},
}
REFUSED = {
    "refused-ssa1099": ["unsupported:ssa-1099"],
    "refused-1099r": ["unsupported:1099-r"],
    "pub596-ex1-jamie": ["unsupported:ssa-1099", "unsupported:1099-r"],
}


def test_set_size_and_oracles():
    assert len(CASES) >= 30
    assert sum(c["oracle"] == "ots" for c in CASES.values()) >= 20
    assert sum(c["source"].startswith("IRS Pub") for c in CASES.values()) >= 3


@pytest.mark.parametrize("cid", sorted(CASES))
def test_case_shape(cid):
    c = CASES[cid]
    assert set(c) == {"id", "source", "oracle", "documents", "facts", "expected", "notes"}
    assert c["id"] == cid and c["oracle"] in ORACLES and c["documents"].strip() and c["notes"].strip()
    assert set(c["expected"]) == set(SCORED) | {"outcome"}
    assert "\u2014" not in json.dumps(c, ensure_ascii=False) and "\u2013" not in json.dumps(c, ensure_ascii=False)


@pytest.mark.parametrize("cid", sorted(CASES))
def test_expected_is_engine_output(cid):
    c = CASES[cid]
    out = compute(c["facts"])
    got = {k: out["lines"].get(k, 0) for k in SCORED}
    got["outcome"] = out["outcome"]
    assert got == c["expected"]


@pytest.mark.parametrize("cid", sorted(PUBLISHED))
def test_case12_published_answer(cid):
    lines = compute(CASES[cid]["facts"])["lines"]
    assert {k: lines.get(k) for k in PUBLISHED[cid]} == PUBLISHED[cid]


@pytest.mark.parametrize("cid", sorted(REFUSED))
def test_refused_documents(cid):
    out = compute(CASES[cid]["facts"])
    assert out["outcome"] == "needs_human"
    codes = {f["code"] for f in out["flags"] if f["level"] == "refuse"}
    assert set(REFUSED[cid]) <= codes


def test_documents_carry_the_w2_box1_amounts():
    """The documents are what the model reads: every W-2 box 1 in the facts appears in them."""
    for c in CASES.values():
        for w in c["facts"].get("w2", []):
            assert f"{w['box1']:,.2f}" in c["documents"], c["id"]
