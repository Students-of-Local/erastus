"""SPEC-careers.md section 4, cases 1 to 23. Every person, resume and posting here is invented."""

import os
import re
import stat
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from pathlib import Path

import pytest

from erastus.careers import engine as E
from erastus.careers.data import load
from erastus.careers.export import export
from erastus.careers.tools import TOOLS
from erastus.core.registry import by_name

FIX = Path(__file__).parent / "fixtures" / "careers"
TODAY = date(2026, 11, 27)
POSTING = (FIX / "posting_warehouse.txt").read_text()
MARIA = (FIX / "resume_maria.txt").read_text()
MESSY = (FIX / "resume_messy.txt").read_text(encoding="utf-8")
LETTER = (FIX / "letter_good.txt").read_text()
TOOL = by_name(TOOLS)
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def levels(out):
    return [f["level"] for f in out["flags"]]


def test_case1_warehouse_keywords():
    k = E.keywords(POSTING)
    assert [s["kind"] for s in k["sections"]] == ["general", "about", "required", "preferred", "responsibilities"]
    assert set(k["required"]) == {"forklift certification", "high school diploma or ged", "lift", "warehouse"}
    assert set(k["preferred"]) == {"bilingual", "excel", "spanish"}
    assert k["years"] == [{"years_min": 1, "years_max": None, "level": "required", "text": "1+ years of warehouse experience"}]
    assert k["degrees"] == [{"ask": "high school diploma or ged", "level": "required", "or_equivalent": False}]
    assert k["licenses"] == [{"ask": "forklift certification", "level": "required", "or_equivalent": False}]
    assert k["keywords"][0] == {"term": "warehouse", "level": "required", "kind": "term", "count": 2, "score": 8}
    assert k["keywords"][1]["term"] == "forklift certification"
    mentioned = {t["term"] for t in k["keywords"] if t["level"] == "mentioned"}
    assert mentioned == {"inventory", "rf scanner"}
    assert k["flags"] == []


def test_case2_synonyms():
    k = E.keywords("Requirements:\n- JS\n- MS Excel\n- RN license")
    assert set(k["required"]) == {"excel", "javascript", "registered nurse"}
    assert E.match("Skills\nJavaScript, Microsoft Excel, Registered Nurse", "Requirements:\n- JS\n- MS Excel\n- RN license")["required"]["coverage_percent"] == 100


def test_case3_plurals_and_case():
    out = E.match("Skills\n- pallet jack", "Requirements:\n- Pallet Jacks")
    assert out["required"] == {"total": 1, "coverage_percent": 100, "matched": ["pallet jack"], "missing": []}


def test_case4_match_maria():
    out = E.match(MARIA, POSTING)
    assert out["required"]["matched"] == ["warehouse", "forklift certification", "high school diploma or ged"]
    assert out["required"]["missing"] == ["lift"]
    assert out["required"]["coverage_percent"] == 75
    assert out["preferred"]["matched"] == ["excel"]
    assert out["preferred"]["missing"] == ["bilingual", "spanish"]
    assert out["preferred"]["coverage_percent"] == 33
    assert out["missing_rule"] == ("Add a missing keyword only if it is true for you. "
                                   "Never invent experience, degrees, dates, titles or numbers.")


def test_case5_no_headings_all_required():
    k = E.keywords("We need a CDL driver with a clean record.")
    assert k["required"] == ["cdl"] and k["preferred"] == []
    assert k["flags"][0]["level"] == "info" and "No requirements section" in k["flags"][0]["message"]


def test_case6_years_asks():
    k = E.keywords("Requirements:\n- 2-3 years of retail\n- at least five years driving\n- 3+ yrs cooking\n- must be 18 years of age")
    assert [(y["years_min"], y["years_max"]) for y in k["years"]] == [(2, 3), (5, None), (3, None)]


def test_case6_en_dash_range_and_word_number():
    k = E.keywords("Requirements:\n- 2\u20133 years in a kitchen\n- two (2) years of driving")
    assert [(y["years_min"], y["years_max"]) for y in k["years"]] == [(2, 3), (2, None)]


def test_case7_ats_maria():
    a = E.ats_check(MARIA, TODAY)
    assert a["headings"] == {"found": ["contact", "summary", "experience", "education", "skills"], "missing": []}
    assert a["contact"] == {"email_found": True, "phone_found": True}
    assert a["dates"] == {"ranges": 3, "styles": ["month name"]}
    assert a["gaps"] == [{"months": 10, "after": "Apr 2022", "before": "Mar 2023"}]
    assert a["years_experience"] == 8
    assert a["length"]["target_pages"] == 1 and a["length"]["pages_estimate"] == 1
    assert a["bullets"]["count"] == 6
    assert a["bullets"]["action_verb_percent"] == 83
    assert a["bullets"]["number_percent"] == 50
    assert a["bullets"]["without_verb"] == ["Friendly with customers"]
    assert a["first_person"] == 0
    assert a["characters"] == []
    assert a["spaced_lines"] == 3
    assert "review" not in levels(a)
    gap = [f for f in a["flags"] if f["message"].startswith("Gap of 10 months")][0]
    assert gap["level"] == "info" and "truthful" in gap["message"] and "special-tips" in gap["cite"]
    assert any("tab stop" in f["message"] for f in a["flags"])
    assert a["checklist"] and "careeronestop.org" in a["checklist_cite"]


def test_case8_ats_messy():
    a = E.ats_check(MESSY, TODAY)
    assert a["headings"]["missing"] == ["summary", "education"]
    assert a["contact"] == {"email_found": True, "phone_found": False}
    msgs = {f["level"]: [] for f in a["flags"]}
    for f in a["flags"]:
        msgs[f["level"]].append(f["message"])
    assert any("No Education heading" in m for m in msgs["review"])
    assert any("No Summary heading" in m for m in msgs["info"])
    assert any("ends before it starts" in m for m in msgs["review"])
    assert any("more than one style" in m for m in msgs["info"])
    assert any("abbreviated" in m for m in msgs["info"])
    assert a["first_person"] == 3
    assert [c["code"] for c in a["characters"]] == ["U+0009", "U+2713", "U+F0B7"]
    assert [c["name"] for c in a["characters"]] == ["TAB", "CHECK MARK", "PRIVATE USE"]
    assert any(m.startswith("Characters that often break") for m in msgs["review"])


def _long(words, heading="Experience"):
    return f"Pat Example\npat@example.com\n{heading}\n" + " ".join(["word"] * (words - 4)) + "\n"


def test_case9_federal_two_pages():
    a = E.ats_check(_long(1100), TODAY, federal=True)
    assert a["length"] == {**a["length"], "words": 1100, "pages_estimate": 3, "target_pages": 2}
    f = [f for f in a["flags"] if "two pages or less" in f["message"]][0]
    assert f["level"] == "review" and "opm.gov" in f["cite"]


def test_case10_long_history_two_pages():
    a = E.ats_check(_long(900), TODAY, years_experience=12)
    assert a["length"]["target_pages"] == 2 and a["length"]["pages_estimate"] == 2
    assert not any(f["message"].startswith("About ") for f in a["flags"])
    short = E.ats_check(_long(900), TODAY, years_experience=4)
    f = [f for f in short["flags"] if f["message"].startswith("About 2 pages")][0]
    assert f["level"] == "review" and f["cite"].startswith("rule of thumb")


def test_case11_bullet_plain():
    b = E.bullet("Trained", "6 new cashiers on the register", "cutting checkout errors")
    assert b["bullet"] == "Trained 6 new cashiers on the register, cutting checkout errors."
    assert b["starts_with_action_verb"] and b["has_number"] and b["ask"] is None


def test_case12_bullet_refuses_placeholder():
    b = E.bullet("Cut", "register errors", "cutting errors by X%")
    assert "error" in b and "real figure" in b["error"]


def test_case13_bullet_number_slot():
    b = E.bullet("trained", "new cashiers", "cutting errors by {number}", "40%")
    assert b["bullet"] == "Trained new cashiers, cutting errors by 40%."
    assert b["has_number"] is True
    assert E.bullet("Stocked", "shelves", "every morning", "200 items")["bullet"] == "Stocked shelves, every morning (200 items)."
    assert "error" in E.bullet("Stocked", "shelves", "by {number}")


def test_case14_bullet_without_number_adds_none():
    b = E.bullet("Kept", "the receiving area clean", "so trucks unloaded on time")
    assert b["bullet"] == "Kept the receiving area clean, so trucks unloaded on time."
    assert not re.search(r"\d", b["bullet"])
    assert b["has_number"] is False and "back it up" in b["ask"]


def test_case15_bullet_number_needs_digits():
    assert "digits" in E.bullet("Served", "customers", None, "about forty")["error"]


def test_case16_outlines():
    fed = E.outline("federal")
    assert any("Two pages or less" in n for n in fed["notes"])
    assert any("usajobs.gov" in n for n in fed["notes"])
    assert any("opm.gov" in c for c in fed["cite"])
    combo = E.outline("combination")["use_for"]
    for words in ("Career changers", "gaps", "justice-involved"):
        assert words in combo
    assert E.outline("chronological")["sections"][0].startswith("Contact information")
    assert E.outline("functional") == {"error": "kind must be one of ['chronological', 'combination', 'federal']."}


def test_case17_good_letter():
    c = E.cover_letter_check(LETTER, POSTING, "Lakeshore Foods", "Warehouse Associate", MARIA)
    assert c["paragraphs"] == 3 and c["words"] == 200
    assert c["company_named"] and c["role_named"]
    assert c["keywords"] == {"checked": ["warehouse", "forklift certification", "high school diploma or ged"],
                             "in_letter": ["warehouse", "forklift certification", "high school diploma or ged"], "missing": []}
    assert c["flags"] == []


def test_case18_bad_letter():
    para = " ".join(["Steady"] * 60)
    letter = f"To Whom It May Concern:\n\n{para}\n\n{para}\n\nSincerely,\nPat"
    c = E.cover_letter_check(letter, POSTING, "Lakeshore Foods", "Warehouse Associate", MARIA)
    assert c["paragraphs"] == 2
    review = [f["message"] for f in c["flags"] if f["level"] == "review"]
    assert any(m.startswith("Generic greeting") for m in review)
    assert any(m.startswith("2 paragraphs") for m in review)
    assert any(m.startswith(f"{c['words']} words") for m in review)
    assert not c["company_named"] and not c["role_named"]
    hm = E.cover_letter_check(LETTER.replace("Dear Ms. Rivera,", "Dear Hiring Manager,"), POSTING, "Lakeshore Foods", "Warehouse Associate", MARIA)
    assert levels(hm) == ["info"]


MD = """# Maria Example
Erie, PA | maria.example@example.com


## Experience
- **Picked** 120 orders a shift & packed them
| Tool | Years |
|---|---|
| Excel | 4 |
"""


def test_case19_export(tmp_path):
    out = export(MD, "resume-maria", home=tmp_path)
    assert out["ok"] and out["headings"] == 2
    txt, docx = Path(out["txt"]), Path(out["docx"])
    assert txt == tmp_path / "careers" / "resume-maria.txt"
    assert txt.read_text() == ("Maria Example\nErie, PA | maria.example@example.com\n\nExperience\n"
                               "- Picked 120 orders a shift & packed them\nTool | Years\nExcel | 4\n")
    for f in (txt, docx):
        assert stat.S_IMODE(os.stat(f).st_mode) == 0o600
    with zipfile.ZipFile(docx) as z:
        assert sorted(z.namelist()) == ["[Content_Types].xml", "_rels/.rels", "word/document.xml"]
        xml = z.read("word/document.xml").decode()
    assert "w:tbl" not in xml
    body = ET.fromstring(xml).find(f"{W}body")
    paras = body.findall(f"{W}p")
    texts = ["".join(t.text or "" for t in p.iter(f"{W}t")) for p in paras]
    assert texts == ["Maria Example", "Erie, PA | maria.example@example.com", "", "Experience",
                     "\u2022 Picked 120 orders a shift & packed them", "Tool | Years", "Excel | 4"]
    assert paras[0].find(f".//{W}b") is not None and paras[3].find(f".//{W}b") is not None
    assert paras[4].find(f".//{W}b") is None
    assert out["flags"][0]["message"].startswith("A table")
    again = export(MD, str(tmp_path / "copy.docx"))
    assert Path(again["docx"]).read_bytes() == docx.read_bytes()


def test_case20_export_no_overwrite(tmp_path):
    assert export(MD, "r", home=tmp_path)["ok"]
    err = export(MD, "r.txt", home=tmp_path)
    assert "overwrite" in err["error"]
    assert export(MD, "r", overwrite=True, home=tmp_path)["ok"]


def test_case20_tool_uses_erastus_home(tmp_path, monkeypatch):
    monkeypatch.setenv("ERASTUS_HOME", str(tmp_path))
    out = TOOL["career_export"].call({"resume_markdown": MD, "path": "jobs/resume"}, {})
    assert out["docx"] == str(tmp_path / "careers" / "jobs" / "resume.docx")


def test_case21_every_guidance_entry_cited():
    g = load("guidance")
    entries = [(k, v) for k, v in g.items() if k not in ("meta", "sources", "outlines")]
    entries += [(f"outlines.{k}", v) for k, v in g["outlines"].items()]
    for name, entry in entries:
        assert entry.get("rule_of_thumb") is True or entry.get("src") in g["sources"], name
        if "src" in entry:
            assert entry.get("at"), name
    for s in g["sources"].values():
        assert s["title"] and s["url"].startswith("https://")
    assert g["gaps"]["advice_src"] in g["sources"] and g["outlines"]["federal"]["also_src"] in g["sources"]
    skills = load("skills")
    assert skills["meta"]["curated"] is True and skills["meta"]["src"] in skills["sources"]
    for canonical in skills["synonyms"]:
        assert any(canonical in terms for terms in skills["terms"].values()), canonical


def test_case22_tool_names_and_safety():
    banned = re.compile(r"apply|submit|send|upload|e-?mail|sign in", re.I)
    for t in TOOLS:
        assert t.name.startswith("career_")
        assert len(t.description.split()) < 15, t.name
        assert not banned.search(t.name) and not banned.search(t.description), t.name
        t.schema()


def test_case23_bad_input_returns_error():
    s = {}
    assert "error" in TOOL["career_keywords"].call({"job_posting": ""}, s)
    assert "error" in TOOL["career_keywords"].call({"job_posting": "   "}, s)
    assert "error" in TOOL["career_resume_outline"].call({"kind": "functional"}, s)
    assert "error" in TOOL["career_bullet"].call({"action": 5, "what": "shelves"}, s)
    assert "error" in TOOL["career_ats_check"].call({"resume_text": MARIA, "years_experience": -1}, s)
    assert "error" in TOOL["career_match"].call({"resume_text": MARIA, "job_posting": POSTING, "extra": 1}, s)
    assert "error" in E.cover_letter_check("", POSTING, "A", "B")


def test_session_resume_reused_by_cover_letter_check():
    s = {}
    TOOL["career_match"].call({"resume_text": MARIA, "job_posting": POSTING}, s)
    assert s["careers"]["resume_text"] == MARIA
    c = TOOL["career_cover_letter_check"].call({"letter_text": LETTER, "job_posting": POSTING,
                                                "company": "Lakeshore Foods", "role": "Warehouse Associate"}, s)
    assert c["keywords"]["missing"] == [] and c["flags"] == []


def test_interview_lists_fixed_questions():
    out = TOOL["career_interview"].call({}, {})
    assert len(out["ask_each"]) == 9 and "Never fill in" in out["rule"]


def test_no_long_dashes_in_careers_files():
    root = Path(__file__).parent.parent
    files = [*sorted((root / "src/erastus/careers").rglob("*.*")), root / "docs/SPEC-careers.md", Path(__file__),
             *sorted(FIX.glob("*"))]
    for f in files:
        if f.suffix in (".py", ".toml", ".md", ".txt"):
            text = f.read_text(encoding="utf-8")
            assert "\u2013" not in text and "\u2014" not in text, f
