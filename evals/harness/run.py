"""Run tax eval cases against a local Ollama model and score exact line matches.

Variants (the hill-climb ladder):
  baseline  no tools; the model reads the documents and computes the lines itself
  v0        native tool calls, terse system prompt, tools give no "next" hints
  v1        native tool calls, SKILL.md as the system prompt, tools answer with "next" hints
  v2        one schema-constrained JSON extraction of the facts (Ollama `format`), then the
            engine computes; on a validation error the model gets one retry with the errors

A case passes when every scored line equals the expected value exactly.

  python evals/harness/run.py --model hf.co/LiquidAI/LFM3-1.7B-GGUF:Q4_K_M --variant v1 \
      --cases evals/tax/cases --out evals/runs
"""

from __future__ import annotations

import argparse
import copy
import dataclasses
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from erastus.finance.taxes import facts as F  # noqa: E402
from erastus.finance.taxes import extract as X  # noqa: E402
from erastus.finance.taxes import tools as T  # noqa: E402
from erastus.finance.taxes.engine import compute  # noqa: E402

SCORED = ["f1040.11a", "f1040.15", "f1040.16", "f1040.24", "f1040.27a", "f1040.28", "f1040.34", "f1040.37",
          "pa40.12", "pa40.21", "eit.9", "lst.owed"]
OLLAMA = "http://127.0.0.1:11434/api/chat"
THINK: bool | None = False  # thinking models spend the token budget thinking; off unless --think
SKILL = (ROOT / "src/erastus/finance/taxes/SKILL.md").read_text().split("---", 2)[2]
SKILL_V1 = (ROOT / "evals/harness/prompts/skill-v1.md").read_text().split("---", 2)[2]  # frozen: v0 and v1 measure the kit before tax_read_document
def _unchecked(t):
    """The tool as it was before SPEC-extract rule 22: no text argument, no checks."""
    if not hasattr(t.handler, "unchecked"):
        return t
    return dataclasses.replace(t, parameters={k: v for k, v in t.parameters.items() if k != "text"},
                               handler=t.handler.unchecked, required=[r for r in t.required if r != "text"])


def _v1_next(session: dict) -> str:
    """The next hint as v1 saw it, before SPEC-extract rule 39 took the manual form tools out."""
    f = T._facts(session)
    if not f.get("filing_status") or not f["taxpayer"].get("dob"):
        return "Call tax_start with filing_status and taxpayer_dob."
    if not any(f.get(k) for k in ("w2", "f1099int", "f1099div", "f1099nec", "f1099g", "businesses", "f1098t")):
        return "Add each tax document: tax_add_w2, tax_add_1099int, tax_add_1099div, tax_add_1099nec, tax_add_1099g, tax_add_1098t, tax_add_business."
    return "Add any remaining documents, deductions (tax_set_deductions) and payments (tax_set_payments), then call tax_compute."


def _frozen(t):
    t = _unchecked(t)
    def handler(args, session, _h=t.handler):
        out = _h(args, session)
        if isinstance(out, dict) and "next" in out:
            out["next"] = _v1_next(session)
        return out
    return dataclasses.replace(t, handler=handler)


V1_TOOLS = [_frozen(t) for t in T.ALL_TOOLS if t.name != "tax_read_document"]


def chat(model: str, messages: list, tools=None, fmt=None, num_ctx=16384, timeout=900, num_predict=1200) -> dict:
    body = {"model": model, "messages": messages, "stream": False,
            "options": {"temperature": 0, "num_ctx": num_ctx, "seed": 7, "num_predict": num_predict}, "keep_alive": "30m"}
    if THINK is not None:
        body["think"] = THINK
    if tools:
        body["tools"] = tools
    if fmt:
        body["format"] = fmt
    req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:  # the server answered: a broken model reply (such as a cut-off tool call) is an empty answer
        return {"message": {"role": "assistant", "content": ""}, "server_error": f"HTTP {e.code}: {e.read()[:200]!r}"}
    msg = res.get("message", {})
    if fmt and not msg.get("content", "").strip() and not msg.get("tool_calls"):
        # LFM2.5 8B thinks even with think false and runs out of tokens before answering; an
        # assistant turn that starts the JSON object skips the thinking.
        body["messages"] = messages + [{"role": "assistant", "content": "{"}]
        req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read())
        content = res.get("message", {}).get("content", "")
        if content.strip() and not content.lstrip().startswith("{"):
            res["message"]["content"] = "{" + content
        res["prefilled"] = True
    return res


def score(lines: dict, case: dict) -> dict:
    exp = case["expected"]
    keys = [k for k in SCORED if k in exp]
    right = [k for k in keys if lines.get(k, 0) == exp[k]]
    return {"pass": len(right) == len(keys), "right": len(right), "total": len(keys),
            "wrong": {k: [lines.get(k), exp[k]] for k in keys if k not in right}}


USER = "Here is everything from my tax documents for 2025. I live in Erie, PA.\n\n{docs}"


def run_baseline(model, case):
    ask = ("Compute my 2025 returns yourself. Reply with only a JSON object with these keys and whole-dollar "
           "integer values (0 if none): " + ", ".join(SCORED) + ". f1040.34 is the refund and f1040.37 the amount owed; "
           "pa40.12 is PA tax; pa40.21 is PA tax forgiveness; eit.9 is local earned income tax; lst.owed is local services tax.")
    msgs = [{"role": "user", "content": USER.format(docs=case["documents"]) + "\n\n" + ask}]
    out = chat(model, msgs, fmt="json")
    text = out["message"].get("content", "")
    try:
        got = json.loads(text)
        lines = {k: int(round(float(v))) for k, v in got.items() if k in SCORED and isinstance(v, (int, float, str)) and re.fullmatch(r"-?\d+(\.\d+)?", str(v))}
    except (json.JSONDecodeError, ValueError):
        lines = {}
    return lines, {"turns": 1, "raw": text[:2000]}


def run_tools(model, case, guided: bool, max_turns=40, shipped: bool = False):
    """v0 and v1 use the frozen prompt and tool set; v4 (shipped=True) uses the shipped SKILL.md and every tool."""
    session = {"guide": guided}
    toolset = T.TOOLS if shipped else V1_TOOLS
    tools = [t.schema() for t in toolset]
    by = {t.name: t for t in toolset}
    system = (SKILL if shipped else SKILL_V1) if guided else "You prepare tax returns with the given tools. Enter each document, then call tax_compute."
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": USER.format(docs=case["documents"]) +
            "\n\nPrepare my returns now. All my answers are above; do not ask me questions."}]
    if shipped:  # as the Hermes plugin does (SPEC-extract rule 40): the tools check text against the person's message
        session.update(person_words=[msgs[1]["content"]], words_required=True)
    calls, errors = [], 0
    for turn in range(max_turns):
        out = chat(model, msgs, tools=tools)
        m = out["message"]
        msgs.append({k: m[k] for k in ("role", "content", "tool_calls") if k in m})
        tcs = m.get("tool_calls") or []
        if not tcs:
            if "tax_result" in session:
                break
            msgs.append({"role": "user", "content": "Use the tools. When every document is entered, call tax_compute."})
            continue
        for tc in tcs:
            fn = tc["function"]["name"]
            args = tc["function"].get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            tool = by.get(fn)
            res = tool.call(args, session) if tool else {"error": f"no tool {fn}; tools: {sorted(by)}"}
            errors += "error" in res
            calls.append([fn, args, "error" in res])
            msgs.append({"role": "tool", "content": json.dumps(res, default=str)[:4000], "tool_name": fn})
        if "tax_result" in session and any(c[0] == "tax_compute" for c in calls[-len(tcs):]):
            break
    res = session.get("tax_result") or {}
    return res.get("lines", {}), {"turns": turn + 1, "calls": calls, "tool_errors": errors, "outcome": res.get("outcome")}


def to_json_schema(spec):
    if isinstance(spec, dict):
        return {"type": "object", "properties": {k: to_json_schema(v) for k, v in spec.items()}, "additionalProperties": False}
    if isinstance(spec, list):
        return {"type": "array", "items": to_json_schema(spec[0])}
    if isinstance(spec, tuple):
        return {"type": "string", "enum": list(spec)}
    return {F.NUM: {"type": "number"}, F.INT: {"type": "integer"}, F.BOOL: {"type": "boolean"},
            F.DATE: {"type": "string"}, F.STR: {"type": "string"}}.get(spec, {"type": "array", "items": {"type": "object", "properties": {"code": {"type": "string"}, "amount": {"type": "number"}}}})


V2_TOP = {k: v for k, v in F.TOP.items() if k != "year"}


def run_v2(model, case):
    schema = to_json_schema(V2_TOP)
    schema["required"] = ["filing_status", "taxpayer"]
    guide = ("Extract the facts as JSON for a tax engine. Copy numbers exactly, no $ or commas. "
             "W-2 boxes go in w2 items as box1, box2 ... box19; lst_withheld is the Local Services Tax amount. "
             "1099-INT goes in f1099int, 1099-DIV in f1099div, 1099-NEC in f1099nec, 1099-G in f1099g, 1098-T in f1098t. "
             "Self-employment goes in businesses with gross_receipts and expense names. Dependents need name and dob. "
             "Forms not in the schema (SSA-1099, 1099-R, 1099-B, 1099-K, 1095-A, K-1) go in unsupported_documents. "
             "Leave out anything not stated. Dates are YYYY-MM-DD.")
    msgs = [{"role": "system", "content": guide}, {"role": "user", "content": USER.format(docs=case["documents"])}]
    tries = []
    for attempt in range(2):
        out = chat(model, msgs, fmt=schema)
        text = out["message"].get("content", "")
        try:
            facts = json.loads(text)
        except json.JSONDecodeError:
            facts = {}
        facts = _drop_empty(facts)
        res = compute(copy.deepcopy(facts))
        tries.append({"facts": facts, "errors": res.get("errors")})
        if res["outcome"] != "invalid":
            return res["lines"], {"turns": attempt + 1, "tries": tries, "outcome": res["outcome"]}
        msgs += [{"role": "assistant", "content": text}, {"role": "user", "content": "Fix these errors and answer again: " + "; ".join(res["errors"])}]
    return {}, {"turns": 2, "tries": tries}


CLASSIFY = ("Which kinds of tax facts does this line give? about_me: filing status, birth dates, spouse, children "
            "or dependents, where I live. business: self-employment income and expenses. deductions: mortgage "
            "interest, property tax, charity, medical, student loan interest, classroom supplies. payments: "
            "estimated tax payments. pa: Pennsylvania 529 college savings. none: no facts, such as 'No other income'.")
TOP_KIND = {"w2": "w2", "f1099int": "f1099int", "f1099div": "f1099div", "f1099nec": "f1099nec", "f1099g": "f1099g",
            "f1098t": "f1098t", "businesses": "business", "deductions": "deductions", "payments": "payments", "pa": "pa",
            "filing_status": "about_me", "taxpayer": "about_me", "spouse": "about_me", "dependents": "about_me",
            "local": "about_me", "main_home_us": "about_me"}


def _extract(model, kind, text, feedback="", n=None, roles=None):
    """One model call for one kind on one piece of text, then coerce, verify and coverage (SPEC rules 5, 9, 10)."""
    system = X.HINTS[kind] + " Copy numbers exactly as written. Dates as written. Leave out anything not stated."
    # Rule 16: the dependents question sees only the text after my and my spouse's birth dates.
    shown = text[roles["after_self"]:].lstrip(" .;,") if roles and kind == "dependents" else text
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": shown + feedback}]
    out = chat(model, msgs, fmt=X.schema_for(kind, n), num_predict=600)["message"].get("content", "")
    try:
        obj = json.loads(out)
    except json.JSONDecodeError:
        obj = {}
    obj, p1 = X.coerce(kind, obj)
    obj, p2 = X.verify(kind, obj, text)
    obj, p4 = X.label_problems(kind, obj, text)  # rule 20
    obj, p5 = X.owner_problems(kind, obj, text)  # rule 33
    p4 = p4 + p5
    p2 += p4
    if kind == "dependents" and n and len(obj.get("dependents", [])) < n:
        p2.append(f"dependents: the text has {n} more birth dates and {len(obj.get('dependents', []))} dependents were read")
    p3 = X.about_me_problems(kind, obj, text, roles) if roles else []
    p3 += X.status_problems(kind, obj, text)  # rule 23
    p3 += [f"{kind}.{k}: required and not read" for k in X.REQUIRED.get(kind, []) if k not in obj]
    return obj, p1 + p2 + p3 + X.coverage(kind, obj, text)


def _checked(model, kind, text, n=None, roles=None, note=""):
    """Rule 11: retry once with the problems; a problem that survives makes the return stop for a person."""
    obj, problems = _extract(model, kind, text, note, n=n, roles=roles)
    if problems:
        obj, problems = _extract(model, kind, text, note + "\n\nCheck again. Problems with your last answer: " + "; ".join(problems), n=n, roles=roles)
    return obj, problems


def run_v3(model, case):
    """docs/SPEC-extract.md: code reads labeled forms; the model reads only free text, and every value it
    gives is checked against the text. Anything not read reliably stops the return for a person."""
    pieces, log, unread = [], [], []
    have = {"taxpayer": False, "spouse": False}
    for line in X.split_documents(case["documents"]):
        r = X.read_form(line)
        kind = r["kind"]
        if kind.startswith("unsupported:"):
            pieces.append((kind, {}))
            log.append({"line": line[:60], "kind": kind, "by": "code"})
            continue
        if kind:
            unread += [X.unreadable(u) for u in r["unread"]] + [X.unreadable(f"{p}: {line}") for p in r["problems"]]
            facts = r["facts"]
            if r["rest"]:
                note_kind = "f1098t_notes" if kind == "f1098t" else "deductions"
                obj, problems = _checked(model, note_kind, r["rest"])
                if X.fully_read([obj], r["rest"]):  # rule 19
                    problems = [p for p in problems if p not in X.inventions(problems)]
                problems += X.line_coverage([obj], r["rest"]) + X.amount_use_problems([(note_kind, obj)], r["rest"])  # rules 10, 38
                unread += [X.unreadable(f"{p}: {r['rest']}") for p in problems]
                facts = {**obj, **facts} if kind == "f1098t" else facts
                if kind == "deductions" and obj:
                    pieces.append(("deductions", {k: v for k, v in obj.items() if k not in facts}))
                log.append({"line": line[:60], "kind": note_kind, "by": "model", "problems": problems})
            pieces.append((kind, facts))
            log.append({"line": line[:60], "kind": kind, "by": "code", "unread": r["unread"], "problems": r["problems"]})
            continue
        place = X.residence_problem(line)
        if place:
            unread.append(X.unreadable(place))
        got = []
        roles = X.date_roles(line, have["taxpayer"], have["spouse"])
        for q, n in X.about_me_plan(line, have["taxpayer"], have["spouse"]):
            obj, problems = _checked(model, q, line, n, roles)
            unread += [X.unreadable(f"{p}: {line}") for p in problems]
            if obj:
                got.append(("about_me", X.to_about_me(q, obj)))
                have["taxpayer"] |= bool(obj.get("dob")) and q == "me"
                have["spouse"] |= bool(obj.get("dob")) and q == "spouse_me"
            log.append({"line": line[:60], "kind": q, "by": "model", "problems": problems})
        if X.about_me_line(line):  # rules 28 and 29
            n_deps = sum(len(o.get("dependents", [])) for k, o in got if k == "about_me")
            unread += [X.unreadable(f"{p}: {line}") for p in X.about_me_coverage(line, n_deps)]
        kinds = []
        if X.has_amounts(line):  # a line with no digits outside its dates carries no amount to read
            out = chat(model, [{"role": "system", "content": CLASSIFY}, {"role": "user", "content": line}],
                       fmt=X.classifier_schema(), num_predict=60)["message"].get("content", "")
            try:
                kinds = [k for k in json.loads(out).get("kinds", []) if k in X.LINE_KINDS and k != "about_me"]
            except (json.JSONDecodeError, AttributeError):
                kinds = []
            if not kinds:
                unread.append(X.unreadable(line))
        def read_kinds(note=""):
            found, problems, notes = [], [], []
            for k in dict.fromkeys(kinds):
                if k == "none":
                    continue
                obj, probs = _checked(model, k, line, note=note)
                problems += probs
                if X.keep(k, obj):
                    found.append((k, obj))
                notes.append({"line": line[:60], "kind": k, "by": "model", "problems": probs})
            objs = [o for _, o in found]
            if X.fully_read(objs, line):  # rule 19
                problems = [p for p in problems if p not in X.inventions(problems)]
            problems += X.amount_use_problems(found, line)  # rule 38
            return found, problems + X.line_coverage(objs, line), notes  # rule 10, even for "none"

        free, line_problems, notes = read_kinds()
        left = X.unread_amounts([o for _, o in free], line)
        if left and any(k != "none" for k in kinds):  # rule 21: once more, naming the amounts not read
            again = read_kinds("\n\nThese amounts in the text were not read: " + ", ".join(f"{a:,.2f}" for a in left)
                               + ". Put each one under the field its label names.")
            if (len(X.unread_amounts([o for _, o in again[0]], line)), len(again[1])) < (len(left), len(line_problems)):
                free, line_problems, notes = again
        if line_problems and kinds:  # rule 37: a plainly labeled line the model could not read
            code = X.code_reading(line)
            if code and X.agrees(code, free):
                free, line_problems = [code], []
                notes.append({"line": line[:60], "kind": code[0], "by": "code", "problems": []})
        got += free
        log += notes
        unread += [X.unreadable(f"{p}: {line}") for p in line_problems]
        pieces += got
    facts = X.merge(pieces)
    if unread:
        facts.setdefault("unsupported_documents", []).extend(unread)
    res = compute(copy.deepcopy(facts))
    turns = 1
    return res.get("lines", {}), {"turns": turns, "pieces": log, "facts": facts, "errors": res.get("errors"), "outcome": res["outcome"]}


def _drop_empty(x):
    if isinstance(x, dict):
        return {k: _drop_empty(v) for k, v in x.items() if v not in (None, "", [], {})}
    if isinstance(x, list):
        return [_drop_empty(v) for v in x]
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--variant", required=True, choices=["baseline", "v0", "v1", "v2", "v3", "v4"])
    ap.add_argument("--cases", default=str(ROOT / "evals/tax/cases"))
    ap.add_argument("--only", default="", help="comma-separated case ids")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=str(ROOT / "evals/runs"))
    ap.add_argument("--think", action="store_true", help="let thinking models think (slower)")
    a = ap.parse_args()
    global THINK
    THINK = True if a.think else False
    files = sorted(Path(a.cases).glob("*.json"))
    if a.only:
        keep = set(a.only.split(","))
        files = [p for p in files if p.stem in keep]
    if a.limit:
        files = files[: a.limit]
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    tag = re.sub(r"[^A-Za-z0-9.-]+", "_", a.model)
    path = out_dir / f"{tag}__{a.variant}{'-think' if a.think else ''}.jsonl"
    done = set()
    if path.exists():
        done = {json.loads(l)["id"] for l in path.read_text().splitlines() if l.strip()}
    with path.open("a") as fh:
        for p in files:
            case = json.loads(p.read_text())
            if case["id"] in done:
                continue
            t0 = time.time()
            try:
                if a.variant == "baseline":
                    lines, info = run_baseline(a.model, case)
                elif a.variant == "v2":
                    lines, info = run_v2(a.model, case)
                elif a.variant == "v3":
                    lines, info = run_v3(a.model, case)
                elif a.variant == "v4":
                    lines, info = run_tools(a.model, case, guided=True, shipped=True)
                else:
                    lines, info = run_tools(a.model, case, guided=a.variant == "v1")
            except (urllib.error.URLError, ConnectionError) as e:  # server down: no record, so a resume retries
                print(f"{case['id']}: model server unreachable ({type(e).__name__}: {e}); stopping", file=sys.stderr)
                sys.exit(3)
            except Exception as e:  # a crashed or timed-out call: judged as an error, apart from the model results
                lines, info = {}, {"exception": f"{type(e).__name__}: {e}"}
            s = score(lines, case)
            rec = {"id": case["id"], "model": a.model, "variant": a.variant, "seconds": round(time.time() - t0, 1), **s, "info": info}
            fh.write(json.dumps(rec, default=str) + "\n")
            fh.flush()
            print(f"{case['id']:40s} {'PASS' if s['pass'] else 'fail'} {s['right']}/{s['total']} {rec['seconds']}s", flush=True)


if __name__ == "__main__":
    main()
