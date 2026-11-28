"""Every stand-in model on 120 generated returns (evals/tax/generate.py, docs/EVALS.md Scale).

The full run is `evals/harness/stress.py 1 30000`; this keeps a slice of it in the suite so a rule
change that breaks reading on wording the 36 hand cases lack fails here first.
"""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "evals/harness"), str(ROOT / "evals/tax")]
import generate as G  # noqa: E402
import stress as S  # noqa: E402


def test_generator_is_deterministic_and_invented():
    a, b = G.make(7), G.make(7)
    assert a == b and a["source"] == "invented" and a["id"] == "gen-7"
    assert G.make(8)["documents"] != a["documents"]


@pytest.mark.parametrize("block", range(4))
def test_no_standin_fails_on_generated_cases(block):
    bad = [b for seed in range(50000 + 30 * block, 50000 + 30 * (block + 1)) for b in S.one(seed)]
    assert bad == [], bad[:5]
