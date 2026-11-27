"""Hermes Agent plugin entry point (pip entry-point group `hermes_agent.plugins`).

Registers every skill's tools and SKILL.md. Enable it in ~/.hermes/config.yaml:

    plugins:
      enabled: [assist]

Skills load as `assist:<skill>` (for example `assist:taxes`).
"""

from __future__ import annotations

from pathlib import Path

from assist.core import registry

_SESSIONS: dict[str, dict] = {}
_MAX_SESSIONS = 64


def _session(kw: dict) -> dict:
    key = str(kw.get("session_id") or kw.get("task_id") or "default")
    if key not in _SESSIONS and len(_SESSIONS) >= _MAX_SESSIONS:
        _SESSIONS.pop(next(iter(_SESSIONS)))
    return _SESSIONS.setdefault(key, {})


def _handler(tool: registry.Tool):
    def handle(args: dict, **kw) -> str:
        return registry.dumps(tool.call(args if isinstance(args, dict) else {}, _session(kw)))
    return handle


def skill_files() -> list[tuple[str, Path, str]]:
    root = Path(__file__).parent
    out = []
    for path in sorted(root.rglob("SKILL.md")):
        head = path.read_text().split("---")
        meta = dict(line.split(":", 1) for line in head[1].strip().splitlines() if ":" in line) if len(head) > 2 else {}
        out.append((meta.get("name", path.parent.name).strip(), path, meta.get("description", "").strip()))
    return out


def register(ctx) -> None:
    for tool in registry.all_tools():
        ctx.register_tool(
            name=tool.name,
            toolset=tool.toolset,
            schema=tool.schema()["function"],
            handler=_handler(tool),
            description=tool.description,
        )
    for name, path, desc in skill_files():
        ctx.register_skill(name, path, desc)
