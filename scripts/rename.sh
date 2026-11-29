#!/usr/bin/env bash
# Rename the package token everywhere: `erastus` -> NEW and `ERASTUS` -> NEW in upper case.
#   scripts/rename.sh newname          show what would change
#   scripts/rename.sh newname --apply  change files and move src/erastus
# Matches whole words and ERASTUS_* prefixes only. Run on a clean git tree.
set -euo pipefail
cd "$(dirname "$0")/.."
NEW=${1:?usage: scripts/rename.sh <newname> [--apply]}
[[ "$NEW" =~ ^[a-z][a-z0-9_]*$ ]] || { echo "name must be a lowercase Python identifier" >&2; exit 2; }
UP=$(printf '%s' "$NEW" | tr '[:lower:]' '[:upper:]')
files=$(git ls-files | xargs grep -lE '\berastus\b|\bERASTUS\b|\bERASTUS_' 2>/dev/null | grep -v '^scripts/rename.sh$' || true)
echo "$(printf '%s\n' $files | grep -c . ) files mention the token"
if [ "${2:-}" != "--apply" ]; then printf '%s\n' $files; exit 0; fi
for f in $files; do sed -i -E "s/\berastus\b/$NEW/g; s/\bERASTUS\b/$UP/g; s/\bERASTUS_/${UP}_/g" "$f"; done
git mv src/erastus "src/$NEW"
echo "renamed to $NEW; run scripts/doctor.sh"
