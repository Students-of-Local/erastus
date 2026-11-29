# Careers skill spec (resumes and cover letters)

Status words used in this repo: **prepared** (written, not checked), **verified** (a check that
could fail passed). The skill prepares documents. It never applies, submits, uploads, emails or
contacts an employer. The person sends every application.

## 1. Rules

1. The model writes prose. Python does everything measurable: keyword extraction, coverage,
   counts, date math, lint, bullet templates and file export
   (`erastus.careers.engine`, `erastus.careers.export`).
2. Honesty rule, returned by `career_match` with every missing list and printed in SKILL.md:
   "Add a missing keyword only if it is true for you. Never invent experience, degrees, dates,
   titles or numbers." No tool invents a fact about the person. `career_bullet` refuses to
   fill a number the person did not give.
3. Every threshold lives in `src/erastus/careers/data/guidance.toml`. A threshold that comes from
   public guidance carries `src` (a `[sources.<id>]` key with `title` and `url`) and `at` (the
   page section). A threshold that does not is marked `rule_of_thumb = true` and tool output
   says "rule of thumb". `tests/test_careers.py` fails on an entry with neither.
4. Word lists (stopwords, posting headings, resume headings, action verbs, generic greetings)
   live in `data/words.toml`. The skills vocabulary and synonyms live in `data/skills.toml`.
   The vocabulary is curated, not an official taxonomy, and says so in its `[meta]`.
5. Text normalization (posting and resume alike), in order: Unicode NFKC; every dash
   (U+2010 to U+2015, U+2212) to `-`; curly quotes to straight; lowercase. Then a line is cut
   into chunks at `, ; : ( ) ! ? [ ] { } " | / \`, at a period followed by space or end of
   line, and at ` - `. In a chunk, apostrophes are removed and `-` becomes a space. Tokens match
   `[a-z0-9][a-z0-9+#.]*[a-z0-9+#]|[a-z0-9]` (keeps `c++`, `c#`, `node.js`, `a+`). Each token is
   made singular: `ies` to `y` (length over 4), drop `es` after `ss`, `sh`, `ch`, `x` (length
   over 4), drop a final `s` unless the token ends in `ss`, `us` or `is` (length over 3). The key
   of a phrase is its singular tokens joined by one space.
6. Vocabulary match: every canonical term and every synonym in `skills.toml` gets a key. A chunk
   is scanned left to right, longest key first (up to the longest key in the file); a match
   records the canonical term and consumes its tokens. So `MS Excel`, `Microsoft Excel` and
   `excel` all count as `excel`, `RN` as `registered nurse`, `JS` as `javascript`.
7. Free terms: tokens left after the vocabulary scan form runs, broken by stopwords, numbers
   (tokens with no letter), one-letter tokens and vocabulary matches. Every 1 to 3 token n-gram
   of a run is counted. A free term is kept when a whole run of 1 to 3 tokens appears in a
   required or preferred chunk, or when its count is 2 or more. A kept free term is dropped
   when a longer kept free term contains it and has the same count. Vocabulary terms are
   always kept.
8. Posting sections. A line not starting with a bullet is a heading when, after stripping
   `#`, `*`, `_` and space: it ends with `:` or began with `#` and has at most 6 words, or it
   has at most 4 words, no digit and no final period; and it contains a heading phrase from
   `words.toml` as whole words. Kinds are tried in the order preferred, required,
   responsibilities, about. Lines before the first heading are `general`.
9. Level of each chunk: a chunk cue (`preferred`, `a plus`, `nice to have`, `bonus`,
   `desired`, `ideally` mean preferred; `required`, `must`, `mandatory` mean required), else
   the line's cue when the line has cues of only one kind, else the section: required to
   `required`, preferred to `preferred`, others to `mentioned`. A term's level is the highest
   level it reached (required, then preferred, then mentioned). If no term reached required or
   preferred, every term becomes required and an info flag says no requirements section was
   found.
10. Score of a term: the sum over its occurrences of the section weight
    (required 6, preferred 4, responsibilities 3, general 2, about 1; rule of thumb). Rank by
    score descending, then vocabulary terms before free terms, then alphabetical. Return at
    most 30 keywords.
11. Years of experience asks: on a normalized line, `N`, `N+`, `N plus`, `N-M`, `N to M`,
    `at least N`, `minimum of N` followed by `year`, `years`, `yr` or `yrs` (digits or the words
    one to ten; `(N)` after a word number is ignored), not followed by `old` or `of age`.
12. Degree and license asks are the vocabulary terms with category `education`, and
    `certification` or `license`, each with its level and whether the line says
    `or equivalent`.
13. Match: required and preferred coverage percent are matched divided by total times 100,
    rounded half up to a whole number, or `null` when the total is 0. A posting term matches
    the resume when its canonical vocabulary term was found in the resume, or its key is one of
    the resume's 1 to 3 token n-grams (taken per chunk after removing stopwords and numbers,
    before the vocabulary scan).
14. ATS check: standard headings (Contact, Summary, Experience, Education, Skills) from the
    alias lists in `words.toml`, matched as a whole line after stripping markup and a final
    `:`; contact counts as found when an email or phone pattern appears in the first 10
    nonblank lines. Missing Experience or Education is a `review` flag; missing Summary or Skills
    is `info` (CareerOneStop calls them optional). No email and no phone is `review`. Contact
    values are never echoed, only `email_found` and `phone_found`.
15. Dates: a range is `<date> (-|to|through|thru|until) (<date>|present|current|now|today)`.
    A date is `Month YYYY` (full or 3 or 4 letter month, optional period), `MM/YYYY`,
    `MM/DD/YYYY`, `MM.DD.YYYY`, or `YYYY`. Year-only starts read as January, year-only ends as
    December, so year-only dates never create a false gap. Flags: end before start (`review`),
    start after today (`review`), end after today (`info`, write Present if current), more
    than one date style (`info`), a two-digit year like `'19` (`info`), year-only dates
    (`info`, some ATS look for months). Gaps use only ranges under Experience (all ranges when
    there is no Experience heading): ranges are merged, and a gap is the months strictly
    between one end and the next start. A gap over 6 months is an `info` flag (rule of thumb)
    with the advice to be truthful about dates and to address it honestly if they choose.
16. Years of experience for length: the `years_experience` argument when given, else the
    merged Experience months divided by 12, rounded down.
17. Length: words are whitespace-separated pieces; estimated pages are words divided by 500
    rounded up, at least 1 (rule of thumb). Target: federal 2 pages (OPM, official);
    otherwise 1 page under 10 years of experience and 2 pages at 10 or more (rule of thumb;
    CareerOneStop says 1 to 2 pages). Over target is `review`. Under 150 words is `info`.
18. Bullets: lines starting with `-`, `*`, `+`, one of `U+2022 U+25CF U+25CB U+25E6 U+25AA U+25A0 U+00B7 U+2023 U+2043`,
    or `1.`/`1)`, then a space. Action verb share: the first word is in the verb list (base
    form, third person `s`, or past tense from the list's rules). Number share: the bullet has
    a digit. Shares are whole percents. Under 75% action verbs or under 50% numbers is `info`
    (rule of thumb). No bullets at all is `info` (CareerOneStop: about 5 to 8 bullets a job).
19. First person: count of `I`, `me`, `my`, `mine`, `myself`, `I'm`, `I've`, `I'd`, `I'll`.
    More than 0 is `info` (rule of thumb).
20. Characters that often break parsers (on the raw text): tab; box drawing and block
    elements (U+2500 to U+259F); geometric shapes U+25A0 to U+25FF except the bullets
    CareerOneStop allows (U+25A0, U+25AA, U+25CB, U+25CF, U+25E6); arrows (U+2190 to U+21FF);
    dingbats and symbols (U+2600 to U+27BF); emoji (U+1F000 to U+1FAFF); private use
    (U+E000 to U+F8FF, symbol fonts); zero width (U+200B to U+200D, U+2060, U+FEFF); U+FFFD;
    other control characters. Any finding is `review`. Three or more spaces inside a line count
    as column spacing and are `info` with the advice to use a tab stop for right-aligned dates
    (CareerOneStop suggests right-aligned dates, so spacing alone is not an error). Tables, columns, text boxes, images, headers and footers cannot be seen
    in plain text, so the result always carries the CareerOneStop checklist.
21. Bullet template: `<Action> <what>`, then `, <result>` when given, then ` (<number>)` when
    given, or the number replaces `{number}` inside `result`. A capitalized first letter and one
    final period. With no number: no digit is added, a placeholder (`X`, `XX`, `[...]`, `#`,
    `__`, `N%`, `{number}`) in `what` or `result` is an error, and the reply asks for a real
    number only if the person can back it up. A `number` with no digit is an error.
22. Cover letter: words 200 to 400 and 3 to 4 paragraphs (CareerOneStop). Paragraphs are
    blank-line blocks of 20 or more words (rule of thumb, so greeting, address and signature
    blocks do not count). Company and role are named when their normalized text appears in the
    letter. Greeting: "To Whom It May Concern", "Dear Sir or Madam" and similar are `review`
    (CareerOneStop says not to use them); "Dear Hiring Manager" is `info` (use a name, or the
    recipient's job title). Keywords: the top 5 required posting keywords that the resume also
    has (resume from the argument, else the last resume this session); each is reported as in
    or missing from the letter, with the honesty rule.
23. Export: relative paths resolve under `$ERASTUS_HOME/careers` (default
    `~/.local/share/erastus/careers`). A trailing `.txt`, `.docx` or `.md` is dropped and both
    `<base>.txt` and `<base>.docx` are written with mode 0600. Existing files are an error
    unless `overwrite` is true. Markdown: `#` lines are bold headings, list items become
    `- item` in text and `U+2022 item` in .docx, `**`, `*`, `_` and backticks are removed, `[t](u)`
    becomes `t (u)`, table rows become `a | b` lines (separator rows dropped, info flag),
    runs of blank lines collapse to one. The .docx is a zip of `[Content_Types].xml`,
    `_rels/.rels` and `word/document.xml`: one `w:p` per line, Calibri 11 pt body, bold
    headings, US Letter with 1 inch margins, single column, no tables, fixed zip timestamps so
    the bytes are reproducible.
24. No tool applies, submits, uploads, emails or signs in anywhere.

## 2. Interface

Python: `engine.keywords(posting) -> dict`, `engine.match(resume, posting) -> dict`,
`engine.ats_check(resume, today, federal=False, years_experience=None) -> dict`,
`engine.bullet(action, what, result=None, number=None) -> dict`, `engine.outline(kind) -> dict`,
`engine.cover_letter_check(letter, posting, company, role, resume=None) -> dict`,
`export.export(markdown, path, overwrite=False, home=None) -> dict`. Bad input returns
`{"error": ...}`; nothing raises for bad input.

Model tools (`src/erastus/careers/tools.py`), toolset `erastus-careers`; session state under
`session["careers"]`:

| Tool | Arguments (required in bold) | Returns |
| --- | --- | --- |
| `career_interview` | none | `ask_each` (fixed questions), `rule` |
| `career_keywords` | **job_posting** | `keywords` [{term, level, kind, count, score}], `required`, `preferred`, `years`, `degrees`, `licenses`, `sections`, `flags` |
| `career_match` | **resume_text**, **job_posting** | `required` and `preferred`: {total, coverage_percent, matched, missing}; `missing_rule`; `flags` |
| `career_ats_check` | **resume_text**, federal, years_experience | `headings` {found, missing}, `contact` {email_found, phone_found}, `dates`, `gaps`, `years_experience`, `length`, `bullets`, `first_person`, `characters`, `spaced_lines`, `checklist`, `flags` |
| `career_bullet` | **action**, **what**, result, number | `bullet`, `starts_with_action_verb`, `has_number`, `ask` |
| `career_resume_outline` | **kind** (chronological, combination, federal) | `use_for`, `sections`, `notes`, `cite` |
| `career_cover_letter_check` | **letter_text**, **job_posting**, **company**, **role**, resume_text | `words`, `paragraphs`, `company_named`, `role_named`, `keywords` {in_letter, missing}, `flags` |
| `career_export` | **resume_markdown**, **path**, overwrite | `txt`, `docx`, `paragraphs`, `headings`, `flags` |

Flags are `{"level": "review"|"info"|"refuse", "message", "cite"}`; `cite` is a source title
and URL, or `rule of thumb`.

## 3. Sources

| id | Document | Backs |
| --- | --- | --- |
| `c1s_formatting` | CareerOneStop Resume Guide, Formatting | resume styles, single column, 1 to 2 pages, standard headings, no tables/text boxes/columns/images, header and footer, date formats, allowed bullets, PDF or file name |
| `c1s_work` | CareerOneStop Resume Guide, Work experience | keywords from the posting, 5 to 8 bullets a job, include numbers, exact dates |
| `c1s_top` | CareerOneStop Resume Guide, Top section | contact information (city and state, no street address), summary and skills optional |
| `c1s_education` | CareerOneStop Resume Guide, Education | education contents |
| `c1s_special` | CareerOneStop Resume Guide, Special tips | gaps (be truthful about dates, combination style), criminal record, skills gained while incarcerated |
| `c1s_cover` | CareerOneStop, Cover letters | 200 to 400 words, 3 to 4 short paragraphs, greeting rules |
| `usajobs_resume` | USAJOBS Help Center, How do I write a resume for a federal job? | federal contents, two pages, month and year dates, hours per week, announcement wording, what to leave out |
| `opm_two_page` | OPM, Applicant Guidance on the Two-Page Resume Limit | two-page limit from September 27, 2025 |

## 4. Cases (become tests)

Fixtures are invented people and postings in `tests/fixtures/careers/`.

| # | Input | Expected |
| --- | --- | --- |
| 1 | `posting_warehouse.txt` | sections in order general, about, required, preferred, responsibilities; required terms exactly `forklift certification`, `high school diploma or ged`, `lift`, `warehouse`; preferred exactly `bilingual`, `excel`, `spanish`; mentioned exactly `inventory`, `rf scanner`; `years` = [{years_min 1, years_max null, level required}]; `degrees` = [high school diploma or ged, required]; `licenses` = [forklift certification, required]; first keyword `warehouse` (count 2, score 8), second `forklift certification` |
| 2 | Synonyms: posting line `Requirements:` then `- JS`, `- MS Excel`, `- RN license` | required terms `excel`, `javascript`, `registered nurse` (license kept as a free word is dropped: `license` is a stopword) |
| 3 | Plurals and case: posting requires `Pallet Jacks`; resume says `pallet jack` | required coverage 100 |
| 4 | `resume_maria.txt` against `posting_warehouse.txt` | required matched `warehouse`, `forklift certification`, `high school diploma or ged`; missing `lift`; coverage 75; preferred matched `excel`, missing `bilingual`, `spanish`; coverage 33; `missing_rule` is the honesty rule |
| 5 | Posting with no headings: `We need a CDL driver with a clean record.` | every term required, info flag `no requirements section` |
| 6 | Years asks: `2-3 years`, `at least five years`, `3+ yrs`, `must be 18 years of age` | (2, 3), (5, null), (3, null); the age line is not an ask |
| 7 | `resume_maria.txt` ATS check, today 2026-11-27 | all five headings found; email and phone found; 3 ranges, style month name; one gap of 10 months between Apr 2022 and Mar 2023, info flag citing CareerOneStop Special tips; years of experience 8; target 1 page, estimate 1; bullets 6, action verb 83%, number 50%, without verb `Friendly with customers`; first person 0; no characters; 3 spaced lines (info, tab stop advice); no review flags |
| 8 | `resume_messy.txt` ATS check | missing Summary (info) and Education (review); phone not found; review flag for end before start; info flags for more than one date style and for `'19`; first person 3; characters U+0009 TAB, U+2713 CHECK MARK, U+F0B7 PRIVATE USE; review flag for characters |
| 9 | Federal ATS check on 1,100 words | 3 pages estimated, review flag citing OPM two-page limit |
| 10 | 12 years of experience, 900 words | target 2 pages, no length flag |
| 11 | `career_bullet("Trained", "6 new cashiers on the register", "cutting checkout errors")` | `Trained 6 new cashiers on the register, cutting checkout errors.` |
| 12 | Bullet with result `cutting errors by X%` and no number | error asking for the real number |
| 13 | Bullet with result `cutting errors by {number}` and number `40%` | `... cutting errors by 40%.`; has_number true |
| 14 | Bullet with no number | no digit in the bullet; `ask` present |
| 15 | Bullet with number `about forty` | error: number needs digits |
| 16 | Outline `federal` | notes name two pages and usajobs.gov; `combination` use_for names career changers, gaps and justice-involved job seekers; unknown kind is an error listing the three |
| 17 | `letter_good.txt` for Lakeshore Foods, Warehouse Associate | 3 paragraphs, words in range, company and role named, no review flags |
| 18 | Letter starting `To Whom It May Concern:` with 2 paragraphs of 60 words | review flags for greeting, paragraph count, word count, company and role not named; the good letter with `Dear Hiring Manager,` has exactly one flag, info |
| 19 | Export of a Markdown resume with two headings, a bullet with bold and `&`, a blank run and a table | .txt lines exact; document.xml has one `w:p` per line, the heading run has `w:b`, the bullet starts with U+2022, no `w:tbl`; both files mode 0600; a second export gives identical .docx bytes |
| 20 | Export to an existing path without overwrite | error naming `overwrite` |
| 21 | Every guidance entry | has `src` with a known source or `rule_of_thumb = true` |
| 22 | Every tool | name starts `career_`, description under 15 words, nothing named apply, submit, send or upload |
| 23 | Bad input (empty posting, unknown kind, non-string) | `{"error": ...}`, no exception |
