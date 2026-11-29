# Security Policy

## Scope

Erastus is a local-first personal finance and careers skill suite for Hermes Agent. Every shipped skill uses only the Python standard library and makes no network calls.

## Built-in safety boundaries

1. **No filing, spending, or signing in.** No tool can file a tax return, submit an aid application, pay a bill, transfer money, trade, sign in to an account, or send a message. `tests/test_plugin_and_safety.py` enforces this boundary.
2. **No sensitive identifiers stored.** Tax fact schemas carry no Social Security numbers, bank account numbers, or routing numbers. Saved local files under `$ERASTUS_HOME` use directory mode `0700` and file mode `0600`.
3. **Code reads forms and checks numbers.** Tax forms are parsed by deterministic code, and free-text amounts entered by a model are checked against what the person actually wrote ([docs/SPEC-extract.md](docs/SPEC-extract.md)).
4. **Refuse out-of-scope returns.** Anything outside the modeled rules raises a `REFUSE` flag for a human preparer rather than guessing.

## Reporting a vulnerability

Report security issues, data-handling bugs, or unsafe tool behavior through GitHub private vulnerability reporting on the repository's **Security** tab (`Security > Advisories > Report a vulnerability`).

Do not open a public issue for an unpatched security vulnerability. Include the affected file or tool name, steps to reproduce with invented sample data, and the expected versus actual behavior.
