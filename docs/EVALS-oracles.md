# Tax engine oracles

Two independent programs check the 2025 tax engine (`src/erastus/finance/taxes/`): UntoCaesar
(SPEC case 10) and OpenTaxSolver (SPEC case 11). The published IRS worked examples (SPEC case 12)
are a third check. This page lists every place where we differ from an oracle and why. The tests
treat this list as exact, so a difference that is not listed here fails.

| Check | Test | What it covers |
| --- | --- | --- |
| UntoCaesar golden returns | `tests/test_oracle_untocaesar.py` | 17 cases: 8 prepared (every line equal), 9 refused or check-failed (dispositions below) |
| OpenTaxSolver 2025 v23.07 | `tests/test_oracle_ots.py` | 33 runnable eval cases and the 8 UntoCaesar prepared returns; every shared federal and PA-40 line |
| IRS worked examples | `tests/test_tax_eval_cases.py` | Pub 596 Examples 1 and 2; Pub 970 AOTC phaseout, LLC phaseout, student loan Examples 1 and 2 |
| Eval set answer key | `tests/test_tax_eval_cases.py` | `expected` in all 36 cases equals the engine output |

Eval cases per oracle (`evals/tax/cases`): ots 26, hand 6, untocaesar 2, none 2. Every runnable
case runs through OTS whatever its oracle field says, which makes 33 OTS runs. About 55 lines are
compared per case and 1,990 in all.

Pub 4491 was not available offline, so the worked examples come from Pub 596 and Pub 970.

## Setup

- UntoCaesar: `ERASTUS_UNTOCAESAR_DIR` (default `~/Projects/UntoCaesar`), read only. Inputs
  are converted by `tools/untocaesar_adapter.py`.
- OpenTaxSolver: `ERASTUS_OTS_DIR` points at the `OpenTaxSolver2025_23.07_linux64` folder.
  `tools/ots_adapter.py` fills OTS's own templates in their order, runs `US_1040_Sched_C`,
  `US_1040_Sched_SE`, `US_1040`, `f8812` and `PA_40`, and maps the output to our line keys.
  `ERASTUS_OTS_WORK` sets the scratch folder. Both tests skip when their oracle is absent.

## What OTS does not check

OTS does not compute these, so the adapter feeds it our values. Other tests cover them.

- EIC (f1040.27a), from the EIC Table and Pub 596 Example 2.
- Form 8863 credits (f1040.29 and Schedule 3 line 3), from the Pub 970 examples.
- QBI deduction (f1040.13a); UntoCaesar checks Form 8995 on its Schedule C returns.
- PA-40 line 10 (Schedule O, 529) and line 21 (Schedule SP), from the SPEC cases in `tests/`.

The adapter also hands OTS a few values OTS wants pre-figured. It halves meals into Schedule C
line 24b and gives the simplified home office amount. OTS's own Form 8812 then computes CTC and
ACTC from our line 18a, 21 and 22 inputs, and those results are compared against ours.

## UntoCaesar dispositions

| Case | UntoCaesar | Us | Disposition |
| --- | --- | --- | --- |
| 8 prepared returns | prepared | prepared | Every line equal (a line we leave blank counts as 0). |
| refuse-1099r | refused | needs_human, `unsupported:1099-r` | Same refusal. |
| refuse-ssa1099 | refused | needs_human, `unsupported:ssa-1099` | Same refusal. |
| refuse-amt-withheld-two-w2-one-employer | refused | needs_human, `form_8959_withheld` | Same refusal after engine fix F1. |
| refuse-1099g | refused | prepared (Schedule 1 line 7 $6,000) | Scope difference S1: our engine covers 1099-G unemployment. |
| refuse-qualified-dividends | refused | prepared (QDCG worksheet line 2 $300) | Scope difference S1: we cover qualified dividends. |
| refuse-schedule-b-interest | refused | prepared (Schedule B line 2 $1,600) | Scope difference S1: we cover Schedule B. |
| refuse-eic-one-child | refused | prepared (EIC with one child) | Scope difference S1: we cover EIC with children. |
| refuse-eic-child-not-dependent | refused | prepared, no-child EIC | Known gap U1, strict xfail. |
| misread-w2-box1 | check_failed | not run | Scope difference S2. |

**S1. We cover more than UntoCaesar v0.** UntoCaesar v0 refuses these documents. Our SPEC
section 2 covers them, so we prepare. The test asserts the line that proves we handled it, and the
OTS eval cases (`unemployment-1099g`, `qualified-dividends-cgd`, `schedule-b-interest`,
`hoh-1-child`) check the amounts.

**S2. A conversation check, not an engine check.** `misread-w2-box1` tests that the assistant
asks the person to confirm a box it misread. The engine only gets confirmed facts, so this
belongs to the conversation evals.

**U1. An EIC child who is not a dependent.** Pub 596 Rule 8: a qualifying child for the EIC
does not have to be your dependent, because there is no support test. Our facts list dependents
only, so the engine cannot tell it about such a child. It computes the no-child EIC instead, and the
person loses the child credit. The return is still prepared: the facts the engine got are
complete, as far as it can tell. The fix is a facts field for EIC-only children, which belongs to
the engine builder (SPEC change). `test_eic_child_not_dependent` is a strict xfail that starts
passing, and so fails, once the fix lands.

## OTS differences

### D1. OTS skips Schedule 8812 Part II-B at exactly $5,100 (OTS defect)

Case `mfj-3-children-part-iib-binds`. Ours: s8812.27, f1040.28, 32, 33 and 34 are $306. OTS: $225.

Schedule 8812 (2025), above line 21:

> On line 16b, is the amount $5,100 or more?
> No. ... skip Part II-B and enter the smaller of line 17 or line 20 on line 27.
> Yes. If line 20 is equal to or more than line 17, skip Part II-B and enter the amount from line 17 on line 27.
> Otherwise, go to line 21.

Three children make line 16b exactly $5,100 (3 x $1,700). The form says $5,100 goes to Part II-B.
OTS `src/taxsolve_f8812_2025.c` line 234 has `if (L16b <= 5100.0)` and takes the No branch. In
this case line 25 (Social Security and Medicare withheld, $306) beats line 20 ($225), so Part
II-B changes the answer. We follow the form. The `hoh-3-children-part-iib` case also has line 16b
at $5,100, but there the EIC zeroes line 25 and both branches give the same answer.

### R1. OTS keeps cents through Schedule SE (rounding, both allowed)

UntoCaesar returns `freelancer-schedule-c`, `mfj-one-business-each`, `w2-plus-side-business`.
We differ from OTS by $1 on Schedule SE line 12 or 13 and on the lines that follow from it
(Schedule 1 line 15, AGI, taxable income, Schedule 2 line 4, total tax, amount owed).

i1040 (2025), Rounding Off to Whole Dollars:

> You can round off cents to whole dollars on your return and schedules. ... If you have to add
> two or more amounts to figure the amount to enter on a line, include cents when adding the
> amounts and round off only the total.

We round each Schedule SE line, which this text allows. OTS carries cents from line 4a to line 13
and rounds at the end. Both methods are correct. UntoCaesar's expected values match ours on every
line, so the eval cases have no Schedule SE row this close to a half dollar.

### R2. OTS does not round PA-40 line 12 (rounding, OTS out of line)

Cases `pub970-aotc-phase`, `pub970-sli-ex1`, `pub970-sli-ex2`. Ours: pa40.29 and pa40.30 are $0.
OTS: $1, because OTS prints $0.50.

PA-40 instructions (2025), Rounding Numbers:

> On the PA-40 form and schedules, show money amounts in whole-dollars. Eliminate any amount less
> than $0.50 and increase any amount that is $0.50 or more to the next highest dollar.

Each case has PA taxable income of $165,000. Line 12 is 3.07 percent of that, $5,065.50, which
rounds to $5,066. Withholding (line 13) is also $5,066. OTS prints line 12 as $5,065.50 and
subtracts it with the cents, leaving an overpayment of $0.50 on lines 29 and 30. On the form the
overpayment is $0. These amounts are fixed by the Pub 970 examples, so we keep the cases and list
the difference.

## Engine fixes made during this check

**F1. Additional Medicare Tax withheld is refused** (`federal.py` `screens()`, `federal.toml`
`[w2_medicare]` and source `iw2w3`). Before the fix, a W-2 whose box 6 held Additional Medicare
Tax was prepared, and the amount was lost. Now box 6 above 1.45 percent of box 5 (plus $1) is a
refuse flag, `form_8959_withheld`.

- iw2w3 (2025): "In addition to withholding Medicare tax at 1.45%, an employer is required to
  withhold a 0.9% Additional Medicare Tax on any ... wages ... in excess of $200,000."
- i1040 (2025), Line 25c: "Additional Medicare Tax you had withheld. Include the amount shown on
  Form 8959, line 24, in the total on line 25c. Attach Form 8959."

The engine does not cover Form 8959, so the right outcome is needs_human. That matches UntoCaesar's
`refuse-amt-withheld-two-w2-one-employer`.

**F2. Schedule 1-A Part V shows its MAGI and per-person lines** (`federal.py`
`senior_deduction()`). The deduction amount was already right. The engine now also sets s1a.1,
s1a.3 and s1a.36a or s1a.36b, which UntoCaesar prints and the return needs.

- Schedule 1-A (2025), line 1: "Enter the amount from Form 1040 ... line 11b". Line 3: "Add lines
  1 and 2e".
- Line 36a: "If you have a valid social security number ... and were born before January 2,
  1961, enter the amount from line 35". Line 36b is the same for the spouse on a joint return.
