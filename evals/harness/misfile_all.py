"""Every misfile on the hand cases: each free-text line x kind x field x amount (or sum of two)
written in it, one at a time, on top of a perfect reader (docs/EVALS.md, Scale).

    .venv/bin/python evals/harness/misfile_all.py

Exits 1 on any silent wrong.
"""

import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests")]
import test_v3_pipeline as P  # noqa: E402

H, X = P.H, P.X
KINDS = ("business", "deductions", "payments", "pa")


def misfiles(case: dict):
    """Yield (line, kind, field, amount, silent_wrong, wrong lines) for every misfile of one case."""
    for line in X.split_documents(case["documents"]):
        if X.read_form(line)["kind"] or not X.has_amounts(line):
            continue
        amounts = X.money_amounts(X._BARE_YEAR.sub(" ", X._ANY_DATE.sub(" ", line)))
        pool = sorted(set(amounts + [a + b for a, b in itertools.combinations(amounts[:8], 2)]))
        for kind in KINDS:
            for field in [f for f in X.SPECS[kind] if f in X.LABELS]:
                for amt in pool:
                    def model(msgs, kw, line=line, kind=kind, field=field, amt=amt):
                        fmt = kw.get("fmt") or {}
                        if "kinds" in fmt.get("properties", {}):
                            return {"kinds": list(KINDS)}
                        out = P.perfect(msgs, kw, case)
                        text = msgs[-1]["content"].split("\n\nCheck again.")[0]
                        if text == line and set(X.schema_for(kind)["properties"]) == set(fmt.get("properties", {})):
                            return {**out, field: str(amt)}
                        return out
                    real_chat = H.chat
                    H.chat = lambda m, msgs, **kw: {"message": {"content": json.dumps(model(msgs, kw))}}
                    try:
                        lines, info = H.run_v3("stand-in", case)
                    finally:
                        H.chat = real_chat  # never leak the stand-in to other users of the harness
                    yield line, kind, field, amt, P.judged(case, lines, info)["silent_wrong"], H.score(lines, case)["wrong"]


def main():
    runs, bad = 0, []
    for path in P.CASES:
        for line, kind, field, amt, silent, wrong in misfiles(json.loads(path.read_text())):
            runs += 1
            if silent:
                bad.append({"case": path.stem, "kind": kind, "field": field, "amount": amt, "wrong": wrong})
    print(json.dumps({"runs": runs, "silent_wrongs": len(bad), "first": bad[:20]}, indent=1))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
