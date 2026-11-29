# Conventions for every skill

This kit runs on small local models (1.7B to 30B class). The model talks and copies facts; Python
does every calculation and every rule. Follow this file for any new skill.

## Layout

```
src/erastus/<area>/<skill>/
  __init__.py
  SKILL.md        what the model reads: rules, numbered steps, tool names, safety
  engine.py       pure functions (no I/O), one per worksheet or rule
  tools.py        TOOLS: list[Tool] wrapping the engine for a model
  data/*.toml     every official figure, with its source (see below)
docs/SPEC-<skill>.md   written before code: numbered rules, interface table, cases table
tests/test_<skill>.py  every SPEC case as a test with exact expected values
```

Register the tools module in `SKILL_MODULES` in `src/erastus/core/registry.py` (already listed for
budgeting, debts, savings, giving, income, careers).

## Code

- Python 3.11+, standard library only. No new dependencies.
- Money: `from erastus.core.money import D, whole` (Decimal; `whole` rounds half up to dollars).
  Keep cents where the real document keeps cents (loan schedules, card statements).
- Tools: `from erastus.core.registry import Tool, num, integer, text, boolean, array`.
  `Tool(name, description, parameters, handler, toolset, required)`.
  Handler signature `handler(args: dict, session: dict) -> dict`. The session dict persists
  across calls in one conversation; keep your state under one key named after the skill.
  Return `{"error": "<how to fix the call>"}` for bad input; never raise for bad input.
  Keep tool descriptions under 15 words and parameter names plain (small models read them).
  Tool names start with the skill prefix: `budget_`, `goal_`, `debt_`, `card_`, `save_`,
  `give_`, `gift_`, `income_`, `career_`.
- Data files: TOML. A `[sources.<id>]` table with `title` and `url` for each official document,
  and each data table carries `src = "<id>"` and `at = "<page, line or section>"`. Read the
  official document before writing a figure. If a figure cannot be confirmed from an official
  source, mark it `unverified = true` and say so in the skill output.
- Heuristics (50/30/20, 3 to 6 months of expenses, resume length) are not official rules: label
  them as rules of thumb in output, with who popularized them if known.
- Persistence beyond the session: JSON under `$ERASTUS_HOME` (default `~/.local/share/erastus`),
  file mode 0600, never secrets.

## Safety and professional standards

- Prepare, explain, plan. Never file, submit, pay, move money, sign in, or contact anyone.
- No investment picks (FINRA Rule 2111, CFA Standard III(C)): explain account types and show
  math under assumptions the person chooses; refer to a fee-only fiduciary for advice.
- No legal advice: point to legal aid or the official agency.
- Never invent facts about the person (experience, income, dates). Ask.
- Flag low confidence with `"flags": [{"level": "review"|"info"|"refuse", "message", "cite"}]`.

## Writing

Plain, direct American English. No em dashes or en dashes anywhere (code, docs, output). Use
commas, colons, parentheses or separate sentences.

## Done check

`.venv/bin/python -m pytest -q` passes (all tests, not just yours) and
`PYTHONPATH=src .venv/bin/python -c "from erastus.core.registry import all_tools; print(len(all_tools()))"`
imports every skill without error (skills not yet written may be missing; yours must load).
