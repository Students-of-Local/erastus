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
| error | The harness crashed on this case (an exception in run.py). Counted apart from the other three and fixed, never scored as a model result. |

When the model server cannot be reached, run.py writes no record and exits 3, and
`scripts/eval-plan.sh` stops, so a resumed run retries those cases. On 2026-11-28 the kernel
OOM killer stopped Ollama while it loaded the 24B model beside a 5 GB virtual machine; before
this rule, every later case was written as a failure in 0.0 seconds.
An HTTP error from a server that is up (Ollama answers 500 when a model's tool call is cut off
at the token limit) is the model giving no answer on that turn, and is judged like any other.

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

CPU-only Linux host, 8 cores, 23 GB RAM, shared with other jobs (load 10 to 17 during the runs).
Ollama with Q4_K_M GGUF builds: LFM3 1.7B (the 1.7B class), LFM2.5 8B-A1B (8B class) and LFM2.5
24B-A2B (the nearest to the 30B class on this host). No 70B class model fits on this host, so
that class is not measured.

The 24B is not measured either. On 2026-11-28 it needed about 11 GB of RAM and 12 GB of swap to
load beside a 5 GB virtual machine, and the kernel OOM killer stopped Ollama, and other agent
sessions with it, before the first answer. Loading it again on this shared host would risk
those sessions, so its row waits for a host with about 24 GB free.

Thinking is off (`think: false`): LFM3 otherwise spends the token budget thinking and returns
empty content.

## Hand-checked returns

Case H1 in `tests/test_spec_cases.py` (married filing jointly, two children, the spouse's
cleaning business) has every key line worked by hand from the 2025 forms: Schedule C 12,400,
SE tax 1,752, EIC 3,118 from the AGI column, ACTC 2,817, PA tax 1,520, spouse's EIT 205.

## Scale: zero failures on tens of thousands of returns

36 cases cannot show a rate near zero: with no failures in n independent cases, the 95% upper
bound on the failure rate is about 3/n (the rule of three), so 36 clean cases only show "under
8.3%". To show under 0.01% takes about 30,000 clean cases.

`evals/tax/generate.py` makes invented returns from a seed: a household (single, married filing
jointly or head of household; children, sometimes a parent or other adult relative), one to four
W-2s, and some of 1099-INT, 1099-G, 1098-E, 1098-T, itemized deductions in free text, educator
expenses, PA 529 gifts (by me, or by both of us), a side business, quarterly estimated payments
and a refused SSA-1099. Each fact is written several ways: five filing status styles per status,
five ways to list children, four date styles (`March 3, 2014`, `Mar 3, 2014`, `2014-03-03`,
`3/3/2014`), four money styles (`1,234.00`, `$1,234.00`, `$1,234`, `1,234`). The answer key is
the engine run on the case's facts; the engine itself is checked against OpenTaxSolver and IRS
examples, so these cases test reading, not arithmetic.

`evals/harness/stress.py START COUNT` runs the v3 pipeline on each case with eleven stand-in models:

| Stand-in | What it does | Must |
| --- | --- | --- |
| perfect | States, for each question, exactly the facts the text supports | pass |
| kind_flipper | Perfect, but every dependent's kind wrong | pass (code sets kind from the words) |
| empty | Answers nothing | never silent wrong |
| liar | Invents a number for every field | never silent wrong |
| confuser | My birth date given to the spouse, me as a dependent, a child dropped, every child a relative | never silent wrong |
| swapper | Two amounts filed under each other's fields | never silent wrong |
| dropper | One amount left out | never silent wrong |
| status_flipper | Single for married and the reverse | never silent wrong |
| notes_skipper | 1098-T notes left out, AOTC years 0 | never silent wrong |
| fuzzer | Perfect, then one value misread at random: a digit, a factor of ten, a near amount, a shifted date, a wrong choice | never silent wrong |
| misfiler | Perfect, then one amount from the text (or a sum of two) filed under a random field of a free-text kind | never silent wrong |

The first 200 generated cases found 221 failures that the 36 hand cases had passed, among them
seven silent wrongs from the perfect reader: a child whose birth date was written `1/26/2009` was
dropped with no stop. Each failure was traced to a reading rule and fixed (SPEC-extract rules 28
to 37), with a test that fails when the rule is turned off. `tests/test_generated_cases.py` keeps
120 generated cases in the suite.

Result on commit 314b2a4, seeds 0 to 29,999 (`evals/runs/stress/final-30000-314b2a4.json`): 330,000
runs, 0 failures. The perfect and kind_flipper readers passed all 30,000; no stand-in gave a
silent wrong. With no failures in 30,000 cases, the 95% upper bound on the silent wrong rate is
3/30,000 = 0.01% for each stand-in. Passes by stand-in (a pass is a right return; the rest
stopped for a person):

| Stand-in | Passed of 30,000 | Silent wrongs |
| --- | --- | --- |
| perfect | 30,000 | 0 |
| kind_flipper | 30,000 | 0 |
| swapper | 30,000 | 0 |
| notes_skipper | 30,000 | 0 |
| misfiler | 24,277 | 0 |
| dropper | 24,173 | 0 |
| confuser | 12,145 | 0 |
| fuzzer | 9,503 | 0 |
| empty, liar, status_flipper | 0 | 0 |

Rule 37 (code reads a plainly labeled line the model missed) raised passes with no new silent
wrong: on seeds 0 to 2,999, swapper 2,658 to 3,000, dropper 2,095 to 2,372, misfiler 2,158 to
2,447, fuzzer 922 to 952. Its first run found one silent wrong (`supplies 529` read as the form
number 529, so no check saw the amount); rule 32 now counts it, and the rerun had none.

Rules 39 to 43 (found on the live v4 runs) changed the tools after that run, so seeds 0 to 2,999
ran again on the final code, da41611 (`evals/runs/stress/rule43-3000.json`): 33,000 runs, 0
failures, with the same passes per stand-in as on 75daabb (perfect, kind_flipper, swapper and
notes_skipper 3,000; misfiler 2,454; dropper 2,372; confuser 1,249; fuzzer 952).

Random misfiles can miss a rare one, so `evals/harness/misfile_all.py` tries every misfile on the
36 hand cases: each free-text line, each kind, each field, each written amount and each sum of
two, one at a time on top of the perfect reader. Its first run gave 7 silent wrongs in 3,975 runs;
SPEC-extract rule 38 (each amount used once per line, a business needs business words) closed
them, and the rerun gave 0, as did the run on da41611. Turning rule 38's amount check off brings
back 3.

What this shows and what it does not: it shows the code never lets a wrong reading through for
these wordings and these kinds of misreading. It does not show a real model reads well; that is
the pass rate in the results below, measured on real models. A wording the generator does not
make can still trip the code, which is why every reading rule fails closed: anything not read
for certain stops the return for a person.

## Results

Filled from `evals/runs/full/summary.json` by `evals/harness/report.py evals/runs/full`.
