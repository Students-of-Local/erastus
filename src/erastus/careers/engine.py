"""Careers engine: the measurable parts of a resume and cover letter.

Pure functions, no I/O beyond the cached data files. The model writes the prose; these count,
match, parse dates and lint, the same way every time (SPEC-careers.md rules 5 to 22). Nothing
here invents a fact about the person.
"""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import date
from decimal import Decimal

from erastus.core.money import whole

from .data import cite, load

SKILLS = load("skills")
WORDS = load("words")
GUIDE = load("guidance")
HONESTY = GUIDE["honesty"]["rule"]

LEVEL_RANK = {"required": 3, "preferred": 2, "mentioned": 1}
SECTION_LEVEL = {"required": "required", "preferred": "preferred"}
POSTING_KINDS = ("preferred", "required", "responsibilities", "about")
RESUME_KINDS = ("contact", "summary", "experience", "education", "skills", "other")

BULLET = re.compile(r"^\s*(?:[-*+\u2022\u25cf\u25cb\u25e6\u25aa\u25a0\u00b7\u2023\u2043]|\d{1,2}[.)])\s+")
TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.]*[a-z0-9+#]|[a-z0-9]")
CHUNK = re.compile(r"[,;:()!?\[\]{}\"|/\\]|\.(?=\s|$)|\s-\s")
DASHES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"), "-")
QUOTES = {ord("\u2018"): "'", ord("\u2019"): "'", ord("\u201c"): '"', ord("\u201d"): '"'}


def normalize(s: str) -> str:
    """NFKC, dashes to '-', curly quotes to straight, lowercase (rule 5)."""
    return unicodedata.normalize("NFKC", s).translate(DASHES).translate(QUOTES).lower()


def singular(t: str) -> str:
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 4 and t.endswith(("sses", "shes", "ches", "xes")):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")):
        return t[:-1]
    return t


def chunks(line: str) -> list[str]:
    return [c for c in CHUNK.split(line) if c.strip()]


def tokens(chunk: str) -> list[str]:
    c = chunk.replace("'", "").replace("-", " ")
    return [singular(t) for t in TOKEN.findall(c)]


def key(phrase: str) -> str:
    return " ".join(tokens(normalize(phrase)))


STOP = frozenset(w2 for w in WORDS["stopwords"]["english"] + WORDS["stopwords"]["posting"]
                 for w2 in (w.replace("'", ""), singular(w.replace("'", ""))))


def _vocab() -> tuple[dict[str, tuple[str, str]], int]:
    index: dict[str, tuple[str, str]] = {}
    for category, terms in SKILLS["terms"].items():
        for term in terms:
            index[key(term)] = (term, category)
    for term, variants in SKILLS["synonyms"].items():
        category = index[key(term)][1]
        for v in variants:
            index[key(v)] = (term, category)
    return index, max(len(k.split()) for k in index)


VOCAB, VOCAB_MAX = _vocab()


def scan(toks: list[str]) -> list[tuple[str, str]]:
    """Longest-first vocabulary scan: ('v', canonical) or ('t', token) (rule 6)."""
    out, i = [], 0
    while i < len(toks):
        for n in range(min(VOCAB_MAX, len(toks) - i), 0, -1):
            hit = VOCAB.get(" ".join(toks[i:i + n]))
            if hit:
                out.append(("v", hit[0]))
                i += n
                break
        else:
            out.append(("t", toks[i]))
            i += 1
    return out


def _word(t: str) -> bool:
    return len(t) > 1 and any(ch.isalpha() for ch in t) and t not in STOP


def runs(scanned: list[tuple[str, str]]) -> list[list[str]]:
    out, cur = [], []
    for kind, val in scanned:
        if kind == "t" and _word(val):
            cur.append(val)
            continue
        if cur:
            out.append(cur)
        cur = []
    if cur:
        out.append(cur)
    return out


def _phrase_in(phrase: str, text: str) -> bool:
    return re.search(rf"(?<![a-z0-9']){re.escape(phrase)}(?![a-z0-9'])", text) is not None


def _cue(text: str) -> str | None:
    p = any(_phrase_in(c, text) for c in WORDS["cues"]["preferred"])
    r = any(_phrase_in(c, text) for c in WORDS["cues"]["required"])
    if p and not r:
        return "preferred"
    if r and not p:
        return "required"
    return None


def flag(level: str, message: str, table: str | None = None) -> dict:
    return {"level": level, "message": message, "cite": cite(table) if table else "rule of thumb"}


# ---------------------------------------------------------------- job posting keywords


def posting_heading(line: str) -> str | None:
    """The section kind a posting line starts, or None (rule 8)."""
    raw = line.strip()
    if not raw or BULLET.match(raw):
        return None
    t = re.sub(r"^[#*_\s]+|[*_\s]+$", "", normalize(raw))
    colon = t.endswith(":")
    t = t.rstrip(":").strip()
    words = t.split()
    if not words:
        return None
    if colon or raw.startswith("#"):
        if len(words) > 6:
            return None
    elif len(words) > 4 or re.search(r"\d", t) or raw.endswith("."):
        return None
    for kind in POSTING_KINDS:
        if any(_phrase_in(p, t) for p in WORDS["posting_headings"][kind]):
            return kind
    return None


NUMWORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten".split())}
_N = r"(\d{1,2}|" + "|".join(NUMWORDS) + r")"
YEARS = re.compile(
    rf"(?<![a-z0-9])(?:(?:at least|minimum of|minimum|min\.?)\s+)?{_N}(?:\s*(?:-|to)\s*{_N})?"
    r"\s*(?:\+|plus)?\s*(?:or more\s+)?(?:years?|yrs?)\b(?!\s*(?:old|of age))")


def _num(s: str | None) -> int | None:
    return None if s is None else NUMWORDS.get(s, None) if not s.isdigit() else int(s)


def _posting_lines(posting: str) -> tuple[list[tuple[str, str]], list[dict]]:
    lines, sections, section = [], [], "general"
    for raw in posting.splitlines():
        if not raw.strip():
            continue
        kind = posting_heading(raw)
        if kind:
            section = kind
            sections.append({"kind": kind, "heading": raw.strip().strip("#*_ :")})
            continue
        if not sections:
            sections.append({"kind": "general", "heading": None})
        lines.append((section, raw))
    return lines, sections


def keywords(posting: str) -> dict:
    """Ranked keywords with levels, years asks, degree and license asks (rules 7 to 12)."""
    if not isinstance(posting, str) or not posting.strip():
        return {"error": "job_posting must be the posting text (paste the whole posting)."}
    weights = GUIDE["keywords"]["weights"]
    lines, sections = _posting_lines(posting)
    terms: dict[str, dict] = {}
    years: list[dict] = []

    def add(term: str, kind: str, section: str, level: str, whole_run: bool, equiv: bool):
        t = terms.setdefault(term, {"term": term, "kind": kind, "count": 0, "score": 0,
                                    "level": "mentioned", "keep": kind != "term", "equivalent": False})
        t["count"] += 1
        t["score"] += weights[section]
        if LEVEL_RANK[level] > LEVEL_RANK[t["level"]]:
            t["level"] = level
        if whole_run and level != "mentioned":
            t["keep"] = True
        t["equivalent"] |= equiv

    for section, raw in lines:
        line = normalize(raw)
        line_cue = _cue(line)
        base = SECTION_LEVEL.get(section, "mentioned")
        equiv = "equivalent" in line
        for m in YEARS.finditer(re.sub(r"\(\d{1,2}\)", "", line)):
            a, b = _num(m.group(1)), _num(m.group(2))
            ask = {"years_min": a, "years_max": b, "level": line_cue or base, "text": raw.strip(" -*\t")}
            if a is not None and ask not in years:
                years.append(ask)
        for chunk in chunks(line):
            level = _cue(chunk) or line_cue or base
            scanned = scan(tokens(chunk))
            for kind, val in scanned:
                if kind == "v":
                    add(val, VOCAB[key(val)][1], section, level, True, equiv)
            for run in runs(scanned):
                for n in range(1, 4):
                    for i in range(len(run) - n + 1):
                        add(" ".join(run[i:i + n]), "term", section, level, n == len(run), equiv)

    kept = {k: t for k, t in terms.items() if t["keep"] or t["count"] >= 2}
    free = [t for t in kept.values() if t["kind"] == "term"]
    for t in free:
        if any(u is not t and u["count"] == t["count"] and f" {t['term']} " in f" {u['term']} " for u in free):
            del kept[t["term"]]
    flags = []
    if kept and not any(t["level"] in ("required", "preferred") for t in kept.values()):
        for t in kept.values():
            t["level"] = "required"
        flags.append(flag("info", "No requirements section found, so every keyword is treated as required. "
                                  "Ask the person which ones the employer must have.", "keywords_source"))
    ranked = sorted(kept.values(), key=lambda t: (-t["score"], t["kind"] == "term", t["term"]))
    ranked = ranked[:GUIDE["keywords"]["max_keywords"]]
    out = [{k: t[k] for k in ("term", "level", "kind", "count", "score")} for t in ranked]

    def asks(cats):
        return [{"ask": t["term"], "level": t["level"], "or_equivalent": t["equivalent"]}
                for t in ranked if t["kind"] in cats]

    return {
        "keywords": out,
        "required": [t["term"] for t in out if t["level"] == "required"],
        "preferred": [t["term"] for t in out if t["level"] == "preferred"],
        "years": years,
        "degrees": asks(("education",)),
        "licenses": asks(("certification", "license")),
        "sections": sections,
        "flags": flags,
        "weights": "rule of thumb",
    }


# ---------------------------------------------------------------- resume match


def resume_index(resume: str) -> tuple[set[str], set[str]]:
    """Vocabulary terms found, and every 1 to 3 word n-gram after stopwords (rule 13)."""
    vocab, grams = set(), set()
    for line in normalize(resume).splitlines():
        for chunk in chunks(line):
            toks = tokens(chunk)
            vocab.update(val for kind, val in scan(toks) if kind == "v")
            words = [t for t in toks if _word(t)]
            for n in range(1, 4):
                grams.update(" ".join(words[i:i + n]) for i in range(len(words) - n + 1))
    return vocab, grams


def _has(term: str, index: tuple[set[str], set[str]]) -> bool:
    return term in index[0] or key(term) in index[1]


def _percent(part: int, total: int) -> int | None:
    return None if total == 0 else whole(Decimal(part * 100) / total)


def match(resume: str, posting: str) -> dict:
    if not isinstance(resume, str) or not resume.strip():
        return {"error": "resume_text must be the resume as plain text."}
    kw = keywords(posting)
    if "error" in kw:
        return kw
    index = resume_index(resume)
    out = {}
    for level in ("required", "preferred"):
        terms = kw[level]
        matched = [t for t in terms if _has(t, index)]
        out[level] = {"total": len(terms), "coverage_percent": _percent(len(matched), len(terms)),
                      "matched": matched, "missing": [t for t in terms if t not in matched]}
    out["missing_rule"] = HONESTY
    out["flags"] = kw["flags"]
    out["years_asked"] = kw["years"]
    return out


# ---------------------------------------------------------------- ATS check

MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_MON = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
_Y = r"(?:19|20)\d{2}"
_MM = r"(?:0?[1-9]|1[0-2])"
_DD = r"(?:0?[1-9]|[12]\d|3[01])"
D_NAME = re.compile(rf"({_MON})\.?,?\s+({_Y})")
D_NUM = re.compile(rf"({_MM})\s*([/.])\s*(?:{_DD}\s*\2\s*)?({_Y})")
D_YEAR = re.compile(rf"({_Y})")
_D = rf"(?:{_MON}\.?,?\s+{_Y}|{_MM}\s*/\s*(?:{_DD}\s*/\s*)?{_Y}|{_MM}\.(?:{_DD}\.)?{_Y}|{_Y})"
RANGE = re.compile(rf"(?<![\w/.])({_D})\s*(?:-|to|through|thru|until)\s*({_D}|present|current|now|today)(?![\w/])")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}(?!\d)")
FIRST_PERSON = re.compile(r"(?<![a-z'])(?:i|me|my|mine|myself|i'm|i've|i'd|i'll)(?![a-z'])")


def parse_date(s: str, end: bool, today: date) -> tuple[int, int, str] | None:
    s = s.strip()
    if s in ("present", "current", "now", "today"):
        return today.year, today.month, "present"
    if m := D_NAME.fullmatch(s):
        return int(m.group(2)), MONTHS[m.group(1)[:3]], "month name"
    if m := D_NUM.fullmatch(s):
        return int(m.group(3)), int(m.group(1)), "numeric"
    if m := D_YEAR.fullmatch(s):
        return int(m.group(1)), 12 if end else 1, "year only"
    return None


def _ym(i: int) -> str:
    y, m = divmod(i, 12)
    return f"{'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[m]} {y}"


def resume_heading(line: str) -> str | None:
    t = re.sub(r"^[#*_=\s]+|[*_=:\s]+$", "", normalize(line)).replace("&", "and")
    t = re.sub(r"\s+", " ", t)
    if not t or len(t.split()) > 5:
        return None
    for kind in RESUME_KINDS:
        if t in WORDS["resume_headings"][kind]:
            return kind
    return None


def _verb_forms() -> frozenset[str]:
    forms = set()
    past = WORDS["verbs"]["past"]
    for b in WORDS["verbs"]["base"]:
        forms.add(b)
        cons_y = b.endswith("y") and b[-2] not in "aeiou"
        forms.add(b[:-1] + "ies" if cons_y else b + "es" if b.endswith(("s", "x", "ch", "sh")) else b + "s")
        forms.add(past.get(b) or (b + "d" if b.endswith("e") else b[:-1] + "ied" if cons_y else b + "ed"))
    return frozenset(forms)


VERBS = _verb_forms()


def is_action_verb(word: str) -> bool:
    return normalize(word).strip(".,;:") in VERBS


def _char_why(ch: str) -> str | None:
    cp = ord(ch)
    if ch == "\t":
        return "tab: often from columns or a table"
    if ch in GUIDE["characters"]["allowed_bullets"]:
        return None
    if 0x2500 <= cp <= 0x259F:
        return "box drawing or block character: table or border lines"
    if 0x25A0 <= cp <= 0x25FF:
        return "shape that is not one of the plain bullets CareerOneStop lists"
    if 0x2190 <= cp <= 0x21FF:
        return "arrow symbol"
    if 0x2600 <= cp <= 0x27BF:
        return "symbol or dingbat (check marks, stars, pointers)"
    if 0x1F000 <= cp <= 0x1FAFF:
        return "emoji"
    if 0xE000 <= cp <= 0xF8FF:
        return "private use character from a symbol font (Wingdings or similar)"
    if cp in (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF):
        return "invisible zero width character"
    if cp == 0xFFFD:
        return "replacement character: text was garbled in a copy"
    if unicodedata.category(ch) == "Cc" and ch not in "\n\r":
        return "control character"
    return None


def characters(text: str) -> list[dict]:
    found: dict[str, dict] = {}
    for ch in text:
        why = _char_why(ch)
        if why:
            code = f"U+{ord(ch):04X}"
            name = unicodedata.name(ch, None) or ("TAB" if ch == "\t" else "PRIVATE USE" if 0xE000 <= ord(ch) <= 0xF8FF else "CONTROL")
            entry = found.setdefault(code, {"code": code, "name": name, "why": why, "count": 0})
            entry["count"] += 1
    return sorted(found.values(), key=lambda e: e["code"])


def spaced_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if re.search(r"\S {%d,}\S" % GUIDE["characters"]["column_spaces"], line))


def ats_check(resume: str, today: date, federal: bool = False, years_experience: int | None = None) -> dict:
    """Plain text lint for applicant tracking systems (rules 14 to 20)."""
    if not isinstance(resume, str) or not resume.strip():
        return {"error": "resume_text must be the resume as plain text."}
    if years_experience is not None and (not isinstance(years_experience, int) or years_experience < 0):
        return {"error": "years_experience must be a whole number of years, 0 or more."}
    flags: list[dict] = []
    raw_lines = resume.splitlines()
    nonblank = [ln for ln in raw_lines if ln.strip()]

    # Headings and contact
    found, section, ranges = [], None, []
    styles, has_experience = set(), False
    bullets: list[str] = []
    for raw in raw_lines:
        kind = resume_heading(raw)
        if kind:
            section = kind
            if kind != "other" and kind not in found:
                found.append(kind)
            has_experience |= kind == "experience"
            continue
        line = normalize(raw)
        for m in RANGE.finditer(line):
            s, e = parse_date(m.group(1), False, today), parse_date(m.group(2), True, today)
            if s and e:
                ranges.append({"section": section, "start": s, "end": e, "text": m.group(0)})
        if BULLET.match(raw):
            bullets.append(BULLET.sub("", raw, count=1).strip())
    head = "\n".join(nonblank[:GUIDE["contact"]["first_lines"]])
    email, phone = bool(EMAIL.search(resume)), bool(PHONE.search(resume))
    if (EMAIL.search(head) or PHONE.search(head)) and "contact" not in found:
        found.insert(0, "contact")
    std = GUIDE["headings"]["standard"]
    missing = [h for h in std if h not in found]
    for h in missing:
        if h == "contact":
            continue
        level = "review" if h in GUIDE["headings"]["required"] else "info"
        word = "is optional but helps" if level == "info" else "is a standard heading"
        flags.append(flag(level, f"No {h.title()} heading found. {h.title()} {word}; use the plain word as the heading.", "headings"))
    if not email and not phone:
        flags.append(flag("review", "No email address or phone number found. Put them at the top, not in a page header.", "contact"))

    # Dates
    for r in ranges:
        styles.update(x[2] for x in (r["start"], r["end"]) if x[2] != "present")
        s = r["start"][0] * 12 + r["start"][1] - 1
        e = r["end"][0] * 12 + r["end"][1] - 1
        r["s"], r["e"] = s, e
        now = today.year * 12 + today.month - 1
        if e < s:
            flags.append(flag("review", f"Date range '{r['text']}' ends before it starts. Check the real dates.", "dates"))
        if s > now:
            flags.append(flag("review", f"Date range '{r['text']}' starts in the future. Check the real dates.", "dates"))
        if e > now and r["end"][2] != "present":
            flags.append(flag("info", f"Date range '{r['text']}' ends in the future. If the job is current, write Present.", "dates"))
    if len(styles) > 1:
        flags.append(flag("info", f"Dates use more than one style ({', '.join(sorted(styles))}). Use one: Month YYYY or MM/DD/YYYY.", "dates"))
    if "year only" in styles:
        flags.append(flag("info", "Some dates give only the year. Add months if you know them.", "dates_year_only"))
    if re.search(r"'\d{2}(?![\d])", normalize(resume)):
        flags.append(flag("info", "A year is abbreviated (like '19). Write the full year.", "dates"))

    use = [r for r in ranges if r["e"] >= r["s"] and (r["section"] == "experience" or not has_experience)]
    use.sort(key=lambda r: (r["s"], r["e"]))
    merged: list[list[int]] = []
    gaps = []
    for r in use:
        if merged and r["s"] <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], r["e"])
            continue
        if merged:
            months = r["s"] - merged[-1][1] - 1
            if months > GUIDE["gaps"]["months"]:
                gaps.append({"months": months, "after": _ym(merged[-1][1]), "before": _ym(r["s"])})
        merged.append([r["s"], r["e"]])
    for g in gaps:
        flags.append({"level": "info", "cite": "rule of thumb; " + cite_gap(),
                      "message": f"Gap of {g['months']} months between {g['after']} and {g['before']}. "
                                 + GUIDE["gaps"]["advice"] + " Never change dates to hide a gap."})
    exp_months = sum(e - s + 1 for s, e in merged)
    years = years_experience if years_experience is not None else exp_months // 12

    # Length
    words = len(resume.split())
    pages = max(1, math.ceil(words / GUIDE["length"]["words_per_page"]))
    if federal:
        target, basis = GUIDE["length_federal"]["max_pages"], cite("length_federal")
    else:
        target = 2 if years >= GUIDE["length"]["experience_years_for_two_pages"] else 1
        basis = "rule of thumb (one page under 10 years of experience, two at 10 or more); " + cite("length_source")
    if pages > target:
        msg = (f"About {pages} pages ({words} words). Federal resumes must be two pages or less; USAJOBS will not accept a longer one."
               if federal else f"About {pages} pages ({words} words). Rule of thumb for {years} years of experience: {target} page{'s' if target > 1 else ''}. Cut older or unrelated detail.")
        flags.append({"level": "review", "message": msg, "cite": basis})
    if words < GUIDE["length_short"]["min_words"]:
        flags.append(flag("info", f"Only {words} words. Add real tasks and results from the person's history.", None))

    # Bullets
    verb_n = sum(1 for b in bullets if b.split() and is_action_verb(b.split()[0]))
    num_n = sum(1 for b in bullets if re.search(r"\d", b))
    verb_pct, num_pct = _percent(verb_n, len(bullets)), _percent(num_n, len(bullets))
    if not bullets:
        flags.append(flag("info", "No bullet lines found. Use plain bullets for tasks and results, about 5 to 8 a job.", "bullets_source"))
    else:
        if verb_pct < GUIDE["bullets"]["action_verb_percent"]:
            flags.append(flag("info", f"{verb_pct}% of bullets start with an action verb. Start each with a verb like Trained, Stocked, Served.", None))
        if num_pct < GUIDE["bullets"]["number_percent"]:
            flags.append(flag("info", f"{num_pct}% of bullets have a number. Add real numbers where the person knows them; never guess.", None))

    fp = len(FIRST_PERSON.findall(normalize(resume)))
    if fp:
        flags.append(flag("info", f"First person words found {fp} times (I, me, my). Rule of thumb: drop them.", None))
    chars = characters(resume)
    if chars:
        flags.append(flag("review", "Characters that often break ATS parsing: " + ", ".join(c["code"] for c in chars)
                          + ". Replace with plain text and plain bullets.", "characters"))
    spaced = spaced_lines(resume)
    if spaced:
        flags.append(flag("info", f"{spaced} lines have runs of 3 or more spaces, which can read as columns. "
                                  "To right-align dates, use one tab stop in Word, not spaces.", "characters"))
    return {
        "headings": {"found": found, "missing": missing},
        "contact": {"email_found": email, "phone_found": phone},
        "dates": {"ranges": len(ranges), "styles": sorted(styles)},
        "gaps": gaps,
        "years_experience": years,
        "length": {"words": words, "pages_estimate": pages, "target_pages": target, "basis": basis},
        "bullets": {"count": len(bullets), "action_verb_percent": verb_pct, "number_percent": num_pct,
                    "without_verb": [b for b in bullets if not (b.split() and is_action_verb(b.split()[0]))][:5]},
        "first_person": fp,
        "characters": chars,
        "spaced_lines": spaced,
        "checklist": GUIDE["checklist"]["items"],
        "checklist_cite": cite("checklist"),
        "flags": flags,
    }


def cite_gap() -> str:
    g = GUIDE["gaps"]
    src = GUIDE["sources"][g["advice_src"]]
    return f"{src['title']}, {g['advice_at']}: {src['url']}"


# ---------------------------------------------------------------- bullets and outlines

PLACEHOLDER = re.compile(r"(?<![\w-])[xX]{1,3}(?![\w-])|\[[^\]]*\]|#|_{2,}|(?<!\w)[nN]%|\{number\}")


def bullet(action: str, what: str, result: str | None = None, number: str | None = None) -> dict:
    """STAR style bullet from the person's own words; never adds a number (rule 21)."""
    for name, v in (("action", action), ("what", what), ("result", result), ("number", number)):
        if v is not None and not isinstance(v, str):
            return {"error": f"{name} must be text."}
    if not (action or "").strip() or not (what or "").strip():
        return {"error": "action (a verb like Trained) and what (what you did) are required."}
    number = (number or "").strip() or None
    if number is not None and not re.search(r"\d", number):
        return {"error": "number must contain digits, like 40% or 12 a day. Leave it out if you do not know it."}
    action, what = action.strip(), what.strip().rstrip(".,;")
    result = (result or "").strip().strip(".,; ") or None
    if result and "{number}" in result:
        if number is None:
            return {"error": "result has {number} but no number was given. Give the real number, or reword without it."}
        result = result.replace("{number}", number)
        number = None
    for part in (what, result or ""):
        if PLACEHOLDER.search(part):
            return {"error": "Replace the placeholder (X, #, [..], N%) with the real figure the person gave, or remove it. Never guess a number."}
    text = f"{action[0].upper()}{action[1:]} {what}"
    if result:
        text += f", {result}"
    if number and number not in text:
        text += f" ({number})"
    text = re.sub(r"\s+", " ", text) + "."
    has_number = bool(re.search(r"\d", text))
    return {"bullet": text, "starts_with_action_verb": is_action_verb(action.split()[0]),
            "has_number": has_number, "ask": None if has_number else GUIDE["bullet_template"]["ask"],
            "cite": cite("bullet_template")}


def outline(kind: str) -> dict:
    kinds = GUIDE["outlines"]
    if kind not in kinds:
        return {"error": f"kind must be one of {list(kinds)}."}
    o = kinds[kind]
    cites = [cite(f"outlines.{kind}")]
    if "also_src" in o:
        s = GUIDE["sources"][o["also_src"]]
        cites.append(f"{s['title']}: {s['url']}")
    return {"kind": kind, "use_for": o["use_for"], "sections": o["sections"], "notes": o["notes"], "cite": cites}


# ---------------------------------------------------------------- cover letter


def _plain(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9+#]+", " ", normalize(s)).split())


def cover_letter_check(letter: str, posting: str, company: str, role: str, resume: str | None = None) -> dict:
    """Length, paragraphs, company and role named, greeting, keywords (rule 22)."""
    for name, v in (("letter_text", letter), ("job_posting", posting), ("company", company), ("role", role)):
        if not isinstance(v, str) or not v.strip():
            return {"error": f"{name} is required as text."}
    cl = GUIDE["cover_letter"]
    flags: list[dict] = []
    words = len(letter.split())
    blocks = [b for b in re.split(r"\n\s*\n", letter.strip()) if b.strip()]
    paragraphs = sum(1 for b in blocks if len(b.split()) >= GUIDE["cover_letter_paragraph"]["min_words"])
    if not cl["min_words"] <= words <= cl["max_words"]:
        flags.append(flag("review", f"{words} words. CareerOneStop suggests about {cl['min_words']} to {cl['max_words']}.", "cover_letter"))
    if not cl["min_paragraphs"] <= paragraphs <= cl["max_paragraphs"]:
        flags.append(flag("review", f"{paragraphs} paragraphs. CareerOneStop suggests {cl['min_paragraphs']} to {cl['max_paragraphs']} short paragraphs.", "cover_letter"))
    plain = f" {_plain(letter)} "
    company_named = f" {_plain(company)} " in plain
    role_named = f" {_plain(role)} " in plain
    if not company_named:
        flags.append(flag("review", f"The letter does not name the company ({company}).", "cover_letter"))
    if not role_named:
        flags.append(flag("review", f"The letter does not name the job title ({role}). Say it in the first paragraph.", "cover_letter"))
    greeting = next((ln.strip() for ln in letter.splitlines()
                     if re.match(r"\s*(dear|to whom|to the|hello|hi|greetings)\b", normalize(ln))), None)
    g = _plain(greeting) if greeting else ""
    if any(g.startswith(_plain(p)) for p in WORDS["greetings"]["generic"]):
        flags.append(flag("review", f"Generic greeting '{greeting}'. Use a person's name, or the recipient's job title.", "cover_letter_greeting"))
    elif any(g == _plain(p) or g.startswith(_plain(p) + " ") for p in WORDS["greetings"]["weak"]) or greeting is None:
        flags.append(flag("info", "Find the hiring person's name if you can, or use their job title.", "cover_letter_greeting"))

    kw = keywords(posting)
    if "error" in kw:
        return kw
    top = kw["required"]
    if resume:
        index = resume_index(resume)
        top = [t for t in top if _has(t, index)]
    else:
        flags.append(flag("info", "No resume given, so posting keywords were not checked against the resume.", None))
    top = top[:GUIDE["cover_letter_keywords"]["top"]]
    li = resume_index(letter)
    in_letter = [t for t in top if _has(t, li)]
    return {
        "words": words, "paragraphs": paragraphs, "company_named": company_named, "role_named": role_named,
        "greeting": greeting,
        "keywords": {"checked": top, "in_letter": in_letter, "missing": [t for t in top if t not in in_letter]},
        "missing_rule": HONESTY,
        "flags": flags,
    }
