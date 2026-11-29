"""Outside check: the engine reproduces every row of the printed 2025 Tax Table and EIC Table."""

import json
from pathlib import Path

from erastus.finance.taxes import tables
from erastus.finance.taxes.yeardata import load

FIX = Path(__file__).parent / "fixtures"
FED = load(2025).federal


def test_every_tax_table_row():
    rows = json.loads((FIX / "tax_table_2025.json").read_text())["rows"]
    assert len(rows) == 2062
    bad = []
    for lo, hi, *printed in rows:
        for status, want in zip(("single", "mfj", "mfs", "hoh"), printed):
            for ti in {lo, hi - 1}:
                got = tables.tax_on(ti, status, FED)
                if got != want:
                    bad.append((lo, hi, status, ti, want, got))
    assert not bad, bad[:10]


def test_tax_rows_are_contiguous():
    rows = json.loads((FIX / "tax_table_2025.json").read_text())["rows"]
    assert rows[0][0] == 0 and rows[-1][1] == 100000
    assert all(a[1] == b[0] for a, b in zip(rows, rows[1:]))


def test_every_eic_table_row():
    rows = [r for r in json.loads((FIX / "eic_table_2025.json").read_text())["rows"] if r[0] >= 1]
    assert len(rows) >= 1340
    bad = []
    for lo, hi, *printed in rows:
        for col, want in enumerate(printed):
            kids, mfj = col % 4, col >= 4
            for amount in {lo, hi - 1}:
                got = tables.eic_table(amount, kids, mfj, FED["eic"])
                if got != want:
                    bad.append((lo, hi, kids, mfj, amount, want, got))
    assert not bad, bad[:10]
