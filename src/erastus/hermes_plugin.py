"""Hermes Agent plugin entry point (pip entry-point group `hermes_agent.plugins`).

Registers every skill's tools and SKILL.md. Enable it in ~/.hermes/config.yaml:

    plugins:
      enabled: [erastus]

Skills load as `erastus:<skill>` (for example `erastus:taxes`).
"""

from __future__ import annotations

from pathlib import Path

from erastus.core import registry

_SESSIONS: dict[str, dict] = {}
_MAX_SESSIONS = 64


def _session(kw: dict) -> dict:
    key = str(kw.get("session_id") or kw.get("task_id") or "default")
    if key not in _SESSIONS and len(_SESSIONS) >= _MAX_SESSIONS:
        _SESSIONS.pop(next(iter(_SESSIONS)))
    return _SESSIONS.setdefault(key, {})


def _hermes_session(key: str) -> dict:
    if key not in _SESSIONS and len(_SESSIONS) >= _MAX_SESSIONS:
        _SESSIONS.pop(next(iter(_SESSIONS)))
    s = _SESSIONS.setdefault(key, {})
    s["words_required"] = True  # SPEC-extract rule 40: inside Hermes, text is checked against captured words
    return s


def _handler(tool: registry.Tool):
    def handle(args: dict, **kw) -> str:
        s = _session(kw)
        s["words_required"] = True
        return registry.dumps(tool.call(args if isinstance(args, dict) else {}, s))
    return handle


def keep_person_words(**kw) -> None:
    """pre_llm_call hook (SPEC-extract rule 40): keep what the person wrote, under every key a tool call carries."""
    msg = kw.get("user_message")
    if not isinstance(msg, str) or not msg.strip():
        return None
    for key in {str(k) for k in (kw.get("session_id"), kw.get("task_id")) if k}:
        words = _hermes_session(key).setdefault("person_words", [])
        if not words or words[-1] != msg:
            words.append(msg)
    return None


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
    ctx.register_hook("pre_llm_call", keep_person_words)
