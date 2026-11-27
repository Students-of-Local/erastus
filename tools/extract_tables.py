"""Parse the printed 2025 Tax Table (i1040) and EIC Table (Pub 596) into test fixtures.

Usage: python3 -I tools/extract_tables.py <i1040gi--2025.pdf> <p596--2025.pdf> <out_dir>
Needs pdftotext (poppler). Records each source's sha256 so the fixture names what it came from.
"""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

NUM = r"(\d{1,3}(?:,\d{3})*|\d+)"


def text(pdf):
    return subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True, check=True).stdout


def n(s):
    return int(s.replace(",", ""))


def tax_table(src):
    rows = {}
    pat = re.compile(r"\b" + r"\s+".join([NUM] * 6) + r"\b")
    started = False
    for line in src.splitlines():
        if "2025 Tax Table" in line:
            started = True
        if not started:
            continue
        if "2025 Tax Computation Worksheet" in line and rows:
            break
        for m in pat.finditer(line):
            lo, hi, *tax = (n(g) for g in m.groups())
            if hi > lo and hi - lo in (5, 10, 25, 50) and lo < 100000:
                rows[lo] = [lo, hi, *tax]
    # pdftotext splits the $5-$15 and $15-$25 rows across lines; these two were read from the
    # rendered page 68 of i1040gi--2025.pdf: tax $1 and $2 in every column.
    rows.setdefault(5, [5, 15, 1, 1, 1, 1])
    rows.setdefault(15, [15, 25, 2, 2, 2, 2])
    return [rows[k] for k in sorted(rows)]


def eic_table(src):
    rows = {}
    pat = re.compile(r"\b" + r"\s+".join([NUM] * 10) + r"\b")
    started = False
    for line in src.splitlines():
        if "Your credit is" in line:
            started = True
        if not started:
            continue
        for m in pat.finditer(line):
            lo, hi, *amt = (n(g) for g in m.groups())
            if hi > lo and hi - lo <= 50 and lo < 70000:
                rows[lo] = [lo, hi, *amt]
    return [rows[k] for k in sorted(rows)]


def main():
    i1040, p596, out = sys.argv[1:4]
    meta = lambda p: {"file": Path(p).name, "sha256": hashlib.sha256(Path(p).read_bytes()).hexdigest()}
    tt = tax_table(text(i1040))
    et = eic_table(text(p596))
    Path(out, "tax_table_2025.json").write_text(json.dumps({"source": meta(i1040), "columns": ["at_least", "less_than", "single", "mfj", "mfs", "hoh"], "rows": tt}))
    Path(out, "eic_table_2025.json").write_text(json.dumps({"source": meta(p596), "columns": ["at_least", "less_than", "s0", "s1", "s2", "s3", "j0", "j1", "j2", "j3"], "rows": et}))
    print(len(tt), "tax table rows;", len(et), "EIC rows")


if __name__ == "__main__":
    main()
