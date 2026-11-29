"""Command line: run any skill tool without a model, or compute a return from a facts file.

  erastus tools                      list every tool and its skill
  erastus call <tool> '<json args>'  run one tool (state kept in $ERASTUS_HOME/cli-session.json)
  erastus tax <facts.json>           compute the 2025 federal, PA-40 and local returns
  erastus reset                      clear the CLI session
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from erastus.core import registry


def _home() -> Path:
    return Path(os.environ.get("ERASTUS_HOME", Path.home() / ".local/share/erastus"))


def _session_path() -> Path:
    return _home() / "cli-session.json"


def _load() -> dict:
    p = _session_path()
    return json.loads(p.read_text()) if p.exists() else {}


def _save(session: dict) -> None:
    p = _session_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(session, default=str))
    p.chmod(0o600)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    cmd = argv[0]
    if cmd == "tools":
        for t in registry.all_tools():
            print(f"{t.toolset:20s} {t.name:28s} {t.description}")
        return 0
    if cmd == "call" and len(argv) >= 2:
        tools = registry.by_name(registry.all_tools())
        if argv[1] not in tools:
            print(json.dumps({"error": f"no tool {argv[1]}"}))
            return 2
        args = json.loads(argv[2]) if len(argv) > 2 else {}
        session = _load()
        out = tools[argv[1]].call(args, session)
        _save(session)
        print(json.dumps(out, indent=2, default=str))
        return 1 if "error" in out else 0
    if cmd == "tax" and len(argv) == 2:
        from erastus.finance.taxes.engine import compute
        out = compute(json.loads(Path(argv[1]).read_text()))
        print(json.dumps(out, indent=2, default=str))
        return 0 if out["outcome"] != "invalid" else 2
    if cmd == "reset":
        _session_path().unlink(missing_ok=True)
        return 0
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
