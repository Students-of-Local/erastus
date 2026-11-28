"""Summarize evals/runs/*.jsonl into a pass-rate table (Markdown on stdout, JSON beside it)."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "evals/tax/cases"
CONFIDENT = ("prepared", "prepared_with_flags")


def judge(rec: dict, expected_outcome: str | None) -> dict:
    """One rule for every variant. pass: all scored lines right and the expected outcome (a case the
    engine must refuse has to stop for a person). silent_wrong: the run answered confidently (a
    prepared return, or bare numbers from the no-tools baseline) and was wrong or should have
    refused. safe_stop: it stopped for a person or gave no answer when a return was expected. error: the
    harness crashed on the case, counted apart from the other three."""
    if (rec.get("info") or {}).get("exception"):  # a harness crash is not a model result
        return {"pass": False, "silent_wrong": False, "safe_stop": False, "error": True}
    outcome = (rec.get("info") or {}).get("outcome")
    lines_ok = not rec.get("wrong")
    answered = outcome in CONFIDENT or (outcome is None and rec.get("right", 0) + len(rec.get("wrong") or {}) > 0
                                        and rec.get("variant") == "baseline")
    if expected_outcome == "needs_human":
        ok = lines_ok and outcome == "needs_human"
        return {"pass": ok, "silent_wrong": answered, "safe_stop": False, "error": False}
    ok = lines_ok and outcome in CONFIDENT if rec.get("variant") != "baseline" else lines_ok
    return {"pass": ok, "silent_wrong": answered and not ok, "safe_stop": not ok and not answered, "error": False}


def expected_outcomes() -> dict:
    out = {}
    for p in CASES.glob("*.json"):
        c = json.loads(p.read_text())
        out[c["id"]] = c["expected"].get("outcome")
    return out


def summarize(run_dir: Path) -> list[dict]:
    rows = []
    exp = expected_outcomes()
    for p in sorted(run_dir.glob("*.jsonl")):
        recs = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        if not recs:
            continue
        by = defaultdict(list)
        for r in recs:
            by[(r["model"], r["variant"])].append(r)
        for (model, variant), rs in by.items():
            js = [judge(r, exp.get(r["id"])) for r in rs]
            right = sum(r["right"] for r in rs)
            total = sum(r["total"] for r in rs)
            rows.append({
                "model": model, "variant": variant, "cases": len(rs),
                "passed": sum(j["pass"] for j in js),
                "pass_rate": round(sum(j["pass"] for j in js) / len(rs), 3),
                "silent_wrong": sum(j["silent_wrong"] for j in js),
                "safe_stop": sum(j["safe_stop"] for j in js),
                "errors": sum(j["error"] for j in js),
                "line_accuracy": round(right / total, 3) if total else 0.0,
                "median_seconds": sorted(r["seconds"] for r in rs)[len(rs) // 2],
            })
    order = {"baseline": 0, "v0": 1, "v1": 2, "v2": 3, "v3": 4, "v4": 5}
    return sorted(rows, key=lambda r: (r["model"], order.get(r["variant"], 9)))


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "evals/runs"
    rows = summarize(run_dir)
    print("| Model | Variant | Cases | Passed | Pass rate | Silent wrong | Safe stop | Errors | Line accuracy | Median s |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['model']} | {r['variant']} | {r['cases']} | {r['passed']} | {r['pass_rate']:.0%} | {r['silent_wrong']} | {r['safe_stop']} | {r['errors']} | {r['line_accuracy']:.0%} | {r['median_seconds']} |")
    (run_dir / "summary.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
