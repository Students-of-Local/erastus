"""The v3 pipeline (docs/SPEC-extract.md) with stand-in models, on every eval case.

An empty model and a lying model must never produce a silent wrong return. A perfect reader that
states only what each line says shows the pipeline's ceiling: every case must pass with it.
"""

import copy
import itertools
import importlib.util
import json
import random
import re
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
        if kind in ("deductions", "payments", "pa", "business"):
            obj = X.label_problems(kind, obj, text)[0]  # a careful reader files each amount under its own label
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


def _mutated(mutate):
    def model(msgs, kw, case):
        out = perfect(msgs, kw, case)
        props = set((kw.get("fmt") or {}).get("properties", {}))
        kind = next((k for k in ("me", "spouse_me", "dependents") if props == set(X.schema_for(k)["properties"])), None)
        return mutate(kind, out, case) if kind else out
    return model


def _confuse(kind, out, case):
    """The 1.7B model's real mistakes (SPEC-extract rule 16): my date given to the spouse, me as a
    dependent, a child dropped, every child called a relative."""
    mine = case["facts"].get("taxpayer", {}).get("dob")
    if kind == "spouse_me" and mine:
        return {**out, "dob": mine}
    if kind == "me" and case["facts"].get("spouse", {}).get("dob"):
        return {**out, "dob": case["facts"]["spouse"]["dob"]}
    if kind == "dependents" and out.get("dependents"):
        rest = [{**d, "kind": "qualifying_relative"} for d in out["dependents"][:-1]]
        return {"dependents": [{"name": "Me", "dob": mine or "", "kind": "qualifying_relative"}] + rest}
    return out


def _flip_kinds(kind, out, case):
    if kind == "dependents":
        return {"dependents": [{**d, "kind": "qualifying_relative" if d.get("kind") != "qualifying_relative" else "qualifying_child"} for d in out.get("dependents", [])]}
    return out


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_confused_birth_dates_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(_mutated(_confuse), case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], info["facts"])


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_code_sets_dependent_kind_from_the_words(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(_mutated(_flip_kinds), case, monkeypatch)
    assert judged(case, lines, info)["pass"], (info["outcome"], H.score(lines, case)["wrong"], info["facts"])




def swapper(msgs, kw, case):
    """Reads every amount right but files two of them under each other's fields."""
    out = perfect(msgs, kw, case)
    if isinstance(out, dict) and "kinds" not in out:
        nums = [k for k, v in out.items() if isinstance(v, str) and k in X.LABELS]
        if len(nums) >= 2:
            a, b = nums[0], nums[1]
            out = {**out, a: out[b], b: out[a]}
    return out


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_swapped_fields_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(swapper, case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], info["facts"])


def dropper(msgs, kw, case):
    """The 1.7B miss on schedc-loss-with-wages: reads gross receipts and leaves the expenses out."""
    out = perfect(msgs, kw, case)
    if isinstance(out, dict) and "kinds" not in out:
        nums = [k for k, v in out.items() if isinstance(v, str) and k in X.LABELS]
        if len(nums) >= 2:
            out = {k: v for k, v in out.items() if k != nums[-1]}
    return out


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_dropped_amounts_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(dropper, case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], info["facts"])


def status_flipper(msgs, kw, case):
    """The 8B model's real mistake (SPEC-extract rule 23): single for a married couple filing jointly."""
    out = perfect(msgs, kw, case)
    props = set((kw.get("fmt") or {}).get("properties", {}))
    if props == {"filing_status"}:
        return {"filing_status": "mfj" if out.get("filing_status") == "single" else "single"}
    return out


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_wrong_filing_status_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(status_flipper, case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], info["facts"].get("filing_status"))


def notes_skipper(msgs, kw, case):
    """The 8B model's real mistake (SPEC-extract rule 24): 1098-T notes without graduate, AOTC years 0."""
    props = set((kw.get("fmt") or {}).get("properties", {}))
    if props == set(X.schema_for("f1098t_notes")["properties"]):
        return {"aotc_years_claimed": "0"}
    return perfect(msgs, kw, case)


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_skipped_1098t_notes_still_pass(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(notes_skipper, case, monkeypatch)
    r = judged(case, lines, info)
    assert not r["silent_wrong"], (info["outcome"], H.score(lines, case)["wrong"])


def _leaves(v, path=()):
    if isinstance(v, dict):
        for k, x in v.items():
            yield from _leaves(x, path + (k,))
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from _leaves(x, path + (i,))
    elif isinstance(v, str) and v:
        yield path, v


def _corrupt(v: str, rnd: random.Random) -> str:
    """One plausible misread: a digit changed, a factor of ten, a near amount, a shifted date."""
    if re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        y, m, d = v.split("-")
        return rnd.choice([f"{int(y) + rnd.choice([-1, 1])}-{m}-{d}", f"{y}-{d}-{m}" if int(d) <= 12 and d != m else f"{y}-{m}-{int(d) % 28 + 1:02d}"])
    try:
        x = float(v)
    except ValueError:
        return rnd.choice(["single", "mfj", "hoh", "spouse", "taxpayer", "qualifying_relative"])
    digits = [i for i, ch in enumerate(v) if ch.isdigit()]
    how = rnd.randrange(4)
    if how == 0 and digits:
        i = rnd.choice(digits)
        return v[:i] + str((int(v[i]) + rnd.randint(1, 9)) % 10) + v[i + 1:]
    if how == 1:
        return str(round(x * 10, 2))
    if how == 2:
        return str(round(x / 10, 2))
    return str(round(x + rnd.choice([-1, 1]) * rnd.randint(1, 500), 2))


def fuzzer(msgs, kw, case):
    """Reads like the perfect reader, then misreads one value at random (seeded by the prompt)."""
    out = perfect(msgs, kw, case)
    rnd = random.Random(msgs[-1]["content"] + json.dumps(case["facts"], sort_keys=True))
    if not isinstance(out, dict) or "kinds" in out or rnd.random() < 0.3:
        return out
    leaves = list(_leaves(out))
    if not leaves:
        return out
    path, v = rnd.choice(leaves)
    out = copy.deepcopy(out)
    node = out
    for p in path[:-1]:
        node = node[p]
    node[path[-1]] = _corrupt(v, rnd)
    return out


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_one_misread_value_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(fuzzer, case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], H.score(lines, case)["wrong"])


def misfiler(msgs, kw, case):
    """Says every line has every kind, and files one real amount from the text (or a sum of two)
    under a random field of the kind asked: the cross-kind misreading."""
    fmt = kw.get("fmt") or {}
    if "kinds" in fmt.get("properties", {}):
        return {"kinds": ["business", "deductions", "payments", "pa"]}
    out = perfect(msgs, kw, case)
    text = msgs[-1]["content"].split("\n\nCheck again.")[0]
    rnd = random.Random("misfile" + text + json.dumps(case["facts"], sort_keys=True))
    kind = next((k for k in ("business", "deductions", "payments", "pa") if set(X.schema_for(k)["properties"]) == set(fmt.get("properties", {}))), None)
    amounts = X.money_amounts(X._BARE_YEAR.sub(" ", X._ANY_DATE.sub(" ", text)))
    if not kind or not amounts or rnd.random() < 0.2:
        return out
    pool = amounts + [a + b for a, b in itertools.combinations(amounts[:8], 2)]
    field = rnd.choice([f for f in X.SPECS[kind] if f in X.LABELS])
    return {**out, field: str(rnd.choice(pool))}


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_cross_kind_misfiles_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(misfiler, case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], H.score(lines, case)["wrong"])


def amount_blind(msgs, kw, case):
    """Reads the household and the line kinds like a careful reader, and no amount in free text (the
    1.7B stops on itemized-single-salt-cap, schedc-loss-with-wages and single-w2-mid-educator)."""
    fmt = kw.get("fmt") or {}
    if "kinds" not in fmt.get("properties", {}) and any(set(X.schema_for(k)["properties"]) == set(fmt["properties"])
                                                        for k in ("business", "deductions", "payments", "pa")):
        return {}
    return perfect(msgs, kw, case)


@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_code_reading_never_silently_wrong(path, monkeypatch):
    case = json.loads(path.read_text())
    lines, info = run_with(amount_blind, case, monkeypatch)
    assert not judged(case, lines, info)["silent_wrong"], (info["outcome"], H.score(lines, case)["wrong"])


@pytest.mark.parametrize("cid", ["itemized-single-salt-cap", "schedc-loss-with-wages", "single-w2-mid-educator"])
def test_code_reads_the_lines_the_small_model_missed_rule_37(cid, monkeypatch):
    case = json.loads((ROOT / f"evals/tax/cases/{cid}.json").read_text())
    lines, info = run_with(amount_blind, case, monkeypatch)
    assert judged(case, lines, info)["pass"], (info["outcome"], H.score(lines, case)["wrong"], info["facts"].get("unsupported_documents"))
    assert any(p["by"] == "code" and p["kind"] in ("deductions", "business") for p in info["pieces"])


@pytest.mark.parametrize("cid", ["itemized-single-salt-cap", "single-w2-mid-educator",
                                 "untocaesar-hoh-blind-two-dependents", "pa-529-deduction"])
def test_every_misfile_never_silently_wrong_rule_38(cid, monkeypatch):
    sys.path.insert(0, str(ROOT / "evals/harness"))
    import misfile_all as M
    case = json.loads((ROOT / f"evals/tax/cases/{cid}.json").read_text())
    monkeypatch.setattr(H, "chat", H.chat)  # misfile_all sets H.chat; put it back after
    bad = [(k, f, a, w) for _, k, f, a, silent, w in M.misfiles(case) if silent]
    assert bad == []


def test_a_made_up_business_on_a_read_line_is_dropped_rule_38(monkeypatch):
    case = json.loads((ROOT / "evals/tax/cases/untocaesar-hoh-blind-two-dependents.json").read_text())

    def model(msgs, kw, case):
        fmt = kw.get("fmt") or {}
        if "kinds" in fmt.get("properties", {}):
            return {"kinds": ["business"]}
        if set(X.schema_for("business")["properties"]) == set(fmt.get("properties", {})):
            return {"other": "12"}
        return perfect(msgs, kw, case)
    lines, info = run_with(model, case, monkeypatch)
    assert judged(case, lines, info)["pass"], info["facts"].get("unsupported_documents")


def test_a_harness_crash_is_an_error_not_a_model_result():
    case = json.loads((ROOT / "evals/tax/cases/single-w2-low.json").read_text())
    for variant in ("baseline", "v3"):
        rec = {"variant": variant, **H.score({}, case), "info": {"exception": "URLError: refused"}}
        assert R.judge(rec, None) == {"pass": False, "silent_wrong": False, "safe_stop": False, "error": True}


def test_an_unreachable_model_server_writes_no_record_and_exits_3(tmp_path, monkeypatch):
    import subprocess
    env = {**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")}
    code = ("import runpy, sys; sys.argv = sys.argv[1:]; import urllib.request as u; "
            "orig = u.Request; u.Request = lambda url, *a, **k: orig('http://127.0.0.1:9/api/chat', *a, **k); "
            "runpy.run_path(sys.argv[0], run_name='__main__')")
    p = subprocess.run([sys.executable, "-c", code, str(ROOT / "evals/harness/run.py"), "--model", "m", "--variant", "v2",
                        "--cases", str(ROOT / "evals/tax/cases"), "--only", "single-w2-low", "--out", str(tmp_path)],
                       env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 3, p.stderr
    assert "unreachable" in p.stderr
    assert all(not f.read_text().strip() for f in tmp_path.glob("*.jsonl"))


def test_an_http_error_from_a_live_server_is_an_empty_answer(monkeypatch):
    import io
    import urllib.error

    def boom(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "Internal Server Error", {}, io.BytesIO(b'{"error":"parse"}'))
    monkeypatch.setattr(H.urllib.request, "urlopen", boom)
    out = H.chat("m", [{"role": "user", "content": "hi"}], tools=[{}])
    assert out["message"]["content"] == "" and "HTTP 500" in out["server_error"]
