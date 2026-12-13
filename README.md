<p align="center"><img src="assets/mark-512.png" width="96" alt="Erastus ledger mark"></p>

# Erastus

Erastus is a local-first personal finance and careers skill suite (taxes first) for small local models on [Hermes Agent](https://github.com/NousResearch/hermes-agent). The model reads documents and calls a fixed Python engine that does the math from official formulas, tables, and worked examples. It prepares and explains, and it never files a return, moves money, signs in to an account, or sends anything.

Named for St. Erastus, the city treasurer of Corinth (Romans 16:23). Erastus covers personal and household finance; for business finance and operations, see [Homobonus](https://github.com/Students-of-Local/homobonus).

## Install

```sh
scripts/install.sh            # .venv with the package (standard library only, Python 3.11+)
scripts/doctor.sh             # imports, tools, tests, and whether Ollama is reachable
scripts/install.sh --hermes   # also add it to Hermes Agent (pipx)
```

Then enable the plugin in `~/.hermes/config.yaml` and restart Hermes:

```yaml
plugins:
  enabled: [erastus]
```

Skills load as `erastus:taxes`, `erastus:budgeting`, and so on. `scripts/hermes-smoke.sh` checks the plugin in a throwaway Hermes home without touching yours.

## Use without Hermes

```sh
.venv/bin/erastus tools                            # list every tool and its arguments
.venv/bin/erastus tax examples/facts-single.json   # compute a return from a facts file (invented data)
.venv/bin/erastus call budget_add_income '{"name": "Job", "amount": 1100, "frequency": "biweekly"}'
.venv/bin/erastus call budget_summary '{}'
.venv/bin/erastus reset                            # forget the CLI session
```

## Skills

| Skill | What it does |
| --- | --- |
| `taxes` | Prepares (never files) a 2025 Form 1040 with Schedules 1, 2, 3, A, B, C, SE, 8863, and 8812, the PA-40 with Schedules O and SP, and the Erie, PA local EIT and LST. |
| `budgeting` | Zero-based monthly budget, day-by-day cash flow, savings goals, sinking funds, emergency fund size, and month check. |
| `debts` | Debt list, avalanche and snowball plans, credit card minimums and Regulation Z disclosures, closed-end loan APR (Appendix J), DTI, and which bills come first when money is short. |
| `giving` | Donation log, IRS record rules, AGI limits, itemize vs standard deduction, 2026 changes, and gifts and Form 709. |
| `income` | Pay conversions, job offer comparison, tax to set aside on side or extra income, and benefit screeners. |
| `savings` | Projections under assumptions the person picks, college goal math, kids' accounts compared, and PA 529 deduction. |
| `aid` | Federal Pell Grant and FAFSA Student Aid Index estimates from published formulas, PA State Grant rules and deadlines, scholarship search terms, FTC scholarship and grant scam checks, and Pennsylvania benefit screens (SNAP, WIC, school meals, LIHEAP heating grants, CHIP, Medicaid) against published income limits. Never applies for anything. |
| `careers` | Resume and cover letter keywords, coverage, ATS lint, honest bullets, and `.txt` and `.docx` export. |
| `law` | Personal and household legal preparation: residential lease/tenant checklists, FDCPA/FCRA consumer disputes, contract issue spotters, small-claims evidence packets, estate-prep worksheets, and primary statute/case lookup (`lss`). Prepares only; never practices law or files. |
| `accounts` | Interface only: a future read-only account reader. No tools yet. |

## Docs

- [docs/DECISION-hermes.md](docs/DECISION-hermes.md): why this is a Hermes extension, not a fork.
- [docs/STANDARDS.md](docs/STANDARDS.md): the professional standards each check is tied to.
- [docs/CONVENTIONS.md](docs/CONVENTIONS.md): how to write a skill. `scripts/new-skill.sh` starts one.
- [docs/SOURCES.md](docs/SOURCES.md): every official source, generated from the data files.
- [docs/RENAME.md](docs/RENAME.md): rename the package token with `scripts/rename.sh`.
- [assets/brand.md](assets/brand.md): mark, palette, contrast ratios, typography, and voice.
- `docs/SPEC-*.md`: the rules and case tables each skill's tests come from.

## Evals

`scripts/eval.sh` runs the tax eval set (`evals/tax/cases`) against local Ollama models. A case passes only when every scored line matches the expected value exactly.

## Safety

- No tool can file, submit, apply, pay, transfer, trade, or sign in. A test enforces this by name.
- Tax forms are read by code, not copied by a model, and every number a model reads from free text must appear in that text. Anything not read reliably stops the return for a person ([docs/SPEC-extract.md](docs/SPEC-extract.md)).
- Facts hold no SSNs, account numbers, or other identifiers. Sessions stay on the machine under `$ERASTUS_HOME` (default `~/.local/share/erastus`).
- Anything outside what the engine models raises a `REFUSE` flag for a person to prepare.
- Erastus is an open-source preparation and calculation suite, not a CPA, licensed tax preparer, attorney, or financial advisor.

## License

Released under the [MIT License](LICENSE).
