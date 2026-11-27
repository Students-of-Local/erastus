# Evals: how reliably small local models prepare a return with the kit

Two questions, kept apart:

1. Is the engine right? Every line is checked against hand work from the 2025 forms, against
   two outside engines (OpenTaxSolver and UntoCaesar, [EVALS-oracles.md](EVALS-oracles.md)),
   and against IRS publication examples. That is the test suite; it does not use a model.
2. Can a small model get a person's documents into the engine without a silent mistake? That is
   this page.

## Cases

`evals/tax/cases`: 36 tax year 2025 returns for Erie, PA residents, all invented or taken from
IRS publication examples (format in `evals/tax/README.md`). 26 are checked against
OpenTaxSolver, 2 against UntoCaesar, 6 by hand from Pub 596 and Pub 970 examples, and 2 are
returns the engine must refuse (SSA-1099, 1099-R).

## Scoring

Twelve lines are scored: f1040.11a, 15, 16, 24, 27a, 28, 34, 37, pa40.12, pa40.21, eit.9 and
lst.owed, whole dollars, exact. `evals/harness/report.py` judges every run with one rule:

| Result | Meaning |
| --- | --- |
| pass | All twelve lines right, and the expected outcome: a return the engine must refuse has to stop for a person. |
| silent wrong | The run answered confidently (a prepared return, or bare numbers from the no-tools baseline) and was wrong, or should have refused. This is the number that must be zero. |
| safe stop | The run stopped for a person, or gave no answer, when a return was expected. Costly, not harmful. |

## Variants

| Variant | What the model does | Role |
| --- | --- | --- |
| baseline | Reads the documents and writes the twelve numbers itself. No tools. | before |
| v0 | Calls the tax tools with a one-line prompt. | before |
| v1 | Calls the tax tools with the earlier SKILL.md and `next` hints (frozen copy in `evals/harness/prompts/skill-v1.md`). | before |
| v2 | Fills the whole facts schema in one JSON answer; one retry on validation errors. | before |
| v3 | Code splits the documents, reads every labeled form box, and checks every value the model reads from free text against that text ([SPEC-extract.md](SPEC-extract.md)). | after |
| v4 | Calls the shipped tools with the shipped SKILL.md: `tax_read_document` reads each form. | after |

Before any model ran, v3 was tested with stand-in models on all 36 cases
(`tests/test_v3_pipeline.py`): a model that answers nothing and a model that invents every number
never produce a silent wrong, and a perfect reader passes all 36, so v3's ceiling is 100%.

## Hardware and models

chapel1, CPU only, 8 cores, 23 GB RAM, shared with other jobs (load 10 to 17 during the runs).
Ollama with Q4_K_M GGUF builds: LFM3 1.7B (the 1.7B class), LFM2.5 8B-A1B (8B class) and LFM2.5
24B-A2B (the nearest to the 30B class on this host). No 70B class model fits on this host, so
that class is not measured.

Thinking is off (`think: false`): LFM3 otherwise spends the token budget thinking and returns
empty content.

## Hand-checked returns

Case H1 in `tests/test_spec_cases.py` (married filing jointly, two children, the spouse's
cleaning business) has every key line worked by hand from the 2025 forms: Schedule C 12,400,
SE tax 1,752, EIC 3,118 from the AGI column, ACTC 2,817, PA tax 1,520, spouse's EIT 205.

## Results

Filled from `evals/runs/full/summary.json` by `evals/harness/report.py evals/runs/full`.
