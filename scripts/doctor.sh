#!/usr/bin/env bash
# Check that the kit imports, every skill loads, the tests pass and a local model is reachable.
set -uo pipefail
cd "$(dirname "$0")/.."
PYBIN=${PYBIN:-.venv/bin/python}
ok() { printf 'ok    %s\n' "$1"; }
bad() { printf 'FAIL  %s\n' "$1"; status=1; }
status=0
"$PYBIN" -c 'import erastus' 2>/dev/null && ok "package imports" || bad "package imports (run scripts/install.sh)"
n=$(PYTHONPATH=src "$PYBIN" -c 'from erastus.core.registry import all_tools; print(len(all_tools()))' 2>&1) && ok "$n tools load" || bad "tools load: $n"
"$PYBIN" -m pytest -q >/tmp/erastus-doctor-$$.log 2>&1 && ok "tests: $(tail -1 /tmp/erastus-doctor-$$.log)" || bad "tests: $(tail -1 /tmp/erastus-doctor-$$.log)"
rm -f /tmp/erastus-doctor-$$.log
HOST=${OLLAMA_HOST:-127.0.0.1:11434}
if models=$(curl -s --max-time 3 "http://$HOST/api/tags"); then
  ok "ollama at $HOST: $(printf '%s' "$models" | "$PYBIN" -c 'import json,sys; print(", ".join(m["name"] for m in json.load(sys.stdin)["models"]) or "no models")')"
else
  printf 'info  no Ollama at %s (only needed for local models and evals)\n' "$HOST"
fi
exit $status
