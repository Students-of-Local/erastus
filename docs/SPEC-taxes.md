# Taxes skill spec (tax year 2025, Erie, Pennsylvania resident)

Status words used in this repo: **prepared** (written, not checked), **verified** (a check that
could fail passed). Nothing here is ever **filed**: the skill prepares and explains, a human
reviews and files.

## 1. Rules

1. Every number the skill reports comes from `assist.finance.taxes.engine.compute(facts)`.
   A model never adds, multiplies, looks up a bracket or reads a table itself.
2. Every figure and rate lives in `src/assist/finance/taxes/data/2025/*.toml`. Each entry names
   a source key (`src`) and a location (`at`). `tests/test_data_citations.py` fails on an entry
   with no citation or a source key with no URL.
3. Rounding: each line is whole dollars, 50 cents and up round up (i1040 "Rounding Off to Whole
   Dollars"; PA-40 IN "Recording dollar amounts"; CLGS-32-1 instruction 7). Amounts that add
   into one line are added with cents and rounded once.
4. Facts are strict. An unknown key, an unknown document type, or a value of the wrong type is
   an error the tool returns to the model with the expected shape. It is never guessed.
   A number must be finite and under 1,000,000,000,000 in size (no NaN, no infinity, no 1e300).
   Each W-2 box 12 entry needs both `code` (text) and `amount` (a number). `compute` never
   raises on facts that pass `validate`; a crash is a bug, and `tests/test_spec_cases.py`
   fuzzes it with broken facts to prove it.
5. Situations outside coverage produce a `refuse` flag with a citation and the outcome
   `needs_human`. Partial coverage produces a `review` flag (low confidence) and the outcome
   `prepared_with_flags`. The model must show every flag to the person.
6. There is no e-file, submit, mail or upload tool anywhere in the package.
   `tests/test_safety.py` fails if a tool name or handler mentions filing or submission.
7. Federal, PA and local returns compute from the same facts in one call, in this order:
   federal (needed for PA Schedule SP dependents), PA-40, local EIT, LST check.
8. Line keys are `<form>.<line>`: `f1040.11`, `s1.3`, `s2.4`, `s3.3`, `sa.17`, `sb.4`,
   `sc.31`, `sse.12`, `s8812.27`, `f8863.8`, `eic.amount`, `pa40.12`, `pasp.16`, `eit.9`,
   `lst.owed`. A line the form leaves blank is absent, not zero, unless the form says enter -0-.

## 2. Coverage

| Area | Covered | Refused (flag) |
| --- | --- | --- |
| Filing status | single, mfj, mfs, hoh, qss (status is a fact the person confirms) | determining status from household facts |
| Income | W-2, 1099-INT, 1099-DIV (ordinary, qualified, cap gain distributions), 1099-NEC, 1099-G box 1, Schedule C sole proprietor | 1099-B / Schedule D sales, 1099-R, SSA-1099, 1099-K, rentals, K-1, state refund taxability |
| Adjustments | educator expenses, student loan interest, deductible SE tax, early withdrawal penalty | IRA deduction, HSA, SE health insurance, alimony |
| Deductions | standard (incl. 65+/blind chart, dependent limit), Schedule A (medical, SALT with 2025 cap, mortgage interest, charity), QBI (Form 8995 simple), Schedule 1-A senior deduction | Schedule 1-A tips, overtime, car loan interest |
| Tax | Tax Table, Tax Computation Worksheet, Qualified Dividends and Capital Gain Tax Worksheet, Schedule SE | AMT (screen only), NIIT and Additional Medicare (screen only), kiddie tax |
| Credits | Schedule 8812 (CTC, ODC, ACTC incl. Part II-B), Form 8863 (AOTC, LLC), EIC (no-child and 1-3+ children), excess Social Security | child care (2441), saver's credit (8880), premium tax credit (8962), foreign tax credit |
| PA-40 | classes 1c-8 (no cross-class netting), Schedule UE total, Schedule O total, Schedule SP tax forgiveness, withholding, estimates, use tax | resident credit (G-L), Schedule OC credits, part-year/nonresident |
| Local | CLGS-32-1 lines 1-16 at the DCED-registered resident rate, LST check against the work municipality | out-of-state credits, part-year residence, more than one TCD |

## 3. Interface

Python: `compute(facts: dict) -> Result` with `Result.lines: dict[str, int]`,
`Result.flags: list[Flag]`, `Result.outcome: str`, `Result.cites: dict[str, str]`.

Model tools (`src/assist/finance/taxes/tools.py`), one per document so small models only fill
boxes they can see:

| Tool | Arguments |
| --- | --- |
| `tax_set_profile` | filing_status, taxpayer_dob, taxpayer_blind, taxpayer_can_be_claimed, spouse_dob, spouse_blind, municipality, work_municipality |
| `tax_add_dependent` | name, dob, relationship, months_lived_with_you, has_ssn, full_time_student, permanently_disabled, kind |
| `tax_add_w2` | owner, employer, box1..box6, box12 list, box16..box20, lst_withheld |
| `tax_add_1099int` / `tax_add_1099div` / `tax_add_1099nec` / `tax_add_1099g` | owner, payer, the form's boxes |
| `tax_add_1098t` | student, box1, box5, half_time, graduate, aotc_years_claimed, completed_four_years, course_materials |
| `tax_add_business` | owner, name, gross_receipts, expense lines, business_miles |
| `tax_set_deductions` | mortgage_interest, real_estate_tax, medical, charity_cash, charity_noncash, student_loan_interest, educator_expenses |
| `tax_set_payments` | federal_estimated, pa_estimated, local_estimated, pa_ue_expenses, pa_other_deductions, pa_use_tax, pa_other_eligibility_income |
| `tax_compute` | none; returns lines, flags, outcome |
| `tax_explain` | line; returns the rule, the value and the citation |

## 4. Cases (become tests)

| # | Input | Expected |
| --- | --- | --- |
| 1 | Every row of the 2025 Tax Table (i1040gi pages 68-79), 4 statuses | engine tax equals the printed amount |
| 2 | Every row of the 2025 EIC Table (Pub 596), 8 columns | engine EIC at that income equals the printed amount |
| 3 | Every cell of PA SP Eligibility Income Tables 1 and 2 | engine forgiveness % equals the printed %; $1 above each cell drops 10 points |
| 4 | Unknown fact key `w2[0].box99` | error naming the allowed keys |
| 5 | SSA-1099 present | outcome `needs_human`, refuse flag citing i1040 line 6 |
| 6 | Erie City resident, $40,000 wages box 18 | `eit.9` = 660 (1.65%) |
| 7 | Erie City worker with $11,000 total earned income, $52 LST withheld | `lst.owed` = 5, refund claim of 47 flagged (municipal LIE $12,000, school LIE $0 per DCED) |
| 8 | Schedule C loss, W-2 wages | PA 9 excludes the loss; `eit.7` = 0; loss does not reduce `eit.4` |
| 9 | PA unmarried, 1 dependent, eligibility income $16,000 | `pasp.15` = 1.00, `pa40.21` = `pa40.12` |
| 10 | UntoCaesar golden returns (OpenTaxSolver cross-checked) | every shared federal line equal |
| 11 | OpenTaxSolver 2025 v23.07 on our synthetic cases | every shared federal and PA-40 line equal |
| 12 | IRS Pub 4491 (Rev. 10-2025) and Pub 596/970 worked examples in scope | the published answer |
| 13 | Any tool call that would e-file | no such tool exists |
| 14 | A W-2 box 12 entry `{"code": "D"}` with box 16 blank, or an amount of NaN, infinity or 1e300 | outcome `invalid` with an error naming the field, never an exception |
| 15 | 40,000 random breaks of the 36 eval cases' facts (keys deleted, keys added with odd values) | `compute` returns a result every time and never raises |
