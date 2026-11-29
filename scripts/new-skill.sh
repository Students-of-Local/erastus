#!/usr/bin/env bash
# Scaffold a skill that follows docs/CONVENTIONS.md.
#   scripts/new-skill.sh finance/insurance ins
set -euo pipefail
cd "$(dirname "$0")/.."
REL=${1:?usage: scripts/new-skill.sh <area/skill> <tool_prefix>}; PREFIX=${2:?tool prefix}
NAME=$(basename "$REL"); DIR="src/erastus/$REL"; MOD="erastus.${REL//\//.}.tools"
[ -e "$DIR" ] && { echo "$DIR exists" >&2; exit 1; }
mkdir -p "$DIR/data"
: > "$DIR/__init__.py"
cat > "$DIR/SKILL.md" <<MD
---
name: $NAME
description: One sentence on what this skill does.
---

# $NAME

## Rules

1. Python tools do every calculation. Never compute numbers yourself.

## Steps

1. Call \`${PREFIX}_hello\`.
MD
cat > "$DIR/engine.py" <<PY
"""Pure functions for the $NAME skill."""
PY
cat > "$DIR/tools.py" <<PY
"""Tools for the $NAME skill."""

from erastus.core.registry import Tool, text


def hello(args: dict, session: dict) -> dict:
    return {"ok": True, "echo": args.get("name", "")}


TOOLS = [Tool("${PREFIX}_hello", "Say hello.", {"name": text("a name")}, hello, "erastus-$NAME")]
PY
cat > "docs/SPEC-$NAME.md" <<MD
# $NAME spec

## Rules

## Interface

| Tool | Arguments | Returns |
| --- | --- | --- |

## Cases

| # | Input | Expected |
| --- | --- | --- |
MD
cat > "tests/test_$NAME.py" <<PY
from erastus.core.registry import all_tools


def test_tools_load():
    assert any(t.name == "${PREFIX}_hello" for t in all_tools(["$NAME"]))
PY
grep -q "\"$MOD\"" src/erastus/core/registry.py || sed -i "s|^SKILL_MODULES = \[|SKILL_MODULES = [\n    \"$MOD\",|" src/erastus/core/registry.py
echo "created $DIR, docs/SPEC-$NAME.md and tests/test_$NAME.py; registered $MOD"
