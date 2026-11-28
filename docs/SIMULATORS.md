# Financial simulators, and how the kit's budget and savings math is checked

Researched 2026-11-27 for the budgeting, savings and debt skills. No simulator below publishes
full worked schedules a test can copy, so each check uses the method they document, run by a
second implementation in the tests, plus the few published worked values.

| Simulator | What it does | How the kit uses it |
| --- | --- | --- |
| [Investor.gov compound interest calculator](https://www.investor.gov/financial-tools-calculators/calculators/compound-interest-calculator) (SEC) | Start amount, monthly deposit, years, rate, compounding | Savings growth uses the same ordinary annuity future value; `tests/test_finance_oracles.py` checks it on 2,000 random inputs against a month-by-month loop, and against the textbook $100 a month for 10 years at 6% = $16,387.93 |
| [Federal Student Aid loan simulator](https://studentaid.gov/sites/default/files/loan-simulator.pdf) (and the [CFPB's method notes](https://www.consumerfinance.gov/paying-for-college/your-financial-path-to-graduation/how-we-got-these-numbers/)) | Level payment over 120 months for the standard plan | Loan math uses the same level payment; 1,000 random loans are checked against an independent schedule loop, interest rounded to the cent each month, plus $200,000 at 6% for 30 years = $1,199.10 and $10,000 at 5% for 5 years = $188.71 |
| Credit card repayment disclosures (Regulation Z Appendix M1) | Minimum payment and payoff time | The debts skill follows Regulation Z Appendix M1 and J, already tested against their worked examples |
| [Washington 529 plan estimator](https://529invest.wa.gov/resources/tools/plan-estimator) | College savings with tuition growth, contributions at the start of the year | Its timing differs from the kit's end-of-month deposits; the college goal states its own convention |
| [FIRECalc](https://www.firecalc.com/) and [cFIREsim-open](https://github.com/boknows/cFIREsim-open) | Retirement success over every historical start year since 1871 | Not modeled: the kit does no retirement withdrawal planning and gives no investment advice |
| [Portfolio Visualizer](https://www.portfoliovisualizer.com/monte-carlo-simulation), ProjectionLab, Boldin | Monte Carlo of market returns | Not modeled, for the same reason; the savings projection shows 0% and the chosen rate side by side instead |

## Budgets that work day by day

Monthly averages hide the way budgets fail: rent due before payday, a quarterly bill in a thin
month. Cash-flow planners answer that by putting each dated income and bill on one account and
reporting the lowest balance and the first shortfall. `budget_cash_flow` does that
(docs/SPEC-budgeting.md rules 17 to 25): every item's full amount on its own dates, bills before
pay on the same day, worst-case dates for any item whose date the person did not give, and the
cushion that would keep every day at or above the buffer. It is checked by hand cases and by an
independent day-by-day implementation in `tests/test_budgeting.py` on 2,000 random budgets.
