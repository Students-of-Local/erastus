#!/usr/bin/env bash
# Load the plugin in a real Hermes Agent install using a throwaway HERMES_HOME, then run a tool.
# Never touches ~/.hermes.   HERMES_PY=/path/to/hermes/venv/bin/python scripts/hermes-smoke.sh
set -euo pipefail
cd "$(dirname "$0")/.."
HPY=${HERMES_PY:-$(dirname "$(readlink -f "$(command -v hermes)")")/python}
if [ ! -x "$HPY" ]; then  # hermes may be a shell wrapper (mise); look in the usual pipx venvs
  for c in ~/.local/share/mise/installs/pipx-hermes-agent/*/hermes-agent/bin/python ~/.local/share/pipx/venvs/hermes-agent/bin/python ~/.local/pipx/venvs/hermes-agent/bin/python; do
    [ -x "$c" ] && HPY=$c
  done
fi
[ -x "$HPY" ] || { echo "set HERMES_PY to the python inside the Hermes venv" >&2; exit 2; }
H=$(mktemp -d); trap 'rm -rf "$H"' EXIT
mkdir -p "$H/plugins/erastus"
printf 'plugins:\n  enabled: [erastus]\n' > "$H/config.yaml"
printf 'name: erastus\nversion: "0.1.0"\ndescription: "smoke test load"\n' > "$H/plugins/erastus/plugin.yaml"
printf 'from erastus.hermes_plugin import register  # noqa: F401\n' > "$H/plugins/erastus/__init__.py"
HERMES_HOME=$H PYTHONPATH=$PWD/src "$HPY" - <<'PY'
import json
from hermes_cli import plugins as P
P.discover_plugins(force=True)
from tools.registry import registry
from erastus.core.registry import all_tools
ours = {t.name for t in all_tools()}
loaded = ours & set(registry.get_all_tool_names())
assert loaded == ours, sorted(ours - loaded)
P.invoke_hook("pre_llm_call", session_id="smoke", task_id="smoke", user_message="Single, born 1990-01-01. W-2 from Acme: box 1 wages 25,000.00; box 2 federal income tax withheld 1,000.00.")
registry.dispatch("tax_start", {"filing_status": "single", "taxpayer_dob": "1990-01-01", "text": "Single, born 1990-01-01."}, task_id="smoke")
registry.dispatch("tax_read_document", {"text": "W-2 from Acme: box 1 wages 25,000.00; box 2 federal income tax withheld 1,000.00."}, task_id="smoke")
out = json.loads(registry.dispatch("tax_compute", {}, task_id="smoke"))
assert out["key_lines"]["f1040.11a"] == 25000, out
print(f"ok: Hermes loaded {len(loaded)} tools; tax_compute AGI {out['key_lines']['f1040.11a']}")
PY
