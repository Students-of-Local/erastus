"""Career tools for a model: measure a resume and cover letter, never write facts.

The model drafts from the person's own answers to career_interview; these tools extract
keywords, measure coverage, lint for applicant tracking systems, build honest bullets and
export files. No tool applies for a job, uploads a resume or contacts an employer (SPEC rule 24).
"""

from __future__ import annotations

from datetime import date

from erastus.core.registry import Tool, boolean, integer, text

from . import engine
from .data import load
from .export import export

INTERVIEW = load("guidance")["interview"]


def _state(session: dict) -> dict:
    return session.setdefault("careers", {})


def interview(args: dict, session: dict) -> dict:
    return {"ask_each": INTERVIEW["questions"], "rule": INTERVIEW["rule"]}


def do_keywords(args: dict, session: dict) -> dict:
    out = engine.keywords(args["job_posting"])
    if "error" not in out:
        _state(session)["job_posting"] = args["job_posting"]
        out["next"] = "Draft the resume from the person's real history, then call career_match."
    return out


def do_match(args: dict, session: dict) -> dict:
    out = engine.match(args["resume_text"], args["job_posting"])
    if "error" not in out:
        _state(session).update(resume_text=args["resume_text"], job_posting=args["job_posting"])
        out["say"] = "Show coverage and the missing list. " + out["missing_rule"]
    return out


def do_ats(args: dict, session: dict) -> dict:
    out = engine.ats_check(args["resume_text"], date.today(), bool(args.get("federal")), args.get("years_experience"))
    if "error" not in out:
        _state(session)["resume_text"] = args["resume_text"]
        out["say"] = "Show every flag. Rules of thumb are labeled; the person decides."
    return out


def do_bullet(args: dict, session: dict) -> dict:
    return engine.bullet(args["action"], args["what"], args.get("result"), args.get("number"))


def do_outline(args: dict, session: dict) -> dict:
    return engine.outline(args["kind"])


def do_cover(args: dict, session: dict) -> dict:
    resume = args.get("resume_text") or _state(session).get("resume_text")
    return engine.cover_letter_check(args["letter_text"], args["job_posting"], args["company"], args["role"], resume)


def do_export(args: dict, session: dict) -> dict:
    return export(args["resume_markdown"], args["path"], bool(args.get("overwrite")))


TOOLS = [
    Tool("career_interview", "List the questions to ask before writing a resume.", {}, interview, "erastus-careers"),
    Tool("career_keywords", "Extract ranked keywords, years and license asks from a job posting.", {
        "job_posting": text("the full job posting text"),
    }, do_keywords, "erastus-careers", ["job_posting"]),
    Tool("career_match", "Measure how many posting keywords a resume covers.", {
        "resume_text": text("resume as plain text"), "job_posting": text("the full job posting text"),
    }, do_match, "erastus-careers", ["resume_text", "job_posting"]),
    Tool("career_ats_check", "Check a resume for applicant tracking system problems.", {
        "resume_text": text("resume as plain text"), "federal": boolean("federal job on USAJOBS"),
        "years_experience": integer("years of work experience, if known"),
    }, do_ats, "erastus-careers", ["resume_text"]),
    Tool("career_bullet", "Build one resume bullet from the person's own words.", {
        "action": text("action verb, e.g. Trained"), "what": text("what you did"),
        "result": text("what changed; may contain {number}"), "number": text("a real number the person gave, e.g. 40%"),
    }, do_bullet, "erastus-careers", ["action", "what"]),
    Tool("career_resume_outline", "Show the sections for a resume type.", {
        "kind": text("resume type", ["chronological", "combination", "federal"]),
    }, do_outline, "erastus-careers", ["kind"]),
    Tool("career_cover_letter_check", "Check a cover letter's length, greeting, company, role and keywords.", {
        "letter_text": text("cover letter text"), "job_posting": text("the full job posting text"),
        "company": text("company name"), "role": text("job title"), "resume_text": text("resume as plain text"),
    }, do_cover, "erastus-careers", ["letter_text", "job_posting", "company", "role"]),
    Tool("career_export", "Save the resume as .txt and .docx files.", {
        "resume_markdown": text("finished resume in Markdown"), "path": text("file name, e.g. resume-jane-doe"),
        "overwrite": boolean("replace existing files"),
    }, do_export, "erastus-careers", ["resume_markdown", "path"]),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
