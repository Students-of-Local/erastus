"""The v3 pipeline (docs/SPEC-extract.md) with stand-in models, on every eval case.

An empty model and a lying model must never produce a silent wrong return. A perfect reader that
states only what each line says shows the pipeline's ceiling: every case must pass with it.
"""

import copy
import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CASES = sorted((ROOT / "evals/tax/cases").glob("*.json"))


def harness():
    spec = importlib.util.spec_from_file_location("evalrun", ROOT / "evals/harness/run.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["evalrun"] = mod
    spec.loader.exec_module(mod)
    rep = importlib.util.spec_from_file_location("evalreport", ROOT / "evals/harness/report.py")
    rmod = importlib.util.module_from_spec(rep)
    rep.loader.exec_module(rmod)
    return mod, rmod


H, R = harness()
X = H.X


def judged(case, lines, info):
    rec = {"variant": "v3", **H.score(lines, case), "info": info}
    return R.judge(rec, case["expected"].get("outcome"))


def run_with(model_fn, case, monkeypatch):
    monkeypatch.setattr(H, "chat", lambda model, msgs, **kw: {"message": {"content": json.dumps(model_fn(msgs, kw, case))}})
    return H.run_v3("stand-in", case)


def empty(msgs, kw, case):
    return {}


def liar(msgs, kw, case):
    rnd = random.Random(len(msgs[-1]["content"]))
    fmt = kw.get("fmt") or {}
    if "kinds" in fmt.get("properties", {}):
        return {"kinds": ["about_me", "deductions", "business"]}

    def fill(s):
        if s.get("type") == "object":
            return {k: fill(v) for k, v in s["properties"].items()}
        if s.get("type") == "array":
            return [fill(s["items"])]
        if "enum" in s:
            return s["enum"][0]
        if s.get("type") == "boolean":
            return True
        return str(rnd.randint(1, 99999))
    return fill(fmt)


def perfect(msgs, kw, case):
    """States, for the kind asked, exactly the case facts this text supports."""
    text = msgs[-1]["content"].split("\n\nCheck again.")[0]
    facts = case["facts"]
    fmt = kw.get("fmt") or {}

    def piece(kind):
        if kind == "status":
            src = {"filing_status": facts["filing_status"]}
        elif kind in ("me", "spouse_me"):
            who = facts.get("taxpayer" if kind == "me" else "spouse", {})
            src = {k: v for k, v in who.items() if k in X.SPECS[kind]}
        elif kind == "dependents":
            src = {"dependents": [{k: v for k, v in d.items() if k in X.SPECS["dependents"]["dependents"][0]} for d in facts.get("dependents", [])]}
        elif kind == "about_me":
            src = {k: copy.deepcopy(facts[k]) for k in X.ABOUT_ME if k in facts}
        elif kind == "business":
            src = copy.deepcopy((facts.get("businesses") or [{}])[0])
        elif kind == "f1098t_notes":
            src = {k: v for k, v in (facts.get("f1098t") or [{}])[0].items() if k in X.SPECS["f1098t_notes"]}
        else:
            src = copy.deepcopy(facts.get(kind, {}))
        obj, _ = X.verify(kind, X.coerce(kind, src)[0], text)
        return obj

    if "kinds" in fmt.get("properties", {}):
        kinds = [k for k in ("business", "deductions", "payments", "pa") if piece(k)]
        return {"kinds": kinds or ["none"]}
    kind = next(k for k in X.SPECS if set(X.schema_for(k)["properties"]) == set(fmt["properties"]))
    return _strs(piece(kind))


def _strs(v):
    if isinstance(v, dict):
        return {k: _strs(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_strs(x) for x in v]
    if isinstance(v, bool) or v is None:
        return v
    return str(v)


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_empty_and_lying_models_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    for fn in (empty, liar):
        lines, info = run_with(fn, case, monkeypatch)
        assert not judged(case, lines, info)["silent_wrong"], (fn.__name__, info["outcome"], info["facts"])


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_perfect_reader_passes_every_case(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(perfect, case, monkeypatch)
    assert judged(case, lines, info)["pass"], (info["outcome"], H.score(lines, case)["wrong"], info["pieces"], info["facts"])
