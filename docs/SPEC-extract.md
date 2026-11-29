# Spec: document extraction for small models (eval variant v3)

`src/erastus/finance/taxes/extract.py`. The code does everything code can do without guessing.
The model fills one small schema for one document at a time.

## Why

On the seed case, the 1.7B model given the whole facts schema at once (v2) split one W-2 into
twelve one-box W-2s, dropped the 1099-INT, and read "31,250.00" as 31 because the number grammar
stopped at the comma. Each failure goes away when the schema holds exactly one document and
numbers arrive as text that Python parses.

## Rules

1. `split_documents(text)` returns the non-empty lines, stripped. One line is one document or
   one answer.
2. `form_kind(line)` reads the form title at the start of the line, ignoring case; the
   hyphen may be missing or written as spaces, and returns a kind or `None`:

   | Title at line start | Kind |
   | --- | --- |
   | W-2G | `unsupported:w-2g` |
   | W-2 | `w2` |
   | 1099-INT, 1099-DIV, 1099-NEC, 1099-G | `f1099int`, `f1099div`, `f1099nec`, `f1099g` |
   | 1098-T | `f1098t` |
   | 1098-E, or 1098 alone (mortgage interest) | `deductions` |
   | SSA-1099, 1099-R, 1099-B, 1099-K, 1099-MISC, 1095-A, K-1 | `unsupported:<title lowercased>` |
   | anything else | `None`: the model picks kinds from `LINE_KINDS` |

3. `LINE_KINDS` = `about_me`, `business`, `deductions`, `payments`, `pa`, `none`. The classifier
   schema is `{"kinds": [one or more of LINE_KINDS]}`, so one line can carry several kinds.
4. `schema_for(kind)` is a JSON Schema for one object of that kind. Numbers and whole numbers are
   strings; dates are strings; true or false stays boolean; choices stay enums. `about_me` holds
   `filing_status`, `taxpayer`, `spouse`, `dependents`, `local` and `main_home_us`.
5. `coerce(kind, obj)` turns the model's object into facts for that kind:
   - A number string loses `$`, commas and spaces, then must match `-?\d+(\.\d+)?`. Otherwise
     the field is dropped and a problem is recorded.
   - A whole-number field must parse as an integer.
   - A date is accepted as `YYYY-MM-DD`, `Month D, YYYY`, `Mon D, YYYY` or `M/D/YYYY`, and is
     written as `YYYY-MM-DD`; anything else is dropped with a problem.
   - Empty strings, empty lists and empty objects are dropped.
6. `merge(pieces)` builds one facts object from `(kind, obj)` pairs in line order:
   - List kinds (`w2`, the 1099s, `f1098t`, `business` into `businesses`) append the object.
   - `deductions` and `payments` add numbers key by key (two 1098-E forms sum).
   - `pa` adds numbers and appends `contributions_529`.
   - `about_me` keeps the first value of each scalar, merges `taxpayer`, `spouse` and `local` key
     by key, and appends a dependent unless the same name and birth date is already there, or it has no
     birth date and its name (lowercased) is already there.
   - `unsupported:<form>` appends `<form>` to `unsupported_documents` once.
7. Extraction never fills `year`. Validation is still `facts.validate`; v3 retries a piece once
   with the validation errors when its kind appears in an error path.

### Reliability: code reads forms, and checks what a model reads

The measure is the silent wrong rate: returns marked prepared with any wrong line. It must be
zero. A return that stops for a person with a reason is a safe result; a confident wrong one is
not. Rules 8 to 12 trade coverage for that.

8. `read_form(line)` reads a form line with labeled boxes without a model. Each `box <id>`
   segment runs to the next `box <id>`; its amount is the last money token in the segment
   (`$`, commas allowed), `checked` means true, and W-2 box 12 reads `code <letters> <amount>`.
   Known boxes map to facts:

   | Form | Box to fact |
   | --- | --- |
   | W-2 | 1 to 7 and 16 to 19 as `boxN`; 12a to 12d to `box12`; 14 with LST or local services to `lst_withheld`; 20 text after `locality name` to `box20`; 13 with "statutory" to `statutory_employee`; 15 must say PA |
   | 1099-INT | 1, 2, 3, 4, 8 |
   | 1099-DIV | 1a, 1b, 2a, 4, 12 |
   | 1099-NEC | 1, 4 |
   | 1099-G | 1, 2, 4 |
   | 1098-T | 1, 5; 8 checked to `half_time`; 9 checked to `graduate` |
   | 1098-E | 1 to `deductions.student_loan_interest` |
   | 1098 | 1 to `deductions.mortgage_interest` |

   Any other box with a nonzero amount or a check, box 14 with anything but LST, and box 15 with
   a state other than PA go in `unread`. The owner is `spouse` when the line says spouse,
   husband or wife, else `taxpayer`. `employer` or `payer` is the text between `from` and the
   first `(` or `:`. A missing key box (W-2 box 1, 1099-INT box 1, 1099-DIV box 1a, 1099-NEC
   box 1, 1099-G box 1 or 2, 1098-T box 1 or 5, 1098-E and 1098 box 1) is a problem. The text
   outside box segments is returned as `rest` for a model to read (1098 property tax lines,
   1098-T notes).
9. `verify(kind, obj, line)` checks a model's object against its source line:
   - Every number must equal a number in the line outside its dates, or the sum of two to four
     money-shaped amounts in it (property tax bills that add up). Birth years never count: on one
     case, 1984 + 2016 = 4,000 let an invented 529 amount through. Otherwise it is dropped and a problem is recorded. A failed number,
     date or name drops its whole list item (a 529 entry is never kept without its amount); outside a list
     only that field is dropped.
   - A date's year must appear in the line.
   - `name`, `beneficiary`, `employer`, `payer` and `school` must appear in the line, ignoring
     case (not checked for a business or dependent name, which has no tax effect; "two children,
     ages 10 and 8" names nobody). Any other text field must hold a letter or digit.
   - `blind`, `can_be_claimed`, `full_time_student`, `disabled`, `graduate`, `half_time` and
     `felony_drug` may be true only when the line holds `blind`, `claim`, `student`, `disab`,
     `graduate` (not only `undergraduate`), `half` or `felony`. A true without its word becomes
     absent.
10. Coverage, judged per line across all its pieces, and on the text beside a form's boxes
    (`rest`). Every money-shaped amount (`$`, comma groups or cents, outside dates) must be
    accounted for (`unread_amounts`): a checked value equals it; it is per period ("1,500.00 each
    quarter"); it is one of two to four amounts whose sum a value equals; or it sits in parentheses
    right after a used amount that open with the, including, includes or of which ("41,800.00 (the
    two 1099-NECs plus 800.00 ...)"). Any other amount is a problem, even on a line the model classed
    `none`. On the 1.7B run, the earlier rule (one amount used per line) passed a Schedule C line read
    as gross receipts only, with 4,300.00 of expenses missing: a silent wrong. In an `about_me` line,
    fewer extracted birth dates than full dates in the line (`Month D, YYYY` or `YYYY-MM-DD`) is a
    problem.
11. A piece with a problem is retried once with the problems as feedback. A problem that
    survives the retry, and every `unread` box, adds `could not read: <text>` to
    `unsupported_documents`, so the engine refuses the return for a person (outcome
    `needs_human`). An object that is empty after checks, or a business with no numbers, is dropped without a
    problem.
12. About-me lines are asked as small required questions that code picks from the line's own
    words (`about_me_plan`), never as one open schema. On the first 1.7B run the open schema
    came back as `{"filing_status": "hoh", "taxpayer": {"ssn_valid": false}}`: no birth date
    and an invented SSN problem.
    - `status` (`filing_status`, required) only when the line names a status: single,
      married, head of household, widow, surviving spouse, unmarried or filing status.
    - `me` (`dob` required, `blind`, `can_be_claimed`) when no earlier line gave my birth date
      and the line has a full date.
    - `spouse_me` (`dob` required, `blind`) when no earlier line gave the spouse's birth date
      and the line says spouse, husband or wife and has a full date.
    - `dependents` with exactly N items (name and dob required), where N is the line's full
      dates minus the ones `me` and `spouse_me` take, when N is above 0.
13. A number field whose text has no digit is absent, not a problem: the model filled
    punctuation for nothing. `ssn_valid` may be false only when the line says `no SSN`,
    `without an SSN`, `ITIN` or `does not have an SSN`.
14. Residence guard. A line that says the person lives or works in a place that does not
    contain "Erie" stops the return (`could not read: residence ...`): the engine would
    otherwise use the Erie City rates and collector.
15. The tool `tax_read_document(text)` applies rule 8 in a session, records the facts, and
    answers with what it read, `unread` and `rest`, so a small model never copies box numbers.

16. Birth dates by position, and dependent kind by words (`date_roles`, `about_me_problems`). On
    the first 1.7B v3 run, 5 of 11 cases were silent wrongs from the about-me line: my birth date
    given to a dependent named "Me" or "Parent (you)", the spouse given my date, and every child
    called a qualifying relative, which drops the child credits. Code now reads each full date's
    role from the line:
    - The spouse's date is the first full date after `spouse`, `husband` or `wife` (not
      `surviving spouse`), when the spouse's date is not known yet.
    - Mine is the first other full date, when mine is not known yet.
    - Every remaining full date is one dependent's.
    A model's `me` or `spouse_me` date that differs is a problem. The dependents' dates must be
    exactly the remaining dates, one each. A dependent named I, me, my, you, parent, spouse, husband,
    wife, mom, dad, mother or father is a problem. A dependent whose name is in the line must have the
    first dependent date after that name. Kind comes from the words since the date before: child words
    (son, daughter, child, kid, stepchild, grandchild, niece, nephew, baby) give `qualifying_child`,
    relative words (mother, father, mom, dad, parent, grandparent, aunt, uncle, in-law, relative, but
    not `single mom`) give `qualifying_relative`. With no such words, code looks back to the nearest
    earlier stretch that has them ("Theo born ..., and Max born ..."). Code sets the kind; words of
    both kinds, or none, are a problem. `about_me_plan` asks exactly the questions the roles fill.

17. `tax_add_dependent` makes rule 16's checks on what a model passes: a name of I, me, my, you,
    parent, spouse, husband, wife, mom, dad, mother or father, or my or my spouse's birth date, is an
    error that says those go in `tax_start`; a `relationship` with child words or relative words
    sets `kind`, whatever kind was passed.

18. A list item missing a field it needs (a 529 entry without `beneficiary` and `amount`, a
    dependent without `dob`) is dropped with a problem, so the return stops for a person with a
    reason instead of failing validation. On the 1.7B run, the 529 line came back as two entries
    with owners and no amounts. The dependents question sees only the text after my and my
    spouse's birth dates (`date_roles` gives `after_self`); the checks still use the whole line.

19. On a free-text line where every money-shaped amount was used by a value that passed its
    checks, and no amount is written in words, a value that failed as "not in the text" or "not a
    number" was an invention, not a missed fact: it is dropped without stopping the return. On the
    1.7B run, an educator line ("I spent $340 ...") came back with junk mortgage and property tax
    strings, and a Schedule C line with invented estimated payments; both lines were otherwise read
    in full. Structural problems (an item without its amount, a wrong birth date, a coverage gap)
    still stop the return. Rule 5 also reads a date string holding exactly one date inside other
    words.

20. Labels (`label_problems`). Rule 9 proves an amount is in the text, not that it belongs to the
    field it was filed under: a donation filed as mortgage interest would pass. For deductions,
    payments, PA items and a business, each number field with a label in `LABELS` must have its
    label nearest the amount in its sentence: the nearest label of the kind's own fields before the
    amount, else the nearest after it ("I spent $340 on classroom supplies"). An amount followed by
    each, per, every, monthly, weekly or quarterly is per period and never a yearly total. A failure
    drops the field with a problem, which stops the return (it is not an invention under rule 19).
    Sums of amounts (rule 9) and fields with no label are not checked by this rule.

21. When a free-text line still has amounts not read (rule 10), its kinds are asked once more with
    those amounts named. The second answer replaces the first only when it leaves fewer amounts
    unread, or as many with fewer problems; both answers pass every check, so the choice never
    lets an unchecked value in.

22. The shipped tools make the same checks. `tax_add_business`, `tax_set_deductions`,
    `tax_set_payments` and `tax_add_529` require `text`: the words the amounts come from. Each
    call runs rules 9 and 20 on its values against that text; any problem is an error and nothing
    is recorded. `tax_compute` runs rule 10 over each text across every call that used it (a line
    can feed a business and its estimated payments), and an amount never entered stops the return
    (`could not read: amounts in the text were not read ...`). The savings skill's
    `tax_add_529_calls` carry a sentence that states each contribution. Eval variants v0 and v1
    keep the tools as they were before this rule (`_unchecked` in `evals/harness/run.py`).

23. Filing status by words (`status_from_words`). On the 8B v3 run, 5 married couples filing
    jointly came back `single`: 5 silent wrongs. Code reads the status the line names, most
    specific first: surviving spouse, widow or qss gives `qss`; head of household or hoh gives
    `hoh`; separately or mfs gives `mfs`; jointly, joint return or mfj gives `mfj`; single,
    unmarried or not married gives `single`. A model's status that differs, or a status on a line
    that names none, is dropped with a problem. A required answer (`filing_status`, a birth date)
    that the model leaves out is a problem too, so it is asked again before the return stops.
    The harness also asks once more, with the assistant turn started as `{`, when a schema answer
    comes back empty: LFM2.5 8B thinks even with `think: false` and runs out of tokens.

24. On the 8B run, `pub970-llc-phase` was a silent wrong: the 1098-T line said "(me, graduate
    student)", the model's notes left `graduate` out and set `aotc_years_claimed` 0, and the
    engine claimed the American Opportunity credit instead of the Lifetime Learning credit.
    - `read_form` sets `graduate` true when a 1098-T title says graduate (not undergraduate), as
      box 9 does.
    - `aotc_years_claimed` is kept only when the line says claim or credit; otherwise it is
      absent. `months_lived` is kept only when the line says month or year; a nonzero
      `months_lived` without those words drops the dependent with a problem, never falling back
      to the engine's 12.
    - A 0 the model gives for any other number field is absent, not a problem: 0 is the engine's
      default. On the same run, zeros for unstated deductions stopped `itemized-mfj-salt`.

25. A bare year (19xx or 20xx with no `$`, comma group or cents) is never an amount: it does not
    make a line hold amounts (`has_amounts`, so "both born in 1991" skips the classifier), and a
    model may not use it as a number (rule 9). On the 8B run a model read "in 2025" as a local
    estimated payment, and on both runs about-me lines with bare years were sent to the
    classifier, and the inventions that came back stopped returns that were otherwise right. A
    number string with a short unit after it ("12 months") is read as that number.

26. Plain amounts. Rule 10 also counts a plain whole number of three or more digits outside dates
    and bare years ("I gave 500 to our church"), except form and plan numbers (1040, 1098, 1099,
    529, 709, 8812, 8863, 8867) and counts of months, years, days, hours or percent. Rule 19 now
    applies to a line with no amounts at all: there is nothing to miss, so an invented value is
    dropped. Its words guard is narrowed to amounts in words (hundred, thousand, million,
    dollars, bucks): "our two children" is not one. On both runs `pub596-ex2-grey` stopped over
    an invented student loan entry on its about-me line ("ages 10 and 8").

27. For deductions and payments, an amount filed under the wrong field moves to the field its
    label names when that label names exactly one field of the kind; two different amounts
    landing on one field is a problem. A label naming two fields (local estimated tax: mine or
    my spouse's) or none still drops the amount with a problem, and business amounts never
    move: a business line misread as another kind must not grow a business. Non-cash charity
    needs non-cash words (non-cash, clothing, goods, furniture, household items). On the 8B run,
    `itemized-mfj-salt` filed the property tax under mortgage interest and the church gift under
    property tax.
    The shipped tools (rule 22) never rewrite a call: a move there is an error that names the
    right field.

28. About-me dates are all read. A line that states a filing status, a birth, a dependent or a
    full date is an about-me line. Every year written in it (19xx or 20xx) must sit inside a full
    date (`March 3, 2014`, `Mar 3, 2014`, `2014-03-03` or `3/3/2014`) or repeat the year of one
    (`both born in 1991 (me April 12, 1991; ...)`); 2025 and 2026 are allowed. A loose year is a
    problem: a birth date the code did not see. The generated cases found `3/4/2010` read as no
    date at all, which dropped a child with no stop.
29. A child is never dropped silently. An about-me line that names a child or relative (son,
    daughter, kids, mother and so on) and gives no dependent is a problem, unless it says there are
    none (`no dependents`, `no kids`, `nobody can claim me`).
30. Counts are stated. `months_lived` and `aotc_years_claimed` are kept only when the text gives
    that number, in digits or words (`12`, `twelve`, `all year` for 12; `once`, `twice`); 0 AOTC
    years also when the text says the credit was never claimed. A count the text words but does not
    match is a problem: a misread 7 for "never claimed" took away the AOTC. A digit counts only
    with its unit after it (months for `months_lived`; years, times, before or earlier for AOTC
    years), and dates and bare years are removed first, so `December 2` is not 2 months.
31. A label right after an amount, joined by on, for, in or toward (`337 on advertising`), names
    that amount's field ahead of a label earlier in the sentence.
32. Small amounts count. Rule 10 also counts a plain one or two digit number that sits next to a
    money label (`advertising 70`, `70 of classroom supplies`, up to five words between:
    `78 of my own money on classroom supplies`). Ages and counts (`ages 10 and 8`,
    `12 months`) are not amounts. Sums for rules 9 and 10 count repeated amounts (four quarterly
    `246` add up to `984`) and plain three digit amounts. A comma after a plain amount ends it
    (`Church 500, church 300.` has two amounts). A form number (1040, 1098, 1099, 529 and the
    like) is skipped only beside a form word (`1098 mortgage interest`, `a 529 plan`, `PA 529`,
    `my 1098 shows`); `supplies 529;` and `I gave 529 to church` are amounts. Rule 37's code
    reading found `supplies 529` going unread on a generated case. Coverage counts each amount as many
    times as the line writes it: two `500` gifts need two read values (or one 1000), so a model
    that drops one of two equal amounts stops.
33. Whose amount it is. A PA 529 contribution belongs to the spouse when a spouse word stands
    between the amount before it (or the sentence start) and it, and to me otherwise; a model
    answer that differs is dropped with a problem. A spouse's business needs a spouse word in the
    line. The shipped `tax_add_529` returns an error for the same mismatch. A deductions,
    payments or pa field that ends in `_spouse` or `_taxpayer` follows the same words: the field
    must name the person the words give, or it is dropped with a problem.
    Rule 16 reads the spouse's birth date the same way: the date whose nearest person word since the
    date before it is spouse, husband or wife (`My wife and I file a joint return. I was born ...
    and my wife was born ...`), falling back to the first date after a spouse word.

34. The shipped tools check the household the way v3 does. `tax_start` requires `text`, the
    person's own words: the filing status must be the one rule 23 reads from them, `taxpayer_dob`
    and `spouse_dob` the dates rule 16 gives me and the spouse, and rule 28's loose years are an
    error. `tax_add_dependent` accepts only a birth date the words give for someone other than me
    and my spouse, and a name that is in the words (`text` on the call adds words about a dependent
    told later). `tax_compute` stops for a person when a dependent date in the words was never
    added, or the words name a child or relative and no dependent was added (rule 29). The 1098-T
    answers to `tax_read_document` (`aotc_years_claimed`, `completed_four_years`, `felony_drug`)
    require `answers`, checked by rule 30.

35. A sum is labeled by its parts. When a read value is a sum of amounts in the line (rule 9),
    the field's label must sit on every amount in that sum. A church gift and a payment on one
    line never add up to one charity figure.
36. Payment labels need a payment word. `federal_estimated` needs federal or IRS followed within
    a few words by estimated, payment or quarter (or `estimated federal`, `1040-ES`); `pa_estimated`
    the same with PA, Pennsylvania or state; the local fields with local, EIT, Berkheimer or earned
    income tax. `pa_prior_credit` needs overpayment, applied from or carried over. A bare
    `Pennsylvania` or `federal` elsewhere in the sentence (a Pennsylvania employer, federal
    withholding) labels nothing. The misfiler stand-in found both holes.
37. Code reads a plainly labeled line itself. When the model's reading of a free-text line still
    has a problem after its retries (rules 11 and 21), `code_reading(line)` builds a reading from
    the labels alone, and the line uses it only when all of these hold:
    1. The line is not an about-me line (rule 28) and writes no amount in words (rule 19).
    2. No sentence that holds an amount has a parenthesis, a question mark, a year other than
       2025, or a guard word: not, no, never, n't, without, but, except, instead, if, unless,
       would, might, maybe, plan, expect, next, last, about, around, roughly, approximately,
       reimburse, refund, total, totaling, of which, including, includes, plus, minus, less,
       combined, altogether, in all, each, per, every, a month, a week, a quarter, monthly,
       weekly, quarterly.
    3. Exactly one kind of deductions, payments, pa and business gives every amount in the line
       (money-shaped, plain and small, rule 32) a label (rule 20's nearest label, rule 31) that
       names exactly one field of that kind. A `_taxpayer` and `_spouse` pair counts as one field,
       and rule 33's words pick the person.
    4. No field gets two amounts. The reading never uses `contributions_529`, `business_miles`,
       `home_office_sqft` or `owner`. A business reading needs a gross receipts amount, and a
       business line with a spouse word gives up.
    5. The reading passes every check a model reading passes (rules 5, 9, 10, 20, 33, 35, 36),
       with nothing unread.
    6. Every value the model read for that line and kept after the checks equals the code's value
       for the same field, and the model kept nothing under another kind.
    Otherwise the line stops for a person as before. The shipped tools do not fill values from
    `code_reading`; an error from `tax_set_deductions`, `tax_set_payments`, `tax_set_pa` or
    `tax_add_business` ends with the code's reading when there is one, so the model can call again
    with it, and that call is checked like any other.

38. One line, each amount once. Across every kind read from one free-text line (deductions,
    payments, pa, business), each written amount is used at most as many times as the line writes
    it, and every value is a written amount or a sum of two to four of them (rule 9). A sum never
    uses a per-period amount (`1,500.00 each quarter`) or an amount inside the parenthesis that
    explains a total (`41,800.00 (the two 1099-NECs plus 800.00 ...)`). A business reading also
    needs a business word in the line (business, self-employed, freelance, side job, gig,
    consulting, contractor, Schedule C, 1099-NEC, gross receipts, revenue, customers, clients,
    sell, sold, sales), and the label `other` must be the whole word (`mother` is not one). A
    business with no business words is an invention (rule 19): on a line whose amounts are all
    read elsewhere it is dropped with no stop; on the 8B run a business made up on a dependent's
    line had stopped `untocaesar-hoh-blind-two-dependents`. The
    shipped tools run the same check at `tax_compute`. `evals/harness/misfile_all.py` found the
    holes: every misfile on the hand cases, one at a time, gave 7 silent wrongs in 3,975 runs (a
    mortgage filed also as a business interest, `12 months` filed as a business expense, 6,000
    plus 1,500 each quarter filed as 7,500); after this rule, 0.
39. Forms come only through code. The shipped tools have no tool that takes form boxes typed by
    the model (`tax_add_w2`, `tax_add_1099int`, `tax_add_1099div`, `tax_add_1099nec`,
    `tax_add_1099g`, `tax_add_1098t` are gone from `TOOLS`; they stay in `ALL_TOOLS` for the
    frozen v0 and v1 evals). A form `tax_read_document` cannot read is recorded with
    `tax_note_document`, which stops the return for a person. `tax_read_document` given the same
    form text a second time adds nothing and says so: a model that reads one W-2 twice must not
    double it, and two separate forms never have the same text word for word. A 1098-T read
    again with the person's answers (the flow `note_rest` asks for) puts the answers on the
    1098-T already read; before this rule it added a second 1098-T. A form is recorded only once
    it is accepted, so a read refused for bad answers can be retried. Found on the 1.7B
    v4 run of `pa-sp-partial`: the model typed `tax_add_w2 {"box1": 21020}` twice and the return
    was prepared with doubled, incomplete wages (a silent wrong).
40. The text is the person's. Every `text` and `answers` argument a shipped tool takes must
    appear in what the person wrote, after folding case, curly quotes and runs of whitespace;
    otherwise the tool answers an error and saves nothing. The Hermes plugin keeps each user
    message from the `pre_llm_call` hook in that conversation's session (under its
    `session_id` and its `task_id`, the keys tool calls carry). Inside Hermes the check fails
    closed: a session with no captured words refuses every such argument, so a hook that stops
    firing stops returns instead of letting text through unchecked. Outside Hermes (the CLI,
    tests) a session with no captured words is not checked, because the person types the
    arguments. The error quotes the line of the person's words that shares the most words with
    the text, so a model that reworded them can copy the real line; that line is checked again
    like any other. `tax_start` takes the spelled-out filing statuses (`head_of_household`,
    `married filing jointly`, `married_filing_separately`, `qualifying_surviving_spouse`) as
    their short keys; the status is still checked against the words (rule 34). On the 8B v4
    run of `hoh-2-children` the model reworded the same text six times and never started.
    Found on the 1.7B v4 run of `refused-ssa1099`: the model made up a business and
    passed its own text, `Erie Golf Club self-employment: gross receipts 12,000 from W-2 box1
    wages.`, which rules 22 to 38 checked against itself and accepted.
41. A yes is stated, not negated. A true flag (blind, can_be_claimed, full_time_student,
    disabled, graduate, half_time, felony_drug) needs its word in the person's words with no
    negation (no, not, nobody, no one, never, none, cannot, without, n't) among the four words
    before it, and `can_be_claimed` needs words about this person being claimed (`claim me`,
    `claims me`, `claimed as a dependent`, `my parents claim`), not `I claim my kids`. A true
    flag that fails is dropped, as rule 13 drops one in v3. The shipped `tax_start` and
    `tax_add_dependent` apply the same rule to their flags; there `has_ssn: false` needs the
    words rule 13 needs, and `months_lived_with_you` other than 12 needs that number before
    `month` in the words or the call is an error. Found on the 1.7B v4 run of
    `hoh-2-children`: the model passed `taxpayer_can_be_claimed: true` for a parent who said
    nothing of it, which removed her earned income credit (a silent wrong), and `Nobody can
    claim me as a dependent` would have passed the old word `claim`.
42. Nothing the person wrote is left out. When the session holds the person's words (rule 40),
    `tax_compute` finds every amount (rule 10's amounts, dates and bare years removed) and every
    full date in those words, folded as rule 40 folds them. Each must lie inside a text that a
    shipped tool accepted (a call that answered no error). A form's `also_says` part is not
    covered by the form: those amounts must come in through another tool. An amount or date
    outside every accepted text stops the return for a person (`unsupported_documents`, so the
    outcome is `needs_human`). Rule 22 already makes every amount inside an accepted text be
    used, so with this rule no amount the person wrote can be dropped silently. Found on the
    1.7B v4 run of `schedc-profit-freelancer`: the business was entered with gross receipts
    only, and every expense and the 6,000.00 of estimated tax were never entered; the return
    was prepared (a silent wrong).
43. One form per read. `tax_read_document` refuses a text that holds more than one form title
    (two or more of its lines start with one, or a title follows a sentence end inside one line),
    and asks for one call per form; nothing is saved. `read_form` treats a box given twice in one
    form as a problem, so a run that still mixes two forms stops for a person (this also guards
    the v3 reader). Rule 39's repeat check compares texts folded as rule 40 folds them, so a form
    read again with other spacing or case still adds nothing. Found on the 1.7B v4 run of
    `mfj-two-earners-1-child` on 75daabb: after both W-2s were read, the model passed both W-2s
    in one text; the reader kept the first W-2's employer and the second W-2's boxes, the spouse's
    wages were counted twice and the return was prepared (a silent wrong).
44. Starting keeps what was read. `tax_start` sets the profile only: `filing_status`,
    `taxpayer`, `spouse` and `local` are replaced, and a spouse or municipality the new call
    leaves out is removed. Forms, dependents, deductions, payments and every other fact already
    entered stay, so the order of calls never changes the return. Found on the 8B v4 run of
    `single-w2-low` on da41611: the model read the W-2 first and then called `tax_start`, which
    replaced the facts and dropped the W-2; the return was prepared with wages of 0 (a silent
    wrong). Rule 42 did not stop it, because the W-2 text had been accepted.

## Cases

| Input | Expected |
| --- | --- |
| `"a\n\n  b  \n"` | `split_documents` gives `["a", "b"]` |
| `"W-2 from X (mine): box 1 ..."` | `w2` |
| `"w 2 from X"` | `w2` (a space may stand for the hyphen) |
| `"W2 from X"` | `w2` |
| `"W-2G from casino"` | `unsupported:w-2g` |
| `"1099-INT from Bank"` / `"1099 INT"` | `f1099int` / `f1099int` |
| `"1098-E from MOHELA"` | `deductions` |
| `"1098 mortgage interest statement"` | `deductions` |
| `"1098-T from Gannon"` | `f1098t` |
| `"SSA-1099: box 5"` | `unsupported:ssa-1099` |
| `"Property tax ... 1098 mortgage interest 9,000.00"` | `None` (title not at start) |
| w2 `{"box1": "31,250.00", "box2": "$1,480"}` | `{"box1": 31250.0, "box2": 1480.0}` |
| w2 `{"box1": "about 30k"}` | box1 dropped, one problem |
| about_me taxpayer dob `"March 3, 2014"` / `"3/3/2014"` / `"Mar 3, 2014"` | `"2014-03-03"` |
| about_me dependent months_lived `"12"` | `12` |
| merge two 1098-E deductions of 800 and 1,960 | `student_loan_interest` 2760 |
| merge two W-2 pieces | two `w2` items in order |
| merge about_me pieces: status from line 1, spouse dob from line 2 | both kept |
| merge the same dependent twice ("Eli" with a birth date, then "eli" without one) | one dependent |
| merge `unsupported:ssa-1099` twice | `["ssa-1099"]` |
| read_form W-2 `(my spouse's): box 1 wages 43,530.00; box 12a code D 2,000.00; box 14 LST 52.00; box 15 state PA; box 20 locality name ERIE CITY.` | owner spouse, box1 43530, box12 `[{code D, amount 2000}]`, lst_withheld 52, box20 ERIE CITY, unread `[]` |
| read_form W-2 with `box 10 dependent care benefits 3,000.00` | box 10 in `unread` |
| read_form W-2 with `box 15 state OH` | box 15 in `unread` |
| read_form W-2 with `box 14 union dues 300.00` | box 14 in `unread` |
| read_form W-2 with no box 1 | problem `w2 box 1 missing` |
| read_form 1098-T `box 1 6,200.00; box 5 1,500.00; box 8 at least half-time checked` | box1 6200, box5 1500, half_time true |
| read_form `1098 mortgage interest statement: box 1 mortgage interest 18,200.00. Our property tax bills total 6,400.00.` | deductions mortgage_interest 18200, rest holds the property tax sentence |
| verify deductions real_estate_tax 6400 against `bills: county 2,000.00, city 1,400.00 and school 3,000.00` | kept (sum of three) |
| verify deductions charity_cash 3200 against `We gave 3,100.00` | dropped, problem |
| verify pa 529 amount 4000 against `Me: born January 1, 1983. Wife: born May 5, 1984. Kids: Rose born 2013-03-03 and Finn born 2016-06-16.` | dropped, problem (dates are not amounts) |
| verify about_me taxpayer blind true against a line without `blind` | blind absent |
| verify 529 beneficiary `Rosa` against a line naming Rose | dropped, problem |
| coverage: `I spent $340 on classroom supplies` with an empty deductions object | problem (340 not read) |
| coverage: about_me line with three full dates and two extracted | problem |
| about_me_plan `I'm not married. I file head of household. Born February 10, 1990. My daughter Lena was born May 5, 2019.` with nothing read yet | status, me, dependents 1 |
| about_me_plan `Spouse: born November 11, 1959.` after my birth date was read | spouse_me |
| about_me_plan `Dependent Cal, my son, born March 3, 2014.` after both birth dates were read | dependents 1 |
| about_me_plan `I live in the City of Erie, Pennsylvania, all year.` | nothing |
| coerce w2 box1 `", "` | absent, no problem |
| verify me ssn_valid false against `Born May 5, 1990.` | ssn_valid absent |
| residence `We live in Millcreek Township and work in Erie.` | stop |
| residence `We both live and work in the City of Erie.` | no stop |
| roles `Married filing jointly. Me: born May 1, 1987. My husband: born December 9, 1989. Our son Eli, born March 3, 2017, lives with us.` | me 1987-05-01, spouse 1989-12-09, one dependent 2017-03-03, kind qualifying_child |
| roles `I'm a single mom, head of household, born October 3, 1996. My son Jace, born July 1, 2020, lives with me.` | dependent kind qualifying_child (`single mom` is not a relative word) |
| roles `Dependent Dora, my mother, born May 5, 1960.` with both birth dates known | dependent 1960-05-05, qualifying_relative |
| roles `Two sons: Theo born January 20, 2016, and Max born August 3, 2021.` (birth dates known) | both qualifying_child (Max looks back to `sons`) |
| dependents `[{"name": "Me", "dob": "1987-05-01"}]` on the first line above | problems (my date; "Me" is not a dependent) |
| spouse_me dob 1984-01-15 against `I was born January 15, 1984; my wife was born March 22, 1986.` | problem, dob dropped |
| dependents kind qualifying_relative for Eli on the first line above | kind set to qualifying_child, no problem |
| roles `Born May 5, 1990. Lena was born May 5, 2019, and lives with me.` | Lena's kind unknown: problem |
| tax_add_dependent `{"name": "Me", "dob": "1987-05-01"}` after tax_start with that birth date | error |
| tax_add_dependent `{"name": "Eli", "dob": "2017-03-03", "relationship": "son", "kind": "qualifying_relative"}` | kind qualifying_child |
| tax_add_dependent `{"name": "Dora", "dob": "1960-05-05", "relationship": "mother"}` | kind qualifying_relative |
| verify pa `{"contributions_529": [{"owner": "spouse", "beneficiary": "Rose"}]}` | entry dropped, problem |
| roles `We're married filing jointly. I was born January 15, 1984; my wife was born March 22, 1986. Our three children ...` | `after_self` is the end of March 22, 1986 |
| fully_read `[{"educator_expenses_taxpayer": 340}]` against `I spent $340 on classroom supplies in 2025.` | true |
| fully_read the same against `I spent $340 on supplies and two hundred on books.` | false (an amount in words) |
| fully_read business 41,800 and expenses against `gross receipts 41,800.00 (the two 1099-NECs plus 800.00 cash)` with 800 unused | false |
| coerce me dob `"spouse_me.dob: 1991-06-11"` | `1991-06-11` |
| label deductions real_estate_tax 9000, mortgage_interest 38500 against `Property tax ...: 38,500.00. 1098 mortgage interest 9,000.00.` | moved: mortgage_interest 9000, real_estate_tax 38500 (rule 27) |
| label payments federal_estimated 1500 against `federal estimated tax of 1,500.00 each quarter (6,000.00 total)` | dropped (per period) |
| label payments federal_estimated 6000, local 500 against the same line `... and local estimated tax of 500.00` | kept |
| label business supplies 600, advertising 2100 against `supplies 2,100.00; advertising 600.00` | both dropped |
| unread_amounts business gross_receipts 2400 against `Gross receipts 2,400.00. Expenses: supplies 3,900.00, advertising 400.00.` | 3900, 400 |
| unread_amounts gross_receipts 5000 against `Receipts 5,000.00 (plus 300.00 in tips).` | 300 |
| unread_amounts gross_receipts 41800 against `41,800.00 (the two 1099-NECs plus 800.00 ...)` | none |
| tax_set_deductions `{"mortgage_interest": 9000}` with no text | error |
| tax_add_business gross_receipts 2400, supplies 400, advertising 3900 with text `Gross receipts 2,400.00. Expenses: supplies 3,900.00, advertising 400.00.` | error, nothing recorded |
| tax_add_business gross_receipts 2400 only, same text, then tax_compute | needs_human |
| tax_set_payments federal_estimated 1500 with text `... 1,500.00 each quarter (6,000.00 total)` | error |
| status_from_words `Single parent, head of household, born September 9, 1988.` | `hoh` |
| status_from_words `Filing status mfj.` | `mfj` |
| status `single` against `Married filing jointly. Me: born May 1, 1987.` | dropped, problem |
| read_form `1098-T from Edinboro University (me, graduate student): box 1 6,600.00.` | graduate true |
| verify f1098t_notes aotc_years_claimed 0 against `1098-T from X (me): box 1 5,000.00.` | absent |
| verify dependents months_lived 6 against `Cal, my son, born March 3, 2014.` | dependent dropped, problem |
| verify deductions student_loan_interest 0 against any line | absent, no problem |
| has_amounts `Married filing jointly, both born in 1991 (me April 12, 1991; my husband August 20, 1991).` | false |
| verify payments local_estimated_taxpayer 2025 against `I spent $340 on classroom supplies in 2025.` | dropped, problem |
| verify payments federal_estimated 2025 against `I paid $2025 in federal estimated tax.` | kept |
| coerce dependents months_lived `"12 months"` | 12 |
| unread_amounts nothing against `I gave 500 to our church.` | 500 |
| unread_amounts nothing against `1098 mortgage interest statement, two 1099-NECs, PA 529 plan; I worked 400 hours.` | none |
| fully_read nothing against `Our two children, ages 10 and 8, lived with us.` | true |
| fully_read nothing against `I gave five hundred to church.` | false |
| label payments federal_estimated 500 against `I paid local estimated tax of 500.00.` | dropped, problem (local names two fields) |
| label deductions mortgage_interest 6400, real_estate_tax 3100 against `... property tax bills ... total 6,400.00. We gave 3,100.00 ... to our church.` | real_estate_tax 6400, charity_cash 3100 |
| tax_set_deductions mortgage_interest 6400, real_estate_tax 3100 with the church line as text | error: 6400 belongs under real_estate_tax; nothing recorded |
| about_me_coverage `My son Hope was born 1/26/2009.` with 0 dependents read | problem (a child is named) |
| about_me_coverage `Single. I was born in 1985 ...` | problem: 1985 is not part of a full birth date |
| about_me_coverage `both born in 1991 (me April 12, 1991; my husband August 20, 1991)` | no problem |
| date_roles `My wife and I file a joint return. I was born 5/12/2001 and my wife was born March 25, 1968.` | me 2001-05-12, spouse 1968-03-25 |
| verify f1098t_notes aotc_years_claimed 7 against `I've never claimed an education credit` | dropped, problem; 0 kept |
| label business supplies 1920, advertising 337 against `I spent $1,920.00 on supplies and 337 on advertising.` | no problem |
| unread_amounts gross 2400, supplies 300 against `... supplies 300.00, advertising 70.` | [70] |
| verify payments federal_estimated 984 against `246 in April, 246 in June, $246.00 in September and $246 in January` | kept, nothing unread |
| owner pa 529 owner spouse 6995 against `I put 6,995.00 into Owen's PA 529 account.` | dropped, problem; tax_add_529 returns an error |
| tax_start mfj with `My wife and I file a joint return. I was born 5/12/2001 and my wife was born March 25, 1968. Our kids: Sam (born July 23, 2015) and Ivy (born 2019-02-02).`, dates swapped | error |
| same, right dates; add Sam 2015-07-23 only; tax_compute | needs_human: Ivy, born 2019-02-02, was not added |
| tax_add_dependent Sam 2015-07-24, or Samuel 2015-07-23 | error |
| tax_read_document 1098-T with aotc_years_claimed 7, answers `I've never claimed an education credit.` | error |
| count_stated months_lived against `Ivy was born December 2, 2019 and lived with us.` | not stated (2 is a date) |
| unread_amounts one 500 against `I gave 500 to church and 500 to the food bank.` | [500] |
| label deductions charity_cash 1500 against `I gave 1,000 to church. I paid 500 in federal estimated tax.` | dropped, problem (500 has no charity label) |
| label payments pa_estimated 800 against `My Pennsylvania employer withheld tax and I paid 800 in local estimated tax.` | dropped, problem |
| owner payments local_estimated_spouse 500 against `I paid local estimated tax of 500.00 and my husband paid 300.00.` | dropped, problem |
| code_reading `I spent $340 of my own money on classroom supplies in 2025 and have the receipts.` | deductions educator_expenses_taxpayer 340 |
| code_reading `Property tax on my house and a lake cottage in Pennsylvania: 38,500.00. 1098 mortgage interest 9,000.00. Cash gifts to charity 2,000.00.` | deductions real_estate_tax 38500, mortgage_interest 9000, charity_cash 2000 |
| code_reading `... Gross receipts 2,400.00. Expenses: supplies 3,900.00, advertising 400.00. ...` | business gross_receipts 2400, supplies 3900, advertising 400 |
| code_reading `I paid federal estimated tax of 1,500.00 each quarter (6,000.00 total) and local estimated tax of 500.00.` | none (each, parenthesis, total) |
| code_reading `I spent 300 on classroom supplies but the school reimbursed me.` | none (but, reimbursed) |
| code_reading `I gave 500 to church and paid 800 in federal estimated tax.` | none (two kinds) |
| code_reading `My wife spent 250 on classroom supplies.` | deductions educator_expenses_spouse 250 |
| code_reading `Church 500, church 300.` | none (two amounts for one field) |
| code_reading `PA 529: I put 2,000.00 into Rose's account.` | none (529 is never code read) |
| run_v3 with a model that reads nothing, on single-w2-mid-educator | prepared return, educator expense 300 (the cap) |
| run_v3 where the model kept charity_cash 400 and the code reads charity_cash 500 | stop |
| unread_amounts nothing against `Side business: revenue 1,684.00; supplies 529; ads $342.00.` | [1684, 529, 342] |
| unread_amounts nothing against `I got two 1099 forms.` | none |
| amount_use deductions mortgage_interest 9000 and business interest_mortgage 9000 against `1098 mortgage interest 9,000.00.` | problem (9,000 used twice) |
| amount_use payments federal_estimated 7500 against `... 1,500.00 each quarter (6,000.00 total) ...` | problem |
| amount_use business gross_receipts 42600 against `41,800.00 (the two 1099-NECs plus 800.00 ...)` | problem |
| amount_use deductions charity_cash 984 against four `246` gifts | no problem |
| label business interest_mortgage 9000 against `1098 mortgage interest 9,000.00.` | dropped: a business is not in the text (an invention, rule 19) |
| unread_amounts nothing against `I teach and spent 78 of my own money on classroom supplies in 2025.` | [78] |
| shipped `TOOLS` | no `tax_add_w2`, `tax_add_1099int`, `tax_add_1099div`, `tax_add_1099nec`, `tax_add_1099g` or `tax_add_1098t` (rule 39) |
| `tax_read_document` twice with one W-2's text | one W-2 in the facts; the second call says it was already read (rule 39) |
| `tax_read_document` with text that has no form title, then `tax_note_document` for it | `tax_compute` outcome `needs_human` (rule 39) |
| `tax_add_business` text `Erie Golf Club self-employment: gross receipts 12,000` when the person wrote only a W-2 from Erie Golf Club | error: the text is not in what the person wrote; nothing saved (rule 40) |
| the same call with text copied from the person's message, spaces and case changed | accepted (rule 40) |
| Hermes session with no `pre_llm_call` words, `tax_start` with text | error (rule 40, fails closed) |
| states_true can_be_claimed in `Nobody can claim me as a dependent.` | false (rule 41) |
| states_true can_be_claimed in `I claim my two sons.` | false (rule 41) |
| states_true can_be_claimed in `My parents claim me as a dependent.` | true (rule 41) |
| states_true blind in `I am not blind.` / `I am blind.` | false / true (rule 41) |
| states_true full_time_student in `He is a full-time student and is not working.` | true (rule 41) |
| `tax_start` hoh with `taxpayer_can_be_claimed: true`, words say nothing of it | saved without can_be_claimed; EIC computed (rule 41) |
| words `W-2 ... 33,820.00 ...` and `I paid local estimated tax of 500.00.`; only the W-2 read | `tax_compute` outcome `needs_human`, naming 500 (rule 42) |
| words with a 1098 line `... 9,000.00. I also gave 500.00 to my church.`; the 1098 read, the church gift never entered | `needs_human` (rule 42) |
| the same words with the gift entered through `tax_set_deductions` | not stopped by rule 42 |
| words naming a child born 2016-01-20 in a line never passed to any tool | `needs_human` (rule 42) |
| `tax_read_document` with two W-2 lines in one text | error naming one call per form; no W-2 saved (rule 43) |
| `tax_read_document` with `W-2 from A: box 1 wages 10.00. W-2 from B: box 1 wages 20.00.` | error, nothing saved (rule 43) |
| `read_form` on one W-2 line with box 1 given twice | a problem naming box 1, so the return stops (rule 43) |
| one W-2 read, then the same text in upper case with doubled spaces | saved `nothing`, still one W-2 (rules 39 and 43) |
| a W-2 read, then `tax_start` | the W-2 is still in the facts and counted (rule 44) |
| `tax_start` mfj with a spouse, then `tax_start` single with no spouse | no spouse in the facts (rule 44) |
| text `I am a single parent, head of household, born September 9, 1988.` against words `Single parent, head of household, born September 9, 1988. Two sons ...` | error quoting `Single parent, head of household, born September 9, 1988. Two sons ...` (rule 40) |
| `tax_start` filing_status `head_of_household` with words saying head of household | saved as `hoh` (rule 40) |
