# Tax eval cases

`cases/<id>.json` holds 36 tax year 2025 returns for Erie, PA residents. Every person is invented,
or comes from an IRS publication example. Each case is both an answer key for model evals
(`evals/harness/run.py` reads `documents` and scores against `expected`) and a regression case
for the engine (`tests/test_tax_eval_cases.py`).

## Format

```json
{
  "id": "hoh-2-children",
  "source": "invented",
  "oracle": "ots",
  "documents": "Printed text of every form the person hands over (W-2, 1099, 1098-T, notes).",
  "facts": { "...": "engine facts, the strict schema in docs/SPEC-taxes.md" },
  "expected": { "f1040.11a": 0, "...": 0, "outcome": "prepared" },
  "notes": "What the case exercises and anything a reader must know."
}
```

- `id` matches the file name.
- `source` is `invented`, `UntoCaesar tests/golden/2025/<name>`, or an IRS publication with the
  chapter, example and page (`IRS Pub 970 (2025), Chapter 4, ..., page 34`).
- `documents` is what the model sees. It uses the same amounts as `facts`, and every W-2 box 1
  in the facts appears in it with cents.
- `facts` is what a correct reading of `documents` gives the engine.
- `expected` has exactly these keys, with whole dollars. A line the return leaves blank is 0.

  | Key | Line |
  | --- | --- |
  | f1040.11a | AGI |
  | f1040.15 | Taxable income |
  | f1040.16 | Tax |
  | f1040.24 | Total tax |
  | f1040.27a | Earned income credit |
  | f1040.28 | Additional child tax credit |
  | f1040.34 | Overpaid |
  | f1040.37 | Amount you owe |
  | pa40.12 | PA tax liability |
  | pa40.21 | PA tax forgiveness credit |
  | eit.9 | Erie earned income tax |
  | lst.owed | Local services tax still owed |
  | outcome | prepared, prepared_with_flags, needs_human or invalid |

## Oracles

`oracle` names the independent check behind `expected`.

| Oracle | Cases | Meaning |
| --- | --- | --- |
| ots | 26 | OpenTaxSolver 2025 v23.07 computes the same federal and PA-40 lines (`tests/test_oracle_ots.py`). |
| hand | 6 | An IRS publication worked example; the published amounts are asserted in `tests/test_tax_eval_cases.py`. The 5 prepared ones also run through OTS. |
| untocaesar | 2 | Converted from an UntoCaesar golden return; UntoCaesar's lines match ours (`tests/test_oracle_untocaesar.py`), and OTS agrees too. |
| none | 2 | Refused returns (SSA-1099, 1099-R); nothing to compute. |

Every runnable case (all but the three needs_human ones) is checked against OTS. The known
differences are listed in `docs/EVALS-oracles.md`.

## Rules for new cases

1. Invented people only: no real names, SSNs, EINs or addresses.
2. Keep taxable income (f1040.15) at least $3 away from a $50 Tax Table row edge (mod 50 between
   3 and 47). OTS and the Tax Table can round differently on an edge. `make_cases.py` prints EDGE
   when a case breaks this rule.
3. No dashes other than the ASCII hyphen anywhere in a case.
4. Write cases with `make_cases.py` and rerun it after an engine change. It recomputes `expected`
   and asserts every published amount in the IRS examples. Then run
   `.venv/bin/python -m pytest -q tests/test_tax_eval_cases.py tests/test_oracle_ots.py`.
   If a scored value moved, the OTS test must still pass before the new value counts.

## Coverage

- Single W-2 filers at low, middle and high income, including educator expenses and 401(k).
- Head of household with 1, 2 and 3 children: EIC, CTC and ACTC, with Part II-B on the 3-child cases.
- Married filing jointly with two earners, with 3 children where Part II-B binds.
- Schedule C profit, and a Schedule C loss with wages.
- AOTC and LLC, both alone and in the phaseout (Pub 970).
- Itemized deductions with SALT, below and at the cap.
- Seniors, with the Schedule 1-A senior deduction below and inside its phaseout.
- Schedule B interest, qualified dividends with capital gain distributions, 1099-G unemployment.
- Student loan interest below and inside the phaseout (Pub 970 Examples 1 and 2).
- Excess Social Security withholding from two employers.
- Erie LST low-income exemption ($11,000 or less).
- PA Schedule SP at 100 percent and partial forgiveness, and the PA 529 deduction.
- Refused SSA-1099 and 1099-R, and Pub 596 Example 1 (refused for the same documents).
- Pub 596 Example 2: EIC with two children, AGI $33,555, credit $6,498 (page 23).

Pub 4491 was not available offline, so the worked examples come from Pub 596 and Pub 970.
