# Working in this repo

Read docs/CONVENTIONS.md before adding or changing a skill. Read docs/SPEC-<skill>.md before
changing that skill; change the spec first when a rule changes.

## Done check

```
scripts/doctor.sh                 # imports, every skill loads, full test suite
scripts/hermes-smoke.sh           # only when the Hermes plugin or registry changed
```

A change is done when `scripts/doctor.sh` prints no FAIL line.

## Rules

- Standard library only. No runtime dependencies.
- Every official figure lives in a data TOML with its source URL and page; tests check figures
  against the official tables wherever a table exists.
- No tool may file, submit, pay, transfer, send or sign in (`tests/test_plugin_and_safety.py`).
- Invented data only in tests and evals. Never commit real returns, statements or resumes.
- No em dashes or en dashes in any file.
- Keep the package token `assist` rename-safe: do not use the word as a verb in prose
  (docs/RENAME.md).
