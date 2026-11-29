# Decision: an extension pack for Hermes Agent, not a fork

Decided 2026-11-27 against Hermes Agent 0.19.0 (installed on chapel1 under mise pipx).

## Choice

`erastus` is a normal Python package that Hermes loads as a pip plugin through the entry-point
group `hermes_agent.plugins` (`pyproject.toml`). It does not copy or patch Hermes source.

## Why

1. Hermes ships several releases a week. A fork would need a merge every week to stay current,
   and every merge risks breaking the finance tools in ways no one notices until a return is
   wrong.
2. The plugin API already covers everything this kit needs:
   - `ctx.register_tool(name, toolset, schema, handler, ...)` for the calculator tools;
   - `ctx.register_skill(name, path, description)` for each SKILL.md, loaded as `erastus:<skill>`;
   - `ctx.register_hook(...)` (for example `pre_tool_call`) if a guard is ever needed.
3. The engine stays independent of Hermes. The same `TOOLS` lists drive the Hermes plugin
   (`src/erastus/hermes_plugin.py`), the CLI (`erastus call ...`) and the eval harness
   (`evals/harness/run.py`). If Hermes changes its plugin API, only one 50-line file changes.
4. Users install one package. No custom Hermes build, no second copy of Hermes to update.

## Costs we accept

- Plugin skills are opt-in loads (`erastus:taxes`) and are not listed in the system prompt's
  skill index. The README tells the person how to load them.
- Pip plugins are gated by `plugins.enabled` in `~/.hermes/config.yaml`; the install script
  prints the two lines to add instead of editing the person's config.
- Session state for tools is keyed by the `session_id` or `task_id` Hermes passes to handlers,
  kept in memory (at most 64 sessions).

## When to revisit

Fork only if a needed behavior cannot be reached through tools, skills, hooks or middleware,
for example a change to how Hermes builds the prompt for very small models. Even then, open an
upstream issue first.
