"""The Hermes plugin registers every tool and skill; no tool anywhere can file, pay or send."""

import json
import re

from assist import hermes_plugin
from assist.core.registry import all_tools
from assist.finance.taxes import facts as F


class FakeCtx:
    def __init__(self):
        self.tools, self.skills = {}, {}

    def register_tool(self, name, toolset, schema, handler, description=""):
        assert schema["name"] == name and schema["parameters"]["type"] == "object"
        self.tools[name] = handler

    def register_skill(self, name, path, description=""):
        assert ":" not in name and path.exists()
        self.skills[name] = description


def test_plugin_registers_tools_and_skills():
    ctx = FakeCtx()
    hermes_plugin.register(ctx)
    assert "tax_compute" in ctx.tools and "taxes" in ctx.skills
    assert len(ctx.tools) == len(all_tools())


def test_plugin_sessions_are_separate_and_results_are_json():
    ctx = FakeCtx()
    hermes_plugin.register(ctx)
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
