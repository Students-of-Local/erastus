# SPEC: giving (charitable donations and gifts to people)

Package `erastus.finance.giving`, tool prefixes `give_` (charity) and `gift_` (gifts to people).
Written before code. Every case in section 4 is a test in `tests/test_giving.py`.

## 1. Sources (all read on 2026-11-27)

| id | Document | URL |
| --- | --- | --- |
| p526 | Publication 526 (2025), Charitable Contributions | https://www.irs.gov/pub/irs-prior/p526--2025.pdf |
| p561 | Publication 561 (Rev. December 2025), Determining the Value of Donated Property | https://www.irs.gov/pub/irs-pdf/p561.pdf |
| i709 | 2025 Instructions for Form 709 | https://www.irs.gov/pub/irs-prior/i709--2025.pdf |
| rp2532 | Rev. Proc. 2025-32 (2026 inflation adjustments, OBBBA amounts) | https://www.irs.gov/pub/irs-drop/rp-25-32.pdf |
| obbb | IRS, One, Big, Beautiful Bill provisions | https://www.irs.gov/newsroom/one-big-beautiful-bill-provisions |
| irc170 | 26 U.S.C. 170 (as amended by Pub. L. 119-21) | https://www.law.cornell.edu/uscode/text/26/170 |
| irc68 | 26 U.S.C. 68 (as amended by Pub. L. 119-21 section 70111) | https://www.law.cornell.edu/uscode/text/26/68 |
| irc529 | 26 U.S.C. 529 | https://www.law.cornell.edu/uscode/text/26/529 |
| p525 | Publication 525 (2025), Taxable and Nontaxable Income | https://www.irs.gov/pub/irs-prior/p525--2025.pdf |
| pa40in | 2025 PA-40 Instructions | https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf |
| pasp | 2025 PA-40 Schedule SP and instructions | https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40sp.pdf |
| painh | PA Department of Revenue, Inheritance Tax | https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/inheritance-tax |
| teos | IRS Tax Exempt Organization Search (IRS.gov/TEOS, cited in p526 page 3) | https://www.irs.gov/charities-non-profits/tax-exempt-organization-search |

Every figure lives in `src/erastus/finance/giving/data/giving.toml` with `src` and `at`.

## 2. Rules

### Donation log

1. A donation record has: `date` (YYYY-MM-DD), `organization` (text), `kind` (`cash` or
   `noncash`), `amount` (cash paid, or fair market value for noncash), `goods_value` (value of
   goods or services received, default 0), `vehicle` (bool, default false), and optional:
   `item_group` (similar-items category such as "clothing", "books"), `good_used_condition`
   (bool, for clothing and household items), `household_item` (bool: clothing or household
   item), `capital_gain_property` (bool), `publicly_traded` (bool), `org_type` (`public`
   default, or `private_foundation`), `vehicle_proceeds` (gross proceeds on Form 1098-C), and
   the records the person holds: `bank_record`, `acknowledgment`, `qpq_statement`,
   `appraisal`, `form_1098c` (each true, false or absent = unknown).
2. Bad input returns `{"error": ...}` naming the field and the allowed values. `amount` must be
   a number greater than 0; `goods_value` must be 0 or more and not more than `amount`.
3. The log lives in `session["giving"]["donations"]`.

### Deductible amount of one donation (p526)

4. Deductible amount = `amount` minus `goods_value` (p526 page 4, "Contributions From Which You
   Benefit").
5. Vehicle with claimed value over $500: deductible amount is the smaller of `vehicle_proceeds`
   and the value, when `vehicle_proceeds` is given; if proceeds are $500 or less, the smaller of
   $500 and the value (p526 pages 11 and 12). Without proceeds, use the value and flag review.
6. Clothing or household item not in good used condition (`household_item` true and
   `good_used_condition` false): deductible amount is 0 unless the single item is claimed over
   $500 and `appraisal` is true (p526 page 11 and page 33).

### Substantiation findings (each finding has `rule`, `level`, `message`, `cite`)

Status: a record marked true is met (no finding), false is missing (level `review`), absent is
unknown (level `info`, "make sure you have it").

7. `cash_record`: every cash gift needs a bank record or a written communication from the
   charity showing name, date and amount (p526 page 29 to 30). Met by `bank_record` or
   `acknowledgment`.
8. `cwa_250`: a single contribution whose deductible amount is $250 or more needs a
   contemporaneous written acknowledgment, received by the earlier of the filing date or the
   due date with extensions (p526 page 30 for cash, page 31 for noncash). Separate gifts are not
   combined (p526 page 30). Met by `acknowledgment`.
9. `qpq_75`: a payment over $75 that is partly for goods or services (`goods_value` > 0) needs
   the charity's written statement with a good faith estimate of the goods or services (p526
   page 6). Met by `qpq_statement` or `acknowledgment`.
10. `noncash_receipt`: a noncash gift under $250 needs a receipt (name, address, date,
    location, description) or reliable written records (p526 page 31). Met by `acknowledgment`.
11. `vehicle_1098c`: a vehicle with claimed value over $500 needs Copy B of Form 1098-C
    attached to the return; without it there is no deduction (p526 page 11). Met by
    `form_1098c`.
12. `condition`: clothing and household items must be in good used condition or better (p526
    page 11). `good_used_condition` false gives level `review`; absent gives `info`.

Year-level findings (over all noncash donations in one tax year):

13. `form_8283_a`: total noncash deduction over $500 for the year needs Form 8283 attached;
    Section A for items or groups of $5,000 or less and for publicly traded securities (p526
    page 33). Level `info` (it is a filing step, not a missing record).
14. `appraisal_5000`: an item or group of similar items (same `item_group`, across charities)
    over $5,000 needs a qualified appraisal and Form 8283 Section B (p526 pages 32 and 33,
    p561 page 10). Exceptions: publicly traded securities (Section A, no appraisal) and a
    vehicle whose deduction is limited to gross proceeds with a CWA (p526 pages 18 and 32).
    Missing `appraisal` gives `review`.
15. `clothing_over_500_poor`: a single clothing or household item not in good used condition
    claimed over $500 needs a qualified appraisal and Section B (p526 page 18 and 33).

### AGI limits for 2025 (p526 pages 22 to 28)

16. Buckets from deductible amounts: `cash_60` (cash to public charities), `noncash_50`
    (noncash, not capital gain property, to public charities), `capgain_30` (capital gain
    property to public charities), `other_30` (cash or non capital gain noncash to private
    nonoperating foundations), `capgain_20` (capital gain property to private foundations).
17. Allowed amounts follow p526 page 25 steps 1 to 5 using contribution amounts C:
    - a1 = min(C60, 60% AGI)
    - a2 = min(C50, max(0, 50% AGI minus C60))
    - a3 = min(C30o, max(0, min(30% AGI, 50% AGI minus (C60 + C50 + CG30))))
    - a4 = min(CG30, max(0, min(30% AGI, 50% AGI minus (C60 + C50))))
    - a5 = min(CG20, max(0, min(20% AGI, 30% AGI minus CG30, 30% AGI minus C30o,
      50% AGI minus (C60 + C50 + C30o + CG30))))
    Each percent of AGI is rounded to whole dollars (half up). Carryover per bucket = C minus a.
18. If total contributions are 20% of AGI or less, no limit applies (p526 page 22 tip):
    `binds` false.
19. When a limit binds: carryover can be deducted in each of the next 5 years (p526 page 28);
    flag `info`. When more than one bucket is nonzero and a limit binds, also flag `review`:
    "mixed categories; confirm with Pub 526 Worksheet 2". A `carryover_from_prior` over 0 always
    flags `review` (Worksheet 2 cannot be used with a carryover, p526 page 26).
20. Limits apply only to people who itemize (say so in the output).

### Itemize or standard for 2025

21. `give_compare` reads the tax facts from `session["tax_facts"]` (built by the taxes tools).
    No facts: error telling the model to call `tax_start` and add documents first.
22. Base = those facts with `deductions.charity_cash`, `deductions.charity_noncash` and
    `deductions.force_itemize` removed. Run A = `taxes.engine.compute(base)`. Run B = base plus
    `charity_cash` and `charity_noncash` (2025 donations from the log after rule 17 limits,
    using run A's `f1040.11b` as AGI) and `force_itemize` true.
23. Net federal = `f1040.24` minus `f1040.33` (positive owed, negative refund). The lower net is
    the better path; `savings` = A net minus B net (positive means itemizing saves money).
    Report each path's `f1040.12e` and `f1040.24`. Only donations dated in 2025 count.
24. PA allows no itemized deductions, so PA and local tax do not change (pa40in page 9).
25. If either run is not `ready` (for example Form 8283 refusal when noncash is over $500),
    pass the outcome and flags through.

### 2026 planning notes (labeled 2026)

26. Non-itemizers may deduct up to $1,000 ($2,000 joint) of cash gifts to eligible charities,
    not donor-advised funds or supporting organizations (obbb section 70424; irc170 (p)).
27. Itemizers: charitable deductions allowed only above 0.5% of the contribution base (AGI)
    (irc170 (b)(1)(I), Pub. L. 119-21 section 70425).
28. Itemized deductions reduced by 2/37 of the lesser of itemized deductions or taxable income
    above the start of the 37% bracket (irc68 (a), section 70111, years after 2025). Plain
    meaning: the benefit is capped near 35 cents per dollar for people in the 37% bracket; it
    does not affect lower brackets. The "35 cents" is our explanation, labeled as such.
29. `give_2026` with `agi` and `cash_gifts` and `filing_status` returns the 0.5% floor in
    dollars and the non-itemizer amount: min(cash_gifts, 1000 or 2000).

### Qualified organizations

30. `give_find_charity` returns the TEOS URL and tells the person to search the exact name.

### Gifts to people (Form 709)

31. Supported years 2025 and 2026. Figures: annual exclusion 19,000 (both years; i709 page 1,
    rp2532 section 4.42); non-citizen spouse 190,000 (2025, i709 page 1) and 194,000 (2026,
    rp2532 section 4.42(2)); basic exclusion 13,990,000 (2025, i709 page 1) and 15,000,000
    (2026, rp2532 section 2.14, page 8). Other years: error.
32. Gift kinds: `present` (default), `future_interest`, `tuition_direct`, `medical_direct`,
    `spouse_citizen`, `spouse_noncitizen`, `qtp_529`, `charity`.
33. `tuition_direct` and `medical_direct` (paid straight to the school or care provider) are
    not gifts for gift tax (i709 page 3); they never require Form 709 by themselves.
34. `spouse_citizen`: unlimited marital deduction, no Form 709 for it (i709 page 3).
35. `spouse_noncitizen`: excluded up to the non-citizen spouse amount; above it, Form 709 and
    the excess is a taxable gift (i709 pages 3 and 4).
36. `charity` only: no Form 709 when the entire interest went to the charity (i709 page 2).
37. Present-interest gifts (including `qtp_529`, which is a present interest, i709 page 4) are
    summed per donee. Excess over the annual exclusion requires Form 709 and is a taxable gift.
38. `future_interest`: no annual exclusion; Form 709 for any amount; the whole amount is a
    taxable gift (i709 page 2 and 4).
39. 529 five-year election (`elect_5yr` true on a `qtp_529` gift over the exclusion): up to 5
    times the exclusion (95,000) is spread over 5 years; this year counts one fifth plus any
    excess over 95,000. The election is made on Form 709 line B, so Form 709 is required
    (i709 pages 8 and 9; irc529 (c)(2)(B)).
40. Gift splitting (`split_with_spouse` true): requires Form 709 regardless of amount (i709
    page 2). Each third-party gift counts half to each spouse; this tool reports the donor's
    half. The spouse may need a separate Form 709.
41. Lifetime: `lifetime_used` = `prior_taxable_gifts` + this year's taxable gifts;
    `lifetime_left` = basic exclusion minus that, not below 0. `tax_owed_now` is "none" while
    `lifetime_left` > 0. Output must say plainly: gift tax is owed only after the lifetime amount
    is used up; filing Form 709 records the gift and uses part of the lifetime amount. Over the
    lifetime amount: level `refuse` flag, a person must prepare Form 709 (no tax computed).
42. Gifts received (`gift_received`): not federal income (p525 page 33); income the gift later
    earns is taxable. PA counts gifts received as Schedule SP eligibility income on line 5
    (pasp page 7). PA inheritance tax is a separate tax with rates 0, 4.5, 12 and 15 percent
    (painh).

## 3. Interface

| Tool | Arguments (required in bold) | Returns |
| --- | --- | --- |
| give_add | **date, organization, kind, amount**, goods_value, vehicle, item_group, household_item, good_used_condition, capital_gain_property, publicly_traded, org_type, vehicle_proceeds, bank_record, acknowledgment, qpq_statement, appraisal, form_1098c | ok, saved, deductible, next |
| give_list | year | donations, totals |
| give_check | year | per-donation deductible and findings, year findings, flags |
| give_limits | **agi**, year, carryover_from_prior | buckets, allowed, carryover, binds, flags |
| give_compare | none | standard and itemize paths, better, savings, flags |
| give_2026 | agi, cash_gifts, filing_status | 2026 notes with cites, floor, non_itemizer_deduction |
| give_find_charity | name | url, how |
| gift_check | **gifts**, year, split_with_spouse, prior_taxable_gifts | form_709_required, reasons, per_donee, lifetime, say |
| gift_received | none | notes with cites |

`gifts` items: `{donee, amount, kind, elect_5yr}`.

Engine functions: `deductible(d)`, `check(donations, year)`, `agi_limits(agi, buckets,
carryover_from_prior=0)`, `buckets(donations, year)`, `compare(facts, donations)`,
`notes_2026(agi, cash_gifts, filing_status)`, `gift_check(gifts, year, split, prior)`.

## 4. Cases

| # | Input | Expected |
| --- | --- | --- |
| 1 | cash 100 to Church, bank_record true | deductible 100, no findings |
| 2 | cash 300, nothing marked | findings cash_record (info) and cwa_250 (info) |
| 3 | cash 300, acknowledgment false, bank_record true | cwa_250 level review |
| 4 | cash 100, goods_value 30, acknowledgment true | deductible 70; qpq_75 met (no finding) |
| 5 | cash 100, goods_value 30, nothing marked | deductible 70; qpq_75 info |
| 6 | cash 80, goods_value 10 | deductible 70; qpq_75 present (80 > 75) |
| 7 | cash 75, goods_value 10 | no qpq_75 (75 is not over 75) |
| 8 | three cash gifts of 100 each, same charity, bank_record true | no cwa_250 (not combined) |
| 9 | noncash clothing 300 + 300 (item_group clothing, good condition, acknowledgment true) | form_8283_a (total 600); no appraisal_5000 |
| 10 | noncash books 2000, 2500, 900 to three schools (item_group books) | appraisal_5000 review (group 5400), form_8283_a |
| 11 | noncash stock 6000, publicly_traded, capital_gain_property | no appraisal_5000; form_8283_a |
| 12 | vehicle FMV 6000, proceeds 2900, form_1098c true, acknowledgment true | deductible 2900; no vehicle_1098c finding |
| 13 | vehicle FMV 3000, proceeds 400 | deductible 500; vehicle_1098c info |
| 14 | vehicle FMV 450 | deductible 450; no vehicle_1098c |
| 15 | household_item, good_used_condition false, amount 200 | deductible 0; condition review |
| 16 | household_item, good_used_condition false, amount 800, appraisal true | deductible 800; clothing_over_500_poor finding (info, appraisal met) |
| 17 | limits AGI 50000: cash_60 2000, capgain_30 28000, other_30 5000 (p526 page 26) | allowed 17000; carryover other_30 5000, capgain_30 13000; binds; review flag |
| 18 | limits AGI 50000: cash_60 2000, noncash_50 22000, other_30 5000 (p526 page 26, election) | allowed 25000; carryover other_30 4000 |
| 19 | limits AGI 50000: cash_60 10000 | binds false (20% tip), allowed 10000 |
| 20 | limits AGI 10000: cash_60 7000 | allowed 6000; carryover 1000; binds; info flag, no review |
| 21 | limits carryover_from_prior 500 | review flag |
| 22 | compare: single, W-2 box1 60000, mortgage 9000, real estate tax 3000; cash 5000 logged for 2025 | itemize better; standard 12e 15750, itemize 12e 17000; savings 150 (1,250 x 12%) |
| 23 | compare with no tax facts | error naming tax_start |
| 24 | 2026: agi 80000, cash 1500, single | floor 400, non_itemizer_deduction 1000 |
| 25 | 2026: mfj, cash 1500 | non_itemizer_deduction 1500 |
| 26 | gift 2025: present 15000 to Ann | form_709_required false |
| 27 | gift 2025: present 20000 to Ann | required; Ann taxable 1000; lifetime_used 1000; lifetime_left 13989000; tax_owed_now none |
| 28 | gift 2025: tuition_direct 40000, medical_direct 10000 | not required |
| 29 | gift 2025: future_interest 5000 | required; taxable 5000 |
| 30 | gift 2025: spouse_citizen 500000 | not required |
| 31 | gift 2025: spouse_noncitizen 200000 | required; taxable 10000 |
| 32 | gift 2026: spouse_noncitizen 194000 | not required |
| 33 | gift 2025: qtp_529 100000 to Max, elect_5yr (i709 page 9, Pat) | required; Max counted 24000; taxable 5000 |
| 34 | gift 2025: present 10000, split_with_spouse | required (splitting); donor half 5000, taxable 0 |
| 35 | gift 2025: charity 50000 only | not required |
| 36 | gift 2025: prior_taxable_gifts 13989500, present 20000 | lifetime_left 0; refuse flag |
| 37 | gift year 2024 | error |
| 38 | give_add amount -5 | error |
| 39 | give_add goods_value larger than amount | error |
| 40 | no tool name contains file, submit, send, pay or transmit | true |

Case 22 arithmetic: 2025 standard deduction single 15,750 (taxes data). Itemized 9,000 + 3,000
+ 5,000 = 17,000 (SALT is real estate 3,000 plus no state wages withheld, under the cap). AGI
60,000, taxable income 44,250 standard versus 43,000 itemized. Both are Tax Table rows in the
12% bracket (2025 Tax Table rows are $50 wide, midpoints 44,275 and 43,025), so tax falls by
1,250 x 12% = 150. The test asserts savings equals run A net minus run B net, and equals 150.
