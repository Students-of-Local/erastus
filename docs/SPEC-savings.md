# SPEC: savings (saving for kids and other goals)

Package `erastus.finance.savings`, tool prefix `save_`. Written before code. Every case in section
4 is a test in `tests/test_savings.py`.

## 1. Sources (all read on 2026-11-27)

| id | Document | URL |
| --- | --- | --- |
| p970 | Publication 970 (2025), Tax Benefits for Education | https://www.irs.gov/pub/irs-prior/p970--2025.pdf |
| p590a | Publication 590-A (2025), Contributions to IRAs | https://www.irs.gov/pub/irs-prior/p590a--2025.pdf |
| i8615 | 2025 Instructions for Form 8615 | https://www.irs.gov/pub/irs-prior/i8615--2025.pdf |
| i709 | 2025 Instructions for Form 709 | https://www.irs.gov/pub/irs-prior/i709--2025.pdf |
| irc529 | 26 U.S.C. 529 (529(c)(3)(E) added by SECURE 2.0 section 126, Pub. L. 117-328) | https://www.law.cornell.edu/uscode/text/26/529 |
| irc530a | 26 U.S.C. 530A, Trump accounts (Pub. L. 119-21) | https://www.law.cornell.edu/uscode/text/26/530A |
| trump | IRS, Trump Accounts | https://www.irs.gov/trumpaccounts |
| i4547 | Instructions for Form 4547 (Rev. December 2025) | https://www.irs.gov/pub/irs-pdf/i4547.pdf |
| pa40in | 2025 PA-40 Instructions | https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf |
| finra2111 | FINRA Rule 2111, Suitability | https://www.finra.org/rules-guidance/rulebooks/finra-rules/2111 |

Figures live in `src/erastus/finance/savings/data/savings.toml` with `src` and `at`.

## 2. Rules

### Future value

1. Inputs: `start` (dollars now, 0 or more), `monthly` (deposit at the end of each month, 0 or
   more), `years` (whole number 1 to 60), `annual_rate` (percent the person picks, from -10 to
   20).
2. Monthly rate r = annual_rate / 100 / 12; n = 12 x years. Monthly compounding.
   FV = start x (1 + r)^n + monthly x ((1 + r)^n - 1) / r. When r = 0, FV = start + monthly x n.
3. Arithmetic in Decimal (28 digits); the result rounds half up to cents.
4. Output always has two scenarios: 0% and the person's rate (one scenario when the rate is 0).
   Each shows `future_value`, `deposited` (start + monthly x n) and `growth` (FV - deposited),
   with the label "assumption, not a prediction".
5. A rate over 10 gets an info flag: high assumption; returns are not guaranteed and can be
   negative.

### College goal

6. Inputs: `cost_today`, `years`, `inflation` (percent the person picks), `saved` (now),
   `annual_rate` (percent).
7. Future cost = cost_today x (1 + inflation/100)^years (yearly), rounded half up to cents.
8. Saved grows as rule 2 with no deposits. Gap = future cost - grown saved.
9. Monthly needed = gap x r / ((1 + r)^n - 1), or gap / n at 0%. Rounded up to the next cent so
   the goal is met. Gap of 0 or less: monthly needed 0 and a note "already on track under these
   assumptions".
10. Output gives monthly needed at the person's rate and at 0%.

### Account options for kids (save_compare)

11. Facts per account, each with a cite: 529 plan, Coverdell ESA, UTMA/UGMA custodial account,
    custodial Roth IRA, Trump account.
    - 529: earnings tax free when used for qualified education expenses (p970 page 49); PA
      deduction up to $19,000 per beneficiary per taxpayer for 2025 (pa40in page 20, Line 10);
      PA does not tax 529 earnings used for qualified expenses (pa40in page 9); a 529 deposit is
      a present-interest gift and the five-year election spreads up to $95,000 (i709 pages 4,
      8 and 9); Roth rollover: account open more than 15 years, money in more than 5 years,
      direct transfer, within the annual Roth limit, $35,000 lifetime (p590a page 45, p970
      page 53, irc529 (c)(3)(E)).
    - Coverdell ESA: total contributions for a beneficiary at most $2,000 a year, in cash,
      before age 18; contributors' MAGI under $110,000 ($220,000 joint) for a full
      contribution; contributions not deductible; growth tax free until distributed (p970 pages
      37 to 39).
    - UTMA/UGMA: the money belongs to the child; a gift to a minor is a present interest under
      the age 21 conditions (i709 page 4); the child's unearned income over $2,700 is taxed at
      the parent's rate if higher (kiddie tax, Form 8615, i8615 page 1). The age the child takes
      control is set by state law: marked unverified, check the account agreement.
    - Custodial Roth IRA: needs taxable compensation (earned income); 2025 limit is the lesser
      of $7,000 or taxable compensation (p590a page 40).
    - Trump account: child with a valid SSN, under 18 at the end of the year the account is
      set up; one-time $1,000 federal pilot contribution for U.S. citizen children born
      2025 through 2028 with an SSN, elected on Form 4547; no contributions before July 4, 2026;
      $5,000 a year limit (indexed after 2027); invested only in eligible U.S. index funds; no
      withdrawals before the year the child turns 18; contributions before then are not
      deductible (trump, i4547, irc530a).
12. Inputs that shape the answer: `child_birth_year`, `child_earned_income`, `us_citizen`,
    `has_ssn`, `pa_resident`. Each account gets `fits` (true, false or "ask") and `why`.
    - Custodial Roth fits only when child_earned_income > 0; limit shown is
      min(7000, child_earned_income).
    - Trump pilot $1,000 fits when born 2025 to 2028, us_citizen and has_ssn are true.
    - PA deduction note appears when pa_resident is true.
13. Every answer carries the no-advice line: "These are account types and math, not a pick. For
    advice on what to buy, see a fee-only fiduciary adviser." with the FINRA Rule 2111 cite.
    No tool names a fund, company or product.

### PA 529 deduction (save_pa_529_deduction)

14. Input: list of `{owner, beneficiary, amount}` (owner `taxpayer` or `spouse`), optional
    `pa_income_taxpayer`, `pa_income_spouse` (each person's own PA-40 line 9 income).
15. Sum by (owner, beneficiary); each sum is capped at $19,000. Per owner total; when that
    owner's income is given, the total is capped at it (pa40in page 21, Line 10).
16. Estimated PA tax saved = deduction x 3.07%, rounded half up to dollars (rate from the taxes
    package data, PA-40 Line 12). Label it an estimate.
17. Output lists `tax_add_529_calls`: one per (owner, beneficiary) with the combined amount, and
    tells the model to call `tax_add_529` once for each. Combining matters because the taxes
    engine caps each entry at $19,000 separately, so two entries for one child would overstate
    the deduction.

## 3. Interface

| Tool | Arguments (required in bold) | Returns |
| --- | --- | --- |
| save_future_value | **years, annual_rate**, start, monthly | scenarios, formula, label |
| save_college_goal | **cost_today, years, inflation, annual_rate**, saved | future_cost, monthly_needed, monthly_needed_at_0, label |
| save_compare | child_birth_year, child_earned_income, us_citizen, has_ssn, pa_resident | accounts, no_advice |
| save_pa_529_deduction | **contributions**, pa_income_taxpayer, pa_income_spouse | per_owner, deduction_total, pa_tax_saved_estimate, next |

Engine functions: `future_value(start, monthly, years, annual_rate) -> Decimal`,
`projection(...)`, `college_goal(...)`, `compare(...)`, `pa_529(...)`.

## 4. Cases (hand-checked)

| # | Input | Expected |
| --- | --- | --- |
| 1 | start 0, monthly 100, 1 year, 12% | 1268.25 (1.01^12 = 1.126825030131969720661201) |
| 2 | start 1000, monthly 0, 1 year, 12% | 1126.83 |
| 3 | start 1000, monthly 100, 1 year, 12% | 2395.08 |
| 4 | start 500, monthly 50, 10 years, 0% | 6500.00, one scenario |
| 5 | start 0, monthly 100, 1 year, 12% | two scenarios: 0% gives 1200.00, 12% gives 1268.25; growth 68.25 |
| 6 | years 0 | error |
| 7 | annual_rate 25 | error |
| 8 | annual_rate 12 | info flag (over 10) |
| 9 | college: cost 10000, 10 years, inflation 3, saved 0, rate 0 | future_cost 13439.16; monthly 112.00 |
| 10 | college: same, rate 6 | monthly 82.01 |
| 11 | college: cost 1000, 1 year, inflation 0, saved 2000, rate 0 | monthly 0, on track note |
| 12 | compare: child_earned_income 3000 | custodial Roth fits true, limit 3000 |
| 13 | compare: child_earned_income 0 | custodial Roth fits false |
| 14 | compare: born 2026, us_citizen, has_ssn | Trump pilot fits true |
| 15 | compare: born 2024 | Trump pilot fits false; Trump account still listed |
| 16 | compare: nothing given | Trump pilot fits "ask"; Roth fits "ask" |
| 17 | compare output | contains no_advice with FINRA cite; 529 Roth rollover lifetime 35000; Coverdell 2000; kiddie 2700 |
| 18 | pa_529: taxpayer A 12000 + taxpayer A 10000 | A capped 19000; deduction 19000; tax saved 583 |
| 19 | pa_529: taxpayer A 19000, spouse A 19000 | deduction 38000 |
| 20 | pa_529: taxpayer A 5000, pa_income_taxpayer 3000 | deduction 3000 |
| 21 | pa_529: owner "kid" | error |
| 22 | pa_529: taxpayer A 12000 + taxpayer A 10000 | tax_add_529_calls is one call, amount 22000; next names tax_add_529 |
| 23 | no tool name contains buy, sell, trade, invest, transfer | true |

Case 9: 1.03^10 = 1.343916379344... so 13439.16; 13439.163793/120 = 111.993 rounds up to 112.00.
Case 10: (1.005^120 - 1)/0.005 = 163.879346751...; 13439.163793/163.879347 = 82.0065, up to 82.01.
Case 18: 19000 x 0.0307 = 583.3, rounds to 583.
