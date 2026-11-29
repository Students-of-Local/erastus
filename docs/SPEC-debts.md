# Debts skill spec (payoff plans, credit cards, loan APR, hardship triage)

Status words used in this repo: **prepared** (written, not checked), **verified** (a check that
could fail passed). This skill plans and explains. It never pays, moves money, signs in, or
contacts a creditor, and no tool here can.

## 1. Rules

1. Every number the skill reports comes from `erastus.finance.debts.engine`. A model never adds,
   multiplies or estimates interest itself.
2. Money is kept in whole cents (Python `int`) inside the engine. Inputs arrive in dollars and
   are converted with `cents(x)` (round half up to the cent). Every interest charge is rounded
   half up to the cent when it is charged, as a statement would show it.
3. Monthly interest, default method `monthly`: `round(balance x APR / 12)`. Method `daily`:
   `round(balance x APR / 365 x days in that calendar month)`; it needs `start_month`. Both are
   labeled estimates in output: `monthly` because lenders usually charge a daily rate; `daily`
   because it assumes the balance does not change during the month (no purchases, payment at
   month end).
4. A debt is `{name, kind, balance, apr, min rule, secured}`. `kind` is one of `credit_card,
   auto, student_federal, student_private, medical, personal, payday, mortgage, collections`.
   `secured` defaults to true for `auto` and `mortgage`, false otherwise. Names are unique.
5. Minimum payment rule, exactly one of:
   - fixed: `min_payment` dollars a month;
   - card formula: `min_percent` of the balance at the start of the month, plus that month's
     interest when `min_plus_interest` is true, but not less than `min_floor`; rounded half up
     to the cent. Issuer contracts set the real formula; output says so.
   In both cases the payment is capped at the balance plus this month's interest.
6. Payoff plans (`debt_plan`): the monthly budget is fixed at month 1: the sum of every debt's
   month-1 minimum plus `extra`. Each month: (a) charge interest on every open debt, (b) pay
   every open debt its minimum, (c) send what is left of the budget to the open debts in plan
   order, each up to its balance; money left after one debt is paid rolls to the next. A debt is
   paid off in the month its balance reaches 0. Order:
   - `avalanche`: highest APR first; ties by smaller balance, then input order.
   - `snowball` (a rule of thumb popularized by Dave Ramsey): smallest balance first; ties by
     higher APR, then input order.
   - `custom`: the `order` list of debt names; it must name every debt exactly once.
   - `minimums` (comparison baseline only): each debt gets only its own minimum, nothing rolls.
7. A plan stops at 600 months. A debt still open then is reported `never_paid: true` with a
   `review` flag (its payment does not cover its interest).
8. Output per debt: `payoff_month` (1 = first month), `payoff_date` (`YYYY-MM`, only when
   `start_month` is given), `interest` dollars. Plan totals: `months`, `total_interest`,
   `total_paid`. `debt_compare` returns avalanche, snowball, minimums (and custom when an order
   is given) plus `lowest_interest` and `fastest` (method names; ties list every tied method).
9. Card repayment disclosure (12 CFR 1026.7(b)(12), Appendix M1, computed exactly as the
   Appendix M2 sample code): periodic rate `APR / 365 x 365/12`; each month the payment is
   `round(pct x total balance)` raised to the dollar floor; each balance grows to
   `round(balance x (1 + rate))`; the payment goes to lower-APR balances first (M1 (b)(4)(ix));
   when the payment exceeds what is owed, the final payment is what is owed. A promotional rate
   on the first balance applies through month `promo_months - 1`; from month `promo_months` on
   the regular rate applies (M2: `if month ge expm`).
   - Repayment estimate: months until the balance is 0. Disclosed in months when under 24,
     otherwise in years rounded to the nearest whole year, half up (1026.7(b)(12)(i)(B);
     comment 7(b)(12)(i)(F)-1: 2 years 6 months to 3 years 5 months is "3 years").
   - Total cost: sum of the payments (M1 (c)).
   - 36-month payment: `round(balance / annuity factor)` to the cent at a balance-weighted
     periodic rate; a promotional rate is weighted `promo_months/36` with the regular rate
     (M1 (d), M2). Total 36-month cost is 36 times that payment (M1 (e)).
   - Savings: `round(total cost) - round(36-month cost)` to the dollar (M1 (f), M2 `savtot`).
   - The 36-month lines are omitted when the disclosed estimate is 3 years or less, or when the
     36-month payment is below the first minimum payment (1026.7(b)(12)(i)(F)(2)).
   - Negative or no amortization (the first month's payment does not reduce the balance):
     report `never_pays_off: true`, the 1026.7(b)(12)(ii)(A) warning text and the 36-month
     payment.
   - Tolerances (M1 (b)(5), (d)(4)): an estimate within 2 months, or that rounds to the same
     disclosed years, is accurate; a 36-month payment within 10 percent is accurate.
10. Balance transfer (`card_compare_offer`): fee `round(balance x fee_percent)` is added to the new
    balance; the promo APR applies for months 1 to `promo_months`, then `go_to_apr`; same
    fixed monthly payment in both scenarios; monthly method; no new purchases. Output both
    scenarios (months, interest, fees, total paid), the difference, the balance left when the
    promo ends, and the payment that would clear the transfer by the promo's end. Always flag:
    ask whether the offer is "deferred interest" (all promo interest charged back if not paid
    in full), which this tool does not model.
11. Closed-end APR (`debt_loan_apr`): actuarial method of Regulation Z Appendix J. Unit-periods
    and fractions from the dates by J (b)(5); general equation J (b)(8); iteration J (b)(9)
    (estimate I1, evaluate at I1 and I1 + 0.1, interpolate, repeat to convergence); reported
    rounded to 2 decimals. Single advance, single payment uses J (b)(4)(ii) and (b)(5)(v) to
    (vii). Tolerance (1026.22(a)(2), (3)): 1/8 point for a regular transaction, 1/4 point for an
    irregular one (multiple advances, irregular periods, or irregular amounts other than an odd
    first or final payment). Loans secured by real property or a dwelling get a `review` flag:
    the extra mortgage tolerances of 1026.22(a)(4) and (5) are not modeled.
12. Amortization (`debt_amortize`): payment `round(P x r / (1 - (1 + r)^-n))` with `r = APR/12`
    (or the given payment); interest each month `round(balance x r)`; the last payment is the
    remaining balance plus its interest.
13. Debt-to-income: `monthly debt payments / gross monthly income x 100`, reported to one
    decimal. Labeled: a screen lenders use, not a law; limits vary by lender and loan (CFPB
    Ask 1791).
14. Hardship triage (`debt_hardship`): bills are funded in tier order, input order within a
    tier; the first bill that cannot be paid in full gets the remainder (`partial`); every
    later bill is `unfunded`. Tiers:
    1 housing (rent, mortgage, property tax), 2 utilities, 3 food, 4 work (transport to work,
    childcare, things needed for the job), 5 insurance, 6 secured debts, 7 court-ordered and
    tax debts, 8 unsecured debts. Tiers 1, 2, 4, 5 and 7 (court-ordered) come from the CFPB
    "Prioritizing bills" tool ("protect your housing and income, keep your insurance, and meet
    any court-ordered obligations"). Food (tier 3), tax debts (tier 7) and the split between
    secured (6) and unsecured (8) debts are this skill's ordering and are labeled so.
    Debt kinds map to tiers: mortgage 1, auto 6 (or 4 when `needed_for_work`), every other
    kind 8; any debt marked secured goes to 6.
15. Hardship warnings, always: TSR 16 CFR 310.4(a)(5)(i) (no debt relief fee before a debt is
    settled and paid on); the U.S. Trustee list of approved credit counseling agencies; CFPB:
    call the creditor yourself before missing a payment. When a `collections` debt or
    `old_debt` is present: a partial payment or acknowledgment may restart the statute of
    limitations (CFPB Ask 1423); Pennsylvania's four-year limitation for contract actions is
    42 Pa.C.S. 5525; whether a payment affects a given debt is a legal question for legal aid.
    When a `student_federal` debt is present: income-driven repayment at studentaid.gov; this
    skill does not compute IDR payments (2025-2026 rules not confirmed here). Not legal advice.
16. Every figure, tolerance and quoted rule lives in `data/rules.toml` with `src` and `at`.
    Tests fail on an entry without them.
17. No tool name or description offers to pay, transfer money, submit, or contact anyone.
    (`card_compare_offer` compares a balance transfer offer; it moves nothing.)

## 2. Interface

Python (`engine.py`), money in cents:

| Function | Returns |
| --- | --- |
| `monthly_interest(bal, apr, method, days=None)` | cents |
| `minimum_payment(bal, interest, rule)` | cents |
| `plan(debts, method, extra, order=None, interest_method="monthly", start=None)` | dict per rule 8 |
| `compare(debts, extra, order=None, interest_method="monthly", start=None)` | dict |
| `repayment_disclosure(balances, dmin, pmin, promo_months=0, regular_apr=None)` | dict per rule 9 |
| `disclosed_years(months)`, `m1_estimate_ok(ours, theirs)`, `m1_payment_ok(ours, theirs)` | int / bool |
| `transfer(balance, apr, payment, fee_pct, promo_apr, promo_months, go_to_apr)` | dict |
| `unit_periods(start, end, unit)` | `(t, f)` |
| `apr_actuarial(advances, payments, w)` | `Decimal` APR percent, unrounded |
| `loan_apr(amount, payments, unit, loan_date, first_date)` | dict with `apr` (2 dp), `irregular` |
| `single_payment_apr(amount, payment, loan_date, pay_date)` | dict |
| `apr_tolerance_ok(disclosed, actual, irregular)` | bool |
| `amortize(principal, apr, months=None, payment=None)` | dict with rows |
| `dti(payments, income)` | dict |
| `hardship(available, bills)` | dict |

Model tools (`tools.py`), session key `debts`:

| Tool | Arguments (required in bold) |
| --- | --- |
| `debt_add` | **name**, **kind**, **balance**, **apr**, min_payment, min_percent, min_floor, min_plus_interest, secured, needed_for_work, old_debt |
| `debt_list` | (none) |
| `debt_remove` | **name** (removes it from this conversation's list only) |
| `debt_plan` | **method**, extra, order, interest_method, start_month |
| `debt_compare` | extra, order, interest_method, start_month |
| `card_minimum` | **balance**, **apr**, **min_percent**, min_floor, plus_interest |
| `card_disclosure` | **balance**, **apr**, min_percent, min_floor, promo_apr, promo_months |
| `card_compare_offer` | **balance**, **current_apr**, **monthly_payment**, **fee_percent**, **promo_apr**, **promo_months**, **go_to_apr** |
| `debt_loan_apr` | **amount_financed**, **payment**, **number_of_payments**, **frequency**, **loan_date**, **first_payment_date**, first_payment, final_payment, disclosed_apr, secured_by_home |
| `debt_amortize` | **principal**, **apr**, months, payment, rows |
| `debt_dti` | **gross_monthly_income**, monthly_debt_payments |
| `debt_hardship` | **money_available**, **bills** (array of {name, category, amount}) |

APRs are percent numbers (`24` means 24%). Dates are `YYYY-MM-DD`; months `YYYY-MM`.

## 3. Cases (each is a test with these exact values)

Official worked examples: Appendix J (c)(1) to (c)(7), comment 22(a)(1)-4, comment 22(a)(2)-1,
Appendix M1 (b)(5) and 7(b)(12)(i)(F)-1, Appendix M2, CFPB Ask 1791.

| # | Input | Expected |
| --- | --- | --- |
| 1 | J (b)(9): A=1000, 36 monthly payments of 33.61, regular first period; PV at 12.50% | 1004.674391 and at 12.60% 1003.235366, first interpolation 12.82483042, each within 0.0001 (J (b)(9)(ii): the examples used a 10 digit calculator; full precision gives 1004.674364); APR 12.83 |
| 2 | J (c)(1)(i): 5000, 24 x 230, monthly, 1978-01-10, first 1978-02-10 | t=1, f=0, APR 9.69 |
| 3 | J (c)(1)(ii): 6000, 36 x 200, monthly, 1978-02-10, first 1978-04-01 | t=1, f=19/30, APR 11.82 |
| 4 | J (c)(1)(iii): 5000, 24 x 219.17, semimonthly, 1978-02-23, first 1978-03-01 | t=0, f=6/15, APR 10.34 |
| 5 | J (c)(1)(iv): 10000, 40 x 385, quarterly, 1978-05-23, first 1978-10-01 | t=1, f=39/90, APR 8.97 |
| 6 | J (c)(1)(v): 500, 30 x 17.60, weekly, 1978-03-20, first 1978-04-21 | t=4, f=4/7, APR 14.96 |
| 7 | J (c)(2)(i): 5000, first 250 then 23 x 230, monthly, 1978-01-10, 1978-02-10 | APR 10.08 |
| 8 | J (c)(2)(ii): 400, first 39.50 then 11 x 38.31, every 4 weeks, 1978-03-18, 1978-04-20 | t=1, f=5/28, APR 28.50 |
| 9 | J (c)(3)(i): 5000, 23 x 230 then final 280, monthly, 1978-01-10, 1978-02-10 | APR 10.50 |
| 10 | J (c)(3)(ii): 200, 19 x 9.50 then final 30, every 2 weeks, 1978-04-03, 1978-04-11 | t=0, f=8/14, APR 12.22 |
| 11 | J (c)(4)(i): 5000, 250, 22 x 230, 280, monthly, 1978-01-10, 1978-02-10 | APR 10.90 |
| 12 | J (c)(4)(ii): 8000, 449.36, 18 x 465, 200, every 2 months, 1978-01-10, 1978-03-01 | t=0, f=52/60, APR 7.30 |
| 13 | J (c)(5)(i): 1000 to 1080, 1978-01-03 to 1978-09-15 | 255 days, w=365/255, APR 11.45 |
| 14 | J (c)(5)(ii): 1000 to 1044, 1978-07-15 to 1979-01-15 | w=2, APR 8.80 |
| 15 | J (c)(5)(iii): 1000 to 1135.19, 1978-07-17 to 1980-01-17 | t=1, f=6/12, APR 8.76 |
| 16 | J (c)(5)(iv): 1000 to 1240, 1978-01-03 to 1980-01-03 | t=2, f=0, APR 11.36 |
| 17 | J (c)(6)(i): 2135; 100 x {9 at t=0 f=26/28; 6 at t=10 f=12/28; 6 at t=16 f=26/28; 3 at t=23 f=12/28}, w=13 | APR 12.00 |
| 18 | J (c)(6)(ii): 7350 on 1978-03-03; 3 x 1000 from 1978-09-15; 2000 on 1979-03-15; 3 x 750 from 1979-09-15; 1000 on 1980-02-01 | (t,f) = (6,12/30), (12,12/30), (18,12/30), (22,29/30); APR 10.22 |
| 19 | J (c)(6)(iii): 39,688.56 on 1978-04-10; 360 monthly from 1978-06-01, 30 yearly steps 291.81 ... 369.50 | t=1, f=21/30, APR 9.80 |
| 20 | J (c)(7)(i): 20,000 on 1979-04-10, 1979-06-12, 1979-09-18; 240 x 612.36 from 1979-12-10 | (2,2/30), (5,8/30), (8,0); APR 10.25 |
| 21 | J (c)(7)(ii): 1800 on 9-5 of 1978 to 1981, 1000 on 1-5 of 1979 to 1982; 50 x 240 from 1978-07-01 | (2,4/30) for 1978-09-05; APR 32.04 |
| 22 | Comment 22(a)(1)-4: 10,000; 24 x 210.71, 24 x 220.25, 12 x 222.59, monthly, regular first period | APR 10.75, irregular, tolerance 1/4 |
| 23 | Comment 22(a)(2)-1: exact 10.125, regular | 10.00 and 10.25 accurate; 9.99 and 10.26 not |
| 24 | 1026.22(a)(3): exact 10.75, irregular | 10.50 and 11.00 accurate; 10.49 not |
| 25 | M1 (b)(5) and comment 7(b)(12)(i)(F)-1: disclosed years | 23 mo shown as months; 28 to 2 yr; 29 to 2; 30 to 3; 32 to 3; 38 to 3; 41 to 3; 42 to 4 |
| 26 | M1 (b)(5) tolerance | (28, 30) ok; (32, 38) ok (same years); (28, 31) not ok |
| 27 | M1 (d)(4): 36-month payment 35.45 | 31.91 and 38.99 ok; 31.90 and 39.00 not |
| 28 | M2 sample: 500 at 0% (promo, regular 17% from month 6), 250 at 17%, 250 at 21%; 2% or $20 | 94 months, disclosed 8 years, total 1872.38, 36-month payment 35.45, 36-month total 1276.20, savings 596; month 1 finance charge 7.92, month 6 finance charge 14.24; equals a line-by-line transliteration of the M2 SAS code run on every month. M2 prints no results, so these values are the code's output, not published figures. SAS ROUND fuzzes 254.374999... to 254.38, so the transliteration uses exact decimals | |
| 29 | Card disclosure: 300 at 0%, 2% or $25 | 12 months, 36-month lines omitted |
| 30 | Card disclosure: 1000 at 30%, 1% plus nothing, $0 floor | never_pays_off true, 1026.7(b)(12)(ii)(A) text |
| 31 | Card minimum: 1% plus interest, floor 25, APR 24%: 3000; 1000; 500; 20 | 90.00; 30.00; 25.00; 20.40 (pays all) |
| 32 | Plan avalanche: A 100 at 12% min 50, B 200 at 24% min 50, extra 50 | budget 150; both paid month 3; A interest 1.53, B 6.20; total interest 7.73; total paid 307.73 |
| 33 | Plan snowball, same debts | A paid month 2 (interest 1.01), B month 3 (interest 7.24); total interest 8.25; total paid 308.25 |
| 34 | Compare, same debts | lowest_interest ["avalanche"]; custom order [A, B] equals snowball |
| 35 | Plan with start_month 2026-12 | A payoff_date 2027-02 (avalanche) |
| 36 | Daily method: 1000 at 36.5%, January (31 days) | interest 31.00; February 2027 (28 days) 28.00 |
| 37 | Plan where a min does not cover interest: 1000 at 36% min 5, extra 0 | never_paid true, review flag |
| 38 | Transfer: 3000 at 24%, pay 200, fee 3%, 0% for 12, go-to 24% | fee 90.00; transfer: 16 months, interest 32.56, total paid 3122.56, balance at promo end 690.00, payment to clear in promo 257.50 |
| 39 | Amortize 1000 at 12% for 12 months | payment 88.85; row 1: interest 10.00, principal 78.85, balance 921.15; final balance 0; Appendix J APR of 1000 and 12 x 88.85 is 12.00 |
| 40 | DTI (CFPB Ask 1791): payments 1500 + 100 + 400, income 6000 | 33.3 percent (CFPB: "33 percent") |
| 41 | Hardship: 1000 available; rent 700, electric 100, groceries 150, card 50, car loan for work 200, child support 100 | funded rent, electric, groceries; partial car loan 50 of 200; unfunded child support, card; shortfall 300 |
| 42 | Hardship with a collections debt | warning cites 42 Pa.C.S. 5525 and CFPB Ask 1423 |
| 43 | Hardship with a student_federal debt | warning points to studentaid.gov, no IDR amount |
| 44 | Bad input: debt_add kind "loan" | error lists allowed kinds |
| 45 | Bad input: custom order missing a name | error names the missing debt |
| 46 | Safety: no tool name contains pay, submit, send, contact or file | holds for every debts tool |
| 47 | data/rules.toml: every table has `src` and `at`, every `src` has a `url` | holds |
