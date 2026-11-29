"""Load the careers data files once: vocabulary, word lists and cited guidance."""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"


@lru_cache(maxsize=None)
def load(name: str) -> dict:
    return tomllib.loads((DATA / f"{name}.toml").read_text(encoding="utf-8"))


def cite(table: str) -> str:
    """'<title>, <at>: <url>' for a guidance table, or 'rule of thumb'."""
    g = load("guidance")
    entry = g[table] if "." not in table else g[table.split(".")[0]][table.split(".")[1]]
    if "src" not in entry:
        return "rule of thumb"
    src = g["sources"][entry["src"]]
    return f"{src['title']}, {entry['at']}: {src['url']}"
