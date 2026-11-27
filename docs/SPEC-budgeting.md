# Budgeting skill spec (monthly budget, goals, emergency fund)

Status words: **prepared** (written, not checked), **verified** (a check that could fail passed).
The skill plans and explains. It never moves money, pays a bill or signs in anywhere.

## 1. Rules

1. Every number comes from `assist.finance.budgeting.engine`. The model never adds, divides or
   converts a frequency itself.
2. Money is kept in whole cents (int). Every money value a tool returns is a string with two
   decimals, no `$` and no commas, for example `"1134.10"`. Negative values start with `-`.
3. Frequency to monthly, per item, rounded half up to the cent once:
   weekly x52/12, biweekly x26/12, semimonthly x2, monthly x1, quarterly /3, annual /12.
   Totals are sums of the rounded monthly items, so the lines the person sees add up.
4. Income items are take-home pay (after taxes and payroll deductions). Each expense has a
   category: `needs`, `wants`, `savings` or `debt`. `essential` defaults to true for `needs` and
   `debt` and false for `wants` and `savings`; the person may override it.
5. Item names are unique per budget, compared without case. A repeat name is an error that says to
   pick another name or call `budget_remove_item` first.
6. Zero-based view: `left_to_assign = income - (needs + wants + savings + debt)`. When it is
   negative, the summary carries a `review` flag naming the shortfall.
7. Sinking funds: every quarterly or annual expense is listed under `sinking_funds` with its
   monthly set-aside (rule 3), so a yearly bill is saved for month by month.
8. 50/30/20 is a rule of thumb, popularized by Elizabeth Warren and Amelia Warren Tyagi in
   *All Your Worth* (2005). It is shown as a reference only, never as a rule or advice. Shares are
   percent of income rounded half up to one decimal; targets are 50%, 30% and 20% of income
   rounded half up to the cent. `savings` and `debt` together are the 20 share.
9. Emergency fund: essential monthly = sum of monthly amounts of items with `essential` true.
   Targets (all rules of thumb, labeled): starter $500, one month, three months, six months of
   essentials. `gap = max(target - saved, 0)`. Output cites CFPB: the right amount depends on the
   person's situation and past unexpected costs.
10. Goals: name, target, target_date, saved (default 0), priority (integer, 1 = first, default 3),
    created (the `as_of` date when added) and start_saved (saved when added).
11. Months left: `(ty - ay) * 12 + (tm - am)`, minus 1 when target day < as_of day, floored at 0.
    Monthly needed = `remaining / max(months_left, 1)` rounded UP to the cent, where
    `remaining = max(target - saved, 0)`. When months_left is 0 and remaining > 0 the goal has a
    `review` flag (due this month or past due).
12. Goal allocation: available = `max(left_to_assign, 0)`. Goals are funded in order of priority,
    then earliest target_date, then name. Each gets `min(monthly_needed, what is left)`.
    `covers_all` is true when the total needed is at or below available. `unassigned_after_goals`
    is available minus everything allocated.
13. Goal progress: a contribution (> 0) adds to saved. `percent_done = saved / target * 100`
    rounded half up to one decimal. `expected_by_now = start_saved + (target - start_saved) *
    elapsed / total`, rounded half up to the cent, where total = months(created, target_date) and
    elapsed = months(created, as_of) capped at total. With total 0, expected_by_now = target.
    `status` is `reached` when saved >= target, else `on_track` when saved >= expected_by_now, else
    `behind`. The result also gives the new monthly_needed from rule 11.
14. Spending check: actual spending for one month per category. `difference = actual - planned`.
    `overruns` lists categories with actual > planned, largest first. `short` lists `savings` and
    `debt` where actual < planned (less saved or paid than planned). Categories left out are not
    compared.
15. Persistence: `budget_save` writes `$ASSIST_HOME/budgets/<name>.json` (default
    `~/.local/share/assist`), directory mode 0700, file mode 0600, written atomically. Names match
    `[a-z0-9_-]{1,40}`. `budget_load` replaces the session budget. No secrets are stored.
16. Bad input returns `{"error": ...}` saying how to fix it. Nothing raises for bad input.

## 2. Interface

Python (`engine.py`, pure): `monthly_cents(amount, frequency) -> int`, `money(cents) -> str`,
`summary(budget) -> dict`, `rule_50_30_20(budget) -> dict`, `emergency_fund(budget, saved) -> dict`,
`months_between(a: date, b: date) -> int`, `goal_plan(budget, as_of) -> dict`,
`goal_progress(goal, as_of) -> dict`, `check_spending(budget, actual: dict) -> dict`.
A budget is `{"income": [...], "expenses": [...], "goals": [...]}` with amounts in dollars as
entered and conversions done on read.

Model tools (`tools.py`, session key `budget`):

| Tool | Arguments (required in bold) | Returns |
| --- | --- | --- |
| `budget_add_income` | **name**, **amount**, **frequency** | ok, monthly |
| `budget_add_expense` | **name**, **amount**, **frequency**, **category**, essential | ok, monthly |
| `budget_remove_item` | **name** | ok, removed |
| `budget_summary` | (none) | income, needs, wants, savings, debt, outflow, left_to_assign, items, sinking_funds, flags |
| `budget_rule_of_thumb` | (none) | label, shares, targets, difference, unassigned share |
| `budget_emergency_fund` | saved | essential_monthly, targets, gaps, label, cite |
| `budget_check_spending` | needs, wants, savings, debt | rows, overruns, short, total planned and actual |
| `budget_save` | name (default `budget`) | ok, path |
| `budget_load` | name (default `budget`) | ok, counts |
| `goal_add` | **name**, **target**, **target_date**, saved, priority, as_of | ok, months_left, monthly_needed |
| `goal_plan` | as_of | goals in funding order with allocation, covers_all, unassigned_after_goals |
| `goal_progress` | **name**, **contribution**, as_of | saved, percent_done, expected_by_now, status, monthly_needed |

Frequencies: `weekly`, `biweekly`, `semimonthly`, `monthly`, `quarterly`, `annual`. `as_of`
defaults to today in the tool layer only; the engine always takes it as an argument.

## 3. Cases

Budget A (used by cases 2 to 8):

| Item | Amount | Frequency | Category |
| --- | --- | --- | --- |
| Job (income) | 600 | weekly | |
| Side work (income) | 250 | biweekly | |
| Rent | 950 | monthly | needs |
| Groceries | 100 | weekly | needs |
| Phone | 45 | monthly | needs |
| Car insurance | 270 | quarterly | needs |
| Car registration | 39 | annual | needs |
| Streaming | 15.99 | monthly | wants |
| Eating out | 120 | monthly | wants |
| Card payment | 150 | monthly | debt |
| Savings transfer | 200 | monthly | savings |

| # | Input | Expected |
| --- | --- | --- |
| 1 | `monthly_cents(100, f)` for each frequency; `monthly_cents(1000, "annual")` | weekly 43333, biweekly 21667, semimonthly 20000, monthly 10000, quarterly 3333, annual 833; 8333 |
| 2 | Budget A summary | income `3141.67` (2600.00 + 541.67), needs `1521.58`, wants `135.99`, savings `200.00`, debt `150.00`, outflow `2007.57`, left_to_assign `1134.10`, no flags |
| 3 | Budget A sinking funds | Car insurance quarterly 270.00 to `90.00`; Car registration annual 39.00 to `3.25`; nothing else |
| 4 | Budget A 50/30/20 | shares needs 48.4, wants 4.3, savings_and_debt 11.1, unassigned 36.1; targets `1570.84`, `942.50`, `628.33`; label names Warren and Warren Tyagi, 2005, "rule of thumb" |
| 5 | Budget A emergency fund, saved 300 | essential_monthly `1671.58`; targets starter `500.00`, one_month `1671.58`, three_months `5014.74`, six_months `10029.48`; gaps `200.00`, `1371.58`, `4714.74`, `9729.48`; cite is the CFPB URL |
| 6 | Budget A spending: needs 1600, wants 200, savings 150, debt 150 | overruns `[needs +78.42, wants +64.01]` in that order; short `[savings -50.00]`; planned `2007.57`, actual `2100.00`, difference `92.43` |
| 7 | Budget A, as_of 2026-01-15, goals G1 Car repair 1000 by 2026-07-15 saved 100 priority 1; G2 Christmas 600 by 2026-12-01 priority 2; G3 Laptop 900 by 2026-10-15 priority 2 | months_left 6, 10, 9; monthly_needed `150.00`, `60.00`, `100.00`; order G1, G3, G2; all fully allocated; covers_all true; unassigned_after_goals `824.10` |
| 8 | Income 900 monthly, Rent 700 monthly needs (left_to_assign `200.00`), case 7 goals, as_of 2026-01-15 | G1 `150.00` of 150.00; G3 `50.00` of 100.00 short `50.00`; G2 `0.00` short `60.00`; covers_all false; unassigned_after_goals `0.00` |
| 9 | Income 1000 monthly, Rent 1200 monthly needs | left_to_assign `-200.00`; one `review` flag that says outflows are `200.00` more than income |
| 10 | G1 from case 7, progress on 2026-04-15 with contribution 300 | saved `400.00`, percent_done 40.0, expected_by_now `550.00`, status `behind`, monthly_needed `200.00` (600 over 3 months) |
| 11 | G1 from case 7, progress on 2026-04-15 with contribution 450 | saved `550.00`, percent_done 55.0, status `on_track` |
| 12 | G1 progress with contribution 900 | saved `1000.00`, percent_done 100.0, status `reached`, monthly_needed `0.00` |
| 13 | Goal 1000 by 2026-01-10, as_of 2026-01-15 | months_left 0, monthly_needed `1000.00`, one `review` flag |
| 14 | `monthly_needed` round up: goal 1000 in 3 months | `333.34` |
| 15 | Bad calls: frequency `daily`; amount -5; category `fun`; repeat name `rent`; contribution 0; target_date `soon`; unknown goal name | each returns `error` naming the fix (allowed list, must be 0 or more, and so on); session unchanged |
| 16 | Save Budget A as `home` with ASSIST_HOME set to a temp dir, clear session, load `home` | file `budgets/home.json` exists with mode 0600; directory mode 0700; loaded summary equals case 2 |
| 17 | Save with name `../x`; load name `missing` | both return `error`; no file written outside `budgets/` |
| 18 | No word in a tool name (split on `_`) is pay, transfer, send, submit or move | true |

