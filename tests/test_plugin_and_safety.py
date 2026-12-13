"""The Hermes plugin registers every tool and skill; no tool anywhere can file, pay or send."""

import json
import re

from erastus import hermes_plugin
from erastus.core.registry import all_tools
from erastus.finance.taxes import facts as F


class FakeCtx:
    def __init__(self):
        self.tools, self.skills = {}, {}

    def register_tool(self, name, toolset, schema, handler, description=""):
        assert schema["name"] == name and schema["parameters"]["type"] == "object"
        self.tools[name] = handler

    def register_skill(self, name, path, description=""):
        assert ":" not in name and path.exists()
        self.skills[name] = description

    def register_hook(self, name, callback):
        self.hooks = {**getattr(self, "hooks", {}), name: callback}


def test_plugin_registers_tools_and_skills():
    ctx = FakeCtx()
    hermes_plugin.register(ctx)
    assert "tax_compute" in ctx.tools and "taxes" in ctx.skills and "law" in ctx.skills
    assert len(ctx.tools) == len(all_tools())


def test_plugin_sessions_are_separate_and_results_are_json():
    ctx = FakeCtx()
    hermes_plugin.register(ctx)
    ctx.hooks["pre_llm_call"](task_id="a", user_message="Single, born 1990-01-01. W-2 from Acme: box 1 wages 20,000.00.")
    a = json.loads(ctx.tools["tax_start"]({"filing_status": "single", "taxpayer_dob": "1990-01-01", "text": "Single, born 1990-01-01."}, task_id="a"))
    assert a["ok"]
    ctx.tools["tax_read_document"]({"text": "W-2 from Acme: box 1 wages 20,000.00."}, task_id="a")
    b = json.loads(ctx.tools["tax_show_facts"]({}, task_id="b"))
    assert b["facts"]["filing_status"] is None
    out = json.loads(ctx.tools["tax_compute"]({}, task_id="a"))
    assert out["key_lines"]["f1040.11a"] == 20000
    assert "PREPARED ONLY" in out["status"]


FORBIDDEN = re.compile(r"(^|_)(file|efile|submit|transmit|send|pay|payment|transfer|wire|login|signin|password|trade|buy|sell)(_|$)")


def test_no_tool_can_act_outside():
    names = [t.name for t in all_tools()]
    assert names, "no tools loaded"
    bad = [n for n in names if FORBIDDEN.search(n)]
    assert not bad, bad


def test_tool_names_unique_and_prefixed():
    names = [t.name for t in all_tools()]
    assert len(names) == len(set(names))
    prefixes = ("tax_", "budget_", "goal_", "debt_", "card_", "save_", "give_", "gift_", "income_", "career_", "loan_", "aid_")
    assert all(n.startswith(prefixes) for n in names), [n for n in names if not n.startswith(prefixes)]


def test_facts_schema_holds_no_identifiers():
    def keys(spec):
        if isinstance(spec, dict):
            for k, v in spec.items():
                yield k
                yield from keys(v)
        elif isinstance(spec, list):
            yield from keys(spec[0])
    for k in keys(F.TOP):
        assert k in ("ssn_valid",) or not re.search(r"ssn|tin|account_number|routing|password", k), k


def test_hermes_text_must_be_the_persons_words_rule_40():
    ctx = FakeCtx()
    hermes_plugin.register(ctx)
    start = {"filing_status": "single", "taxpayer_dob": "1956-03-03", "text": "Single, born March 3, 1956."}
    assert "error" in json.loads(ctx.tools["tax_start"](start, task_id="none"))  # no captured words: fails closed
    said = "Single, born March 3, 1956.\nW-2 from Erie Golf Club (mine): box 1 wages 12,000.00."
    ctx.hooks["pre_llm_call"](session_id="s1", task_id="t1", user_message=said)
    assert json.loads(ctx.tools["tax_start"]({**start, "text": "single,   BORN March 3, 1956."}, session_id="s1", task_id="t1"))["ok"]
    made_up = {"gross_receipts": 12000, "text": "Erie Golf Club self-employment: gross receipts 12,000 from W-2 box1 wages."}
    out = json.loads(ctx.tools["tax_add_business"](made_up, session_id="s1", task_id="t1"))
    assert "not in what the person wrote" in out["error"]
    facts = json.loads(ctx.tools["tax_show_facts"]({}, session_id="s1", task_id="t1"))["facts"]
    assert not facts.get("businesses")
    assert json.loads(ctx.tools["tax_read_document"]({"text": "W-2 from Erie Golf Club (mine): box 1 wages 12,000.00."}, task_id="t1"))["ok"]
