"""docs/SOURCES.md must match the [sources] tables, and every source must have a title and an https URL or an existing repo doc."""

import importlib.util
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load():
    spec = importlib.util.spec_from_file_location("sources", ROOT / "scripts/sources.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sources_doc_is_current():
    assert (ROOT / "docs/SOURCES.md").read_text() == load().render(), "run python scripts/sources.py"


def test_every_source_has_title_and_https_url():
    for path in (ROOT / "src/erastus").rglob("*.toml"):
        for key, s in (tomllib.loads(path.read_text()).get("sources") or {}).items():
            assert s.get("title"), f"{path.name}:{key}"
            url = s.get("url", "")
            assert s.get("unverified") or url.startswith("https://") or (url.startswith("docs/") and (ROOT / url).exists()), f"{path.name}:{key} {url}"
