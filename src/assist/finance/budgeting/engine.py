"""Budget arithmetic: frequency conversion, zero-based view, 50/30/20, emergency fund, goals.

Pure functions, no I/O except reading the packaged rules file once. Money is whole cents (int)
inside and a two-decimal string on the way out (SPEC-budgeting rule 2). Rule numbers below refer
to docs/SPEC-budgeting.md.
"""

from __future__ import annotations

import tomllib
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from assist.core.money import D

# Rule 3: monthly = amount * num / den.
FREQUENCIES = {
    "weekly": (52, 12), "biweekly": (26, 12), "semimonthly": (2, 1),
    "monthly": (1, 1), "quarterly": (1, 3), "annual": (1, 12),
}
CATEGORIES = ("needs", "wants", "savings", "debt")
ESSENTIAL_DEFAULT = {"needs": True, "debt": True, "wants": False, "savings": False}
SINKING = ("quarterly", "annual")


@lru_cache(maxsize=1)
def rules() -> dict:
    with open(Path(__file__).parent / "data" / "rules.toml", "rb") as fh:
        return tomllib.load(fh)


def cents(dollars) -> int:
    return int((D(dollars) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def money(c: int) -> str:
    sign = "-" if c < 0 else ""
    c = abs(c)
    return f"{sign}{c // 100}.{c % 100:02d}"


def monthly_cents(amount, frequency: str) -> int:
    n, d = FREQUENCIES[frequency]
    return int((D(amount) * 100 * n / d).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def pct1(part: int, whole: int) -> float:
    """Percent rounded half up to one decimal (rules 8 and 13)."""
    return float((Decimal(part) * 100 / Decimal(whole)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def months_between(a: date, b: date) -> int:
    """Whole months from a to b, floored at 0 (rule 11)."""
    m = (b.year - a.year) * 12 + (b.month - a.month) - (1 if b.day < a.day else 0)
    return max(m, 0)


def _essential(e: dict) -> bool:
    return e["essential"] if e.get("essential") is not None else ESSENTIAL_DEFAULT[e["category"]]


def totals(budget: dict) -> dict:
    """Monthly cents: income, each category, outflow and left to assign."""
    t = {"income": sum(monthly_cents(i["amount"], i["frequency"]) for i in budget.get("income", []))}
    for c in CATEGORIES:
        t[c] = sum(monthly_cents(e["amount"], e["frequency"]) for e in budget.get("expenses", []) if e["category"] == c)
    t["outflow"] = sum(t[c] for c in CATEGORIES)
    t["left_to_assign"] = t["income"] - t["outflow"]
    return t


def summary(budget: dict) -> dict:
    t = totals(budget)
    items = [{"name": i["name"], "kind": "income", "amount": money(cents(i["amount"])), "frequency": i["frequency"],
              "monthly": money(monthly_cents(i["amount"], i["frequency"]))} for i in budget.get("income", [])]
    items += [{"name": e["name"], "kind": e["category"], "amount": money(cents(e["amount"])), "frequency": e["frequency"],
               "monthly": money(monthly_cents(e["amount"], e["frequency"])), "essential": _essential(e)}
              for e in budget.get("expenses", [])]
    sinking = [{"name": e["name"], "amount": money(cents(e["amount"])), "frequency": e["frequency"],
                "set_aside_monthly": money(monthly_cents(e["amount"], e["frequency"]))}
               for e in budget.get("expenses", []) if e["frequency"] in SINKING]
    flags = []
    if t["left_to_assign"] < 0:
        flags.append({"level": "review", "message": f"Planned outflows are {money(-t['left_to_assign'])} more than income each month. Cut or move expenses until left_to_assign is 0 or more.", "cite": "SPEC-budgeting rule 6"})
    out = {k: money(v) for k, v in t.items()}
    out.update({"items": items, "sinking_funds": sinking, "flags": flags})
    return out


def rule_50_30_20(budget: dict) -> dict:
    t, r = totals(budget), rules()["rule_50_30_20"]
    if t["income"] <= 0:
        return {"error": "Add take-home income first (budget_add_income); the shares are percent of income."}
    groups = {"needs": t["needs"], "wants": t["wants"], "savings_and_debt": t["savings"] + t["debt"]}
    out = {"label": r["label"], "rule_of_thumb": True, "income": money(t["income"]), "shares": {}, "targets": {}, "difference": {}}
    for g, actual in groups.items():
        target = int((Decimal(t["income"]) * r[g] / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        out["shares"][g] = pct1(actual, t["income"])
        out["targets"][g] = money(target)
        out["difference"][g] = money(actual - target)
    out["shares"]["unassigned"] = pct1(t["left_to_assign"], t["income"])
    out["target_percent"] = {g: r[g] for g in groups}
    return out


def emergency_fund(budget: dict, saved=0) -> dict:
    r = rules()["emergency_fund"]
    ess = sum(monthly_cents(e["amount"], e["frequency"]) for e in budget.get("expenses", []) if _essential(e))
    have = cents(saved)
    targets = {"starter": r["starter_dollars"] * 100}
    names = {1: "one_month", 3: "three_months", 6: "six_months"}
    for m in r["months"]:
        targets[names[m]] = ess * m
    return {
        "essential_monthly": money(ess), "saved": money(have),
        "targets": {k: money(v) for k, v in targets.items()},
        "gaps": {k: money(max(v - have, 0)) for k, v in targets.items()},
        "label": r["label"], "cfpb": r["cfpb"], "rule_of_thumb": True,
        "cite": rules()["sources"][r["src"]]["url"],
    }


def monthly_needed(goal: dict, as_of: date) -> tuple[int, int, int]:
    """(months_left, remaining cents, monthly cents rounded up) for one goal (rule 11)."""
    left = months_between(as_of, date.fromisoformat(goal["target_date"]))
    remaining = max(cents(goal["target"]) - cents(goal.get("saved", 0)), 0)
    each = int((Decimal(remaining) / max(left, 1)).to_integral_value(rounding=ROUND_CEILING))
    return left, remaining, each


def _due_flag(goal: dict, left: int, remaining: int) -> list[dict]:
    if left == 0 and remaining > 0:
        return [{"level": "review", "message": f"Goal {goal['name']} is due this month or past due; the whole remaining amount is shown as needed now. Ask whether to move the date.", "cite": "SPEC-budgeting rule 11"}]
    return []


def order(goals: list[dict]) -> list[dict]:
    return sorted(goals, key=lambda g: (g.get("priority", 3), g["target_date"], g["name"].lower()))


def goal_plan(budget: dict, as_of: date) -> dict:
    available = max(totals(budget)["left_to_assign"], 0)
    pool, rows, flags, need_total = available, [], [], 0
    for g in order(budget.get("goals", [])):
        left, remaining, each = monthly_needed(g, as_of)
        give = min(each, pool)
        pool -= give
        need_total += each
        flags += _due_flag(g, left, remaining)
        rows.append({"name": g["name"], "priority": g.get("priority", 3), "target_date": g["target_date"],
                     "months_left": left, "remaining": money(remaining), "monthly_needed": money(each),
                     "allocated": money(give), "short": money(each - give), "covered": give == each})
    return {"available": money(available), "goals": rows, "total_needed": money(need_total),
            "covers_all": need_total <= available, "unassigned_after_goals": money(pool), "flags": flags}


def goal_progress(goal: dict, as_of: date) -> dict:
    target, saved, start = cents(goal["target"]), cents(goal.get("saved", 0)), cents(goal.get("start_saved", 0))
    created, due = date.fromisoformat(goal["created"]), date.fromisoformat(goal["target_date"])
    total = months_between(created, due)
    elapsed = min(months_between(created, as_of), total)
    if total == 0:
        expected = target
    else:
        expected = int((Decimal(start) + Decimal(target - start) * elapsed / total).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    status = "reached" if saved >= target else ("on_track" if saved >= expected else "behind")
    left, remaining, each = monthly_needed(goal, as_of)
    return {"name": goal["name"], "target": money(target), "saved": money(saved),
            "percent_done": pct1(saved, target) if target else 100.0, "expected_by_now": money(expected),
            "status": status, "months_left": left, "monthly_needed": money(each),
            "flags": _due_flag(goal, left, remaining)}


def check_spending(budget: dict, actual: dict) -> dict:
    t = totals(budget)
    rows, overruns, short, planned_sum, actual_sum = [], [], [], 0, 0
    for c in CATEGORIES:
        if actual.get(c) is None:
            continue
        a = cents(actual[c])
        diff = a - t[c]
        planned_sum += t[c]
        actual_sum += a
        row = {"category": c, "planned": money(t[c]), "actual": money(a), "difference": money(diff)}
        rows.append(row)
        if diff > 0:
            overruns.append((diff, row))
        elif diff < 0 and c in ("savings", "debt"):
            short.append(row)
    overruns.sort(key=lambda x: -x[0])
    return {"rows": rows, "overruns": [r for _, r in overruns], "short": short,
            "planned": money(planned_sum), "actual": money(actual_sum), "difference": money(actual_sum - planned_sum)}
