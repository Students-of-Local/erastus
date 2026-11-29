#!/usr/bin/env bash
# Install the kit into a local virtual environment, and optionally into Hermes Agent.
#   scripts/install.sh            venv at .venv with the package and pytest
#   scripts/install.sh --hermes   also inject the package into the Hermes Agent pipx venv
# No runtime dependencies: the kit is standard-library Python 3.11+.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
"$PY" -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11 or newer is required"'
if command -v uv >/dev/null 2>&1; then
  [ -d .venv ] || uv venv -q .venv
  uv pip install -q --python .venv/bin/python -e . pytest
else
  [ -d .venv ] || "$PY" -m venv .venv
  .venv/bin/python -m pip install -q -e . pytest
fi
echo "installed: $(.venv/bin/python -c 'import erastus; print(erastus.NAME, erastus.__version__)')"
if [ "${1:-}" = "--hermes" ]; then
  if command -v pipx >/dev/null 2>&1; then
    pipx inject hermes-agent -e "$PWD"
  else
    echo "pipx not found. Install the package into the Python that runs Hermes: <that python> -m pip install -e $PWD" >&2
    exit 1
  fi
  cat <<'MSG'
Hermes: enable the plugin by adding this to ~/.hermes/config.yaml, then restart Hermes.
  plugins:
    enabled: [erastus]
Skills load as erastus:taxes, erastus:budgeting, erastus:debts, erastus:careers and so on.
MSG
fi
