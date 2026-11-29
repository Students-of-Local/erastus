# Income skill spec (pay math, job offers, side income set-aside, help pointers)

Status words: **prepared** (written, not checked), **verified** (a check that could fail passed).
The skill does math and points to official tools. It never applies for anything, never claims a
person qualifies for a benefit, and gives no advice beyond the math.

## 1. Rules

1. Every number comes from `erastus.finance.income.engine`. The model does no arithmetic.
2. Hourly to pay: `annual = rate * hours_per_week * 52`, half up to the cent. Each paycheck is
   `annual / periods` half up to the cent: weekly 52, biweekly 26, semimonthly 24, monthly 12.
   Money values are two-decimal strings (as in SPEC-budgeting rule 2). All pay is gross (before
   taxes and deductions) and the output says so.
3. Salary to hourly: `hourly = salary / (hours_per_week * 52)`, half up to the cent. The person
   gives hours_per_week; the tool never assumes 40.
4. Rates and hours must be numbers above 0 and hours at most 168. Bad input returns `error`.
5. Offers: each offer has name, pay_type (`hourly` or `salary`), pay, hours_per_week and the
   person's own yearly dollar values for benefits, commute cost and other costs (default 0).
   `net_yearly = yearly_pay + benefits - commute - other_costs`.
   `net_per_hour_worked = net_yearly / (hours_per_week * 52)`, half up to the cent.
   The first offer added is the baseline; `difference_vs_first = net_yearly - baseline`.
   Adding an offer with an existing name (any case) replaces it in place. At least 2 offers are
   needed to compare. The result names the highest net_yearly and carries the note "math only,
   not advice".
6. Set-aside uses tax year 2025 and calls `erastus.finance.taxes.engine.compute` twice: once with
   the base facts, once with the extra income added. Extra income is whole dollars (`whole`),
   above 0.
7. Base facts come from the taxes skill session (`use_tax_facts` true, session key
   `tax_facts`) or from plain answers: filing_status, age (on Dec 31, 2025, so dob is
   `<2025 - age>-07-01`), wages (one W-2 with boxes 1, 3, 5, 16 and 18 equal to wages),
   children_under_17 (dependents born 2015-07-01), spouse_age and spouse_wages (spouse_age
   required for `mfj`), municipality (default Erie City, from the taxes skill).
8. Kind `self_employment` adds a Schedule C business `Side income (estimate)` owned by the
   taxpayer with gross_receipts equal to the extra net income and no costs. Kind `wages` adds a
   W-2 `Extra wages (estimate)` with boxes 1, 3, 5, 16 and 18 equal to the extra.
9. Marginal total (whole dollars) = change in f1040.22 (federal income tax after nonrefundable
   credits) + change in f1040.23 (self-employment tax) - change in refundable credits
   (f1040.27a + 28 + 29) + change in PA tax after forgiveness (pa40.12 - pa40.21) + change in
   local EIT (eit.9) + change in LST (lst.owed) + for kind `wages`, employee Social Security and
   Medicare `whole(extra * (6.2% + 1.45%))` (IRS Topic 751). `refundable_credits_lost` is
   reported as a positive number when credits drop and negative when they rise.
10. `marginal_percent = total / extra * 100` half up to one decimal. `set_aside_percent` is the
    smallest whole percent at or above the exact ratio (ceiling), never below 0.
    `set_aside_dollars = whole(extra * set_aside_percent / 100)`.
11. Flags on every set-aside: `info` that 2025 rules are used. Kind `self_employment`: federal
    estimates (Form 1040-ES, irs.gov) at `review` when the with-extra return owes (f1040.37)
    1000 or more, else `info`; PA estimates at `review` when extra > 9500 (PA DOR: income not
    withheld above $9,500, $292 in tax), else `info`. Kind `wages`: `review` that the 2025
    qualified overtime deduction (Schedule 1-A Part III) is not modeled; `info` pointing to the
    IRS Tax Withholding Estimator. The PA change includes the tax engine's Working
    Pennsylvanians Tax Credit estimate (`pa.wptc_estimate`), and its `review` flag passes through. Every
    `refuse` and `review` flag from the tax engine's with-extra run is passed through (except the
    standing human-review note).
12. If either compute is invalid, the tool returns `error` with the tax engine's messages.
13. Benefit pointers come only from `data/pointers.toml`: title, url, who runs it, one line on
    what it does. Topics: `tax_credits`, `tax_help`, `general`, `health`, `withholding`, `pay`,
    or `all`. The result always says only the agency decides who qualifies.
14. Help checklist topics: `raise`, `overtime`, `second_job`, `side_business`, `withholding`.
    Each returns a fixed ordered list of steps (no motivational text) that name the tools and
    official URLs to use.
15. Bad input returns `{"error": ...}` saying how to fix it.

## 2. Interface

Python (`engine.py`): `from_hourly(rate, hours)`, `from_salary(salary, hours)`,
`compare_offers(offers)`, `simple_facts(filing_status, age, wages, children_under_17,
spouse_age, spouse_wages, municipality)`, `setaside(base_facts, extra, kind)`,
`pointers(topic)`, `checklist(topic)`.

Model tools (`tools.py`, session key `income`):

| Tool | Arguments (required in bold) | Returns |
| --- | --- | --- |
| `income_hourly_to_yearly` | **hourly_rate**, **hours_per_week** | hourly, annual, per_paycheck by period, note |
| `income_salary_to_hourly` | **salary**, **hours_per_week** | annual, hourly, per_paycheck, note |
| `income_add_offer` | **name**, **pay_type**, **pay**, **hours_per_week**, benefits_per_year, commute_per_year, other_costs_per_year | ok, net_yearly |
| `income_compare_offers` | (none) | offers with yearly_pay, net_yearly, net_per_hour_worked, difference_vs_first; highest_net_yearly; note |
| `income_side_setaside` | **extra_income**, kind, use_tax_facts, filing_status, age, wages, children_under_17, spouse_age, spouse_wages, municipality | change by tax, marginal_total, marginal_percent, set_aside_percent, set_aside_dollars, flags |
| `income_benefit_pointers` | topic | pointers, say |
| `income_help_checklist` | **topic** | steps |

## 3. Cases

| # | Input | Expected |
| --- | --- | --- |
| 1 | hourly 15, 40 hours | annual `31200.00`; weekly `600.00`, biweekly `1200.00`, semimonthly `1300.00`, monthly `2600.00` |
| 2 | hourly 12.50, 25 hours | annual `16250.00`; weekly `312.50`, biweekly `625.00`, semimonthly `677.08`, monthly `1354.17` |
| 3 | salary 45000, 40 hours | hourly `21.63`; weekly `865.38`, biweekly `1730.77`, semimonthly `1875.00`, monthly `3750.00` |
| 4 | hours 0; hours 200; rate "15" (text); salary -1 | each `error` |
| 5 | Offer Current: hourly 15, 40 h, benefits 2000, commute 1200. Offer New: salary 36000, 45 h, benefits 500, commute 2600 | Current yearly_pay `31200.00`, net_yearly `32000.00`, net_per_hour_worked `15.38`; New net_yearly `33900.00`, net_per_hour_worked `14.49`, difference_vs_first `1900.00`; highest_net_yearly New |
| 6 | Compare with one offer; add "current" again with pay 16 | `error` (need 2); replacing keeps 2 offers, Current now yearly_pay `33280.00` |
| 7 | single, age 35, wages 30000, extra 5000 self_employment | change: federal_income_tax 444, self_employment_tax 707, refundable_credits_lost 0, pa_tax 154, local_eit 83, local_services_tax 0; marginal_total 1388; marginal_percent 27.8; set_aside_percent 28; set_aside_dollars 1400; flags include federal estimates `review` (owes 1000 or more) citing irs.gov estimated taxes and Form 1040-ES, PA estimates `info` |
| 8 | Same person, extra 5000 wages | federal_income_tax 600, social_security_medicare_withheld 383, pa_tax 154, local_eit 83; total 1220; 24.4; 25; 1250; overtime `review` flag |
| 9 | hoh, age 32, wages 22000, 2 children, extra 3000 self_employment | federal_income_tax 0, self_employment_tax 424, refundable_credits_lost -118, pa_tax 30 (WPTC 715 to 685), local_eit 50; total 386; 12.9; 13; 390; WPTC `review` flag from the engine |
| 10 | mfj, ages 40 and 38, wages 45000, 1 child, extra 12000 self_employment | federal_income_tax 43, self_employment_tax 1695, refundable_credits_lost 2629, pa_tax 546 (WPTC 200 to 22), local_eit 198; total 5111; 42.6; 43; 5160; PA estimates `review` |
| 11 | use_tax_facts true with no `tax_facts` in session | `error` that says to use the taxes skill or give filing_status and age |
| 12 | use_tax_facts true with the case 7 facts in session["tax_facts"] | same numbers as case 7; session facts unchanged |
| 13 | extra 0; kind `crypto`; mfj without spouse_age; no filing_status | each `error` |
| 14 | pointers topic `tax_credits`; topic `all`; topic `cars` | EITC Assistant and PA WPTC; all 10 pointers each with an https URL; `error` listing topics; every result says only the agency decides |
| 15 | checklist `withholding` | 3 steps, step 2 names https://www.irs.gov/individuals/tax-withholding-estimator; every topic has at least 3 steps; topic `luck` is `error` |
| 16 | Every income tool name starts with `income_`, description under 15 words, and none contains apply, submit, file or send | true |
