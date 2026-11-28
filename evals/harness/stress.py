"""Run the v3 pipeline with every stand-in model on generated cases (docs/EVALS.md, Scale).

    .venv/bin/python evals/harness/stress.py START COUNT [WORKERS] [OUT.json]

A silent wrong from any stand-in, or a perfect reader that does not pass, is a failure; each is
listed by seed and stand-in. Exits 1 when any failure is found.
"""

import json
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "evals/tax")]
import generate as G  # noqa: E402
import test_v3_pipeline as P  # noqa: E402

H = P.H
# name: (stand-in, must pass). The rest must never be silently wrong.
STANDINS = {
    "perfect": (P.perfect, True), "kind_flipper": (P._mutated(P._flip_kinds), True),
    "empty": (P.empty, False), "liar": (P.liar, False), "confuser": (P._mutated(P._confuse), False),
    "swapper": (P.swapper, False), "dropper": (P.dropper, False), "status_flipper": (P.status_flipper, False),
    "notes_skipper": (P.notes_skipper, False), "fuzzer": (P.fuzzer, False),
}


def one(seed: int) -> list[dict]:
    case = G.make(seed)
    bad = []
    for name, (fn, must_pass) in STANDINS.items():
        H.chat = lambda model, msgs, _fn=fn, **kw: {"message": {"content": json.dumps(_fn(msgs, kw, case))}}
        try:
            lines, info = H.run_v3("stand-in", case)
        except Exception as e:  # a crash is a failure too
            bad.append({"seed": seed, "standin": name, "why": f"crash {type(e).__name__}: {e}"})
            continue
        j = P.judged(case, lines, info)
        if j["silent_wrong"]:
            bad.append({"seed": seed, "standin": name, "why": "silent wrong", "wrong": H.score(lines, case)["wrong"]})
        elif must_pass and not j["pass"]:
            bad.append({"seed": seed, "standin": name, "why": f"no pass: {info['outcome']}", "wrong": H.score(lines, case)["wrong"]})
    return bad


def main():
    start, count = int(sys.argv[1]), int(sys.argv[2])
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    with Pool(workers) as pool:
        bad = [b for chunk in pool.imap(one, range(start, start + count), chunksize=50) for b in chunk]
    by = {}
    for b in bad:
        by.setdefault(f"{b['standin']}: {b['why'].split(':')[0]}", []).append(b["seed"])
    summary = {"seeds": [start, start + count], "cases": count, "standins": list(STANDINS), "runs": count * len(STANDINS),
               "failures": len(bad), "by_kind": {k: {"count": len(v), "first_seeds": v[:10]} for k, v in sorted(by.items())}}
    print(json.dumps(summary, indent=1))
    if len(sys.argv) > 4:
        Path(sys.argv[4]).write_text(json.dumps({**summary, "details": bad[:2000]}, indent=1) + "\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
