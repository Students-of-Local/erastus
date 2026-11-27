"""Summarize evals/runs/*.jsonl into a pass-rate table (Markdown on stdout, JSON beside it)."""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def summarize(run_dir: Path) -> list[dict]:
    rows = []
    for p in sorted(run_dir.glob("*.jsonl")):
        recs = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
        if not recs:
            continue
        by = defaultdict(list)
        for r in recs:
            by[(r["model"], r["variant"])].append(r)
        for (model, variant), rs in by.items():
            right = sum(r["right"] for r in rs)
            total = sum(r["total"] for r in rs)
            rows.append({
                "model": model, "variant": variant, "cases": len(rs),
                "passed": sum(r["pass"] for r in rs),
                "pass_rate": round(sum(r["pass"] for r in rs) / len(rs), 3),
                "line_accuracy": round(right / total, 3) if total else 0.0,
                "median_seconds": sorted(r["seconds"] for r in rs)[len(rs) // 2],
            })
    order = {"baseline": 0, "v0": 1, "v1": 2, "v2": 3, "v3": 4}
    return sorted(rows, key=lambda r: (r["model"], order.get(r["variant"], 9)))


def main():
    run_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "evals/runs"
    rows = summarize(run_dir)
    print("| Model | Variant | Cases | Passed | Pass rate | Line accuracy | Median s |")
    print("| --- | --- | --- | --- | --- | --- | --- |")
    for r in rows:
        print(f"| {r['model']} | {r['variant']} | {r['cases']} | {r['passed']} | {r['pass_rate']:.0%} | {r['line_accuracy']:.0%} | {r['median_seconds']} |")
    (run_dir / "summary.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
