# SPEC: aid (student aid and Pennsylvania benefits)

Package `erastus.finance.aid`, tool prefix `aid_`, toolset `erastus-aid`, session key `aid`.
Every case in section 4 is a test in `tests/test_aid.py`; each test docstring starts with its
case id and names the document and page.

The skill estimates and explains. No tool applies for, sends or submits anything, and no tool says
anyone qualifies.

## 1. Sources (all read on 2026-11-27)

| id | Document | URL | Backs |
| --- | --- | --- | --- |
| sai2627 | 2026-27 SAI and Pell Grant Eligibility Guide (v1.1) | https://fsapartners.ed.gov/sites/default/files/2025-06/202627StudentAidIndexSAIandPellGrantEligibilityGuide.pdf | 2026-27 Formulas A, B, C, tables, payroll examples |
| sai2728 | 2027-28 SAI and Pell Grant Eligibility Guide (June 2026) | https://fsapartners.ed.gov/sites/default/files/2026-06/2728StudentAidIndexSAIandPellGrantEligibilityGuide.pdf | 2027-28 Formulas A, B, C, tables, Table 10/11 exemplar, Pell indicator steps |
| gen2601 | DCL GEN-26-01, 2026-27 Pell maximum and minimum | https://fsapartners.ed.gov/knowledge-center/library/dear-colleague-letters/2026-01-30/2026-27-federal-pell-grant-maximum-and-minimum-award-amounts | Max Pell 7,395, min 740 |
| avg2627 | 2026-27 FSA Handbook, AVG chapter 3 | https://fsapartners.ed.gov/sites/default/files/2026-2027/2026-2027_Federal_Student_Aid_Handbook/_knowledge-center_fsa-handbook_2026-2027_application-and-verification-guide_ch3-student-aid-index-sai-and-pell-grant-eligibility.pdf | Asset exemption, Pell schedule rules |
| fafsa2627 | 2026-27 FAFSA form | https://studentaid.gov/sites/default/files/2026-27-fafsa-form.pdf | 2026-27 dates, PA deadlines |
| fafsa2728 | 2027-28 FAFSA form | https://studentaid.gov/sites/default/files/2027-28-fafsa-form.pdf | 2027-28 dates, PA deadlines, tax question lines, consent |
| fr_fafsa2627 | FR 2026-12462, 2026-27 FAFSA deadline dates (91 FR 37096) | https://www.federalregister.gov/documents/full_text/text/2026/06/22/2026-12462.txt | 2026-27 corrections deadline |
| ea_beta2728 | FSA EA, 2027-28 FAFSA beta plan (Sept. 23, 2026 update) | https://fsapartners.ed.gov/knowledge-center/library/electronic-announcements/2026-07-21/2027-28-fafsa-beta-testing-plan-updated-sept-23-2026 | 2027-28 form open to the public |
| fsa_id | StudentAid.gov account (FSA ID) | https://studentaid.gov/fsa-id/create-account/launch | Checklist link |
| fafsa_online | Online FAFSA | https://studentaid.gov/h/apply-for-aid/fafsa | Checklist link |
| studentaid_scholarships | Finding and Applying for Scholarships | https://studentaid.gov/understand-aid/types/scholarships | Scholarship pointer |
| careeronestop_scholarships | CareerOneStop Scholarship Finder | https://www.careeronestop.org/Toolkit/Training/find-scholarships.aspx | Scholarship pointer (unverified: page did not load) |
| fpg_aspe | HHS ASPE, Poverty Guidelines | https://aspe.hhs.gov/topics/poverty-economic-mobility/poverty-guidelines | Index of the guidelines |
| fpg2026 | FR 2026-00755 (91 FR 1797) | https://www.federalregister.gov/documents/full_text/text/2026/01/15/2026-00755.txt | 2026 FPG, three tables |
| fpg2025 | FR 2025-01377 | https://www.federalregister.gov/documents/full_text/text/2025/01/17/2025-01377.txt | 2025 FPG (2027-28 SAI) |
| fpg2024 | FR 2024-00796 (89 FR 2961) | https://www.federalregister.gov/documents/full_text/text/2024/01/17/2024-00796.txt | 2024 FPG (2026-27 SAI) |
| wic2627 | FR 2026-08323 (91 FR 23050) | https://www.federalregister.gov/documents/full_text/text/2026/04/29/2026-08323.txt | WIC 185% limits |
| meals2627 | FR 2026-06842 (91 FR 17933) | https://www.federalregister.gov/documents/full_text/text/2026/04/09/2026-06842.txt | School meals method (130% and 185%) |
| fns_snap | USDA FNS, SNAP Eligibility | https://www.fns.usda.gov/snap/recipient/eligibility | SNAP Table 1, deductions, Table 3 example, elderly/disabled net rule |
| pa_snap | PA DHS, SNAP Income Limits | https://www.pa.gov/agencies/dhs/resources/snap/snap-income-limits | PA SNAP gross guideline |
| pa_snap_release | PA DHS newsroom, SNAP annual adjustment | https://www.pa.gov/agencies/dhs/newsroom/increases-to-snap-benefit-amounts-following-annual-adjustment | 200% FPIG label |
| pa_fpig | PA DHS, Federal Poverty Income Guidelines | https://www.pa.gov/agencies/dhs/resources/data-reports/federal-poverty-income-guidelines | PA SNAP table, Medicaid children and adult limits |
| pa_chip | PA CHIP Income Guidelines Chart | https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/chip/eligibility-and-benefits/documents/chip-income-guideline-chart.pdf | CHIP bands, premiums, chart example |
| pa_liheap | PA DHS, Apply for LIHEAP | https://www.pa.gov/services/dhs/apply-for-the-low-income-home-energy-assistance-program-liheap | LIHEAP limits and season |
| compass | PA COMPASS | https://www.compass.dhs.pa.gov/home/#/ | Apply link for SNAP, LIHEAP, Medicaid, CHIP |
| pheaa_grant | PHEAA, PA State Grant Program | https://www.pheaa.org/grants/state-grant-program/ | Requirements, GrantUs |
| pheaa_release | PHEAA press release, July 30, 2026 | https://www.pheaa.org/documents/press-releases/ph/073026.pdf | 2026-27 maximum 6,000 |
| ftc_scholarship | FTC, How To Avoid Scholarship and Financial Aid Scams | https://consumer.ftc.gov/articles/how-avoid-scholarship-and-financial-aid-scams | Scam signs |
| ftc_grants | FTC, Government Grant Scams | https://consumer.ftc.gov/articles/government-grant-scams | Scam signs |
| ftc_report | ReportFraud.ftc.gov | https://reportfraud.ftc.gov/ | Where to report |
| fns_wic | USDA FNS, WIC Eligibility | https://www.fns.usda.gov/wic/applicant-participant/eligibility | WIC rules, apply text |
| fns_wic_tool | USDA FNS, WIC Eligibility Tool | https://www.fns.usda.gov/wic/eligibility-tool | WIC apply link |
| fns_meals_apply | USDA FNS, applying for school meals | https://www.fns.usda.gov/cn/applying-free-and-reduced-price-school-meals | School meals apply link |

Figures live in `src/erastus/finance/aid/data/*.toml`, each table with `src` and `at`.

## 2. Rules

### SAI (Rules 1 to 27)

1. Award years are `2026-27` (2024 tax year, 2024 FPG) and `2027-28` (2025 tax year, 2025 FPG).
   Any other year returns `{"error": ...}`.
2. Rounding: each intermediate is rounded to three decimals, then to a whole dollar, half away
   from zero (guide, Notes for Calculating the SAI: 11.549 -> 12, -11.449 -> -11).
3. Poverty lookup: the printed value for sizes 1 to 8, then the printed add-on per extra person.
   Alaska and Hawaii use their own tables; every other state uses the 48-state table.
4. The SAI is never below -1,500 or above 999,999.
5. Total income per contributor is AGI plus untaxed income (IRA and pension distributions less
   rollovers, tax-exempt interest, IRA deductions, foreign income exclusion) less allowances as
   each formula's worksheet lists them.
6. Payroll tax allowance: HI and OASDI are figured per filer at three decimals, added, and the sum
   is rounded once. When two contributors both file MFJ, their earnings are added and taxed once
   at the MFJ thresholds. Each other filer uses their own status (Table A1 examples).
7. Income protection allowance from Tables A2, B2 and C3 by family size and marriage.
8. Employment expense allowance: dependent parents and married independents 35% of the lower
   earner up to the cap; Formula C single parents 35% of earnings up to the cap.
9. Net worth: cash, investments, and the business and farm net worth after Table A3/B2/C4 bands.
   The AAI contribution uses Table A5/C6 bands.
10. Formula A (dependent students) runs worksheet lines 1 to 37.
11. Formula B (independent, no dependents other than a spouse).
12. Formula C (independent, with dependents other than a spouse).
13. Assumed minimum family size (Table 4): dependent married 3, unmarried 2; independent married
    2, unmarried 1.
14. Has dependents other than a spouse (Table 7): married and family size 3 or more, or unmarried
    and family size 2 or more.
15. Single parent (Table 8): unmarried, and files HoH or QSS or got the EITC. An independent student
    must also have dependents.
16. Every Pell threshold is the FPG times a percent, rounded to a whole dollar before comparing.
17. Maximum Pell indicator (Step 1): 1 when every contributor is a non-filer (SAI -1,500); 2 when a
    single parent has AGI plus foreign exclusion above 0 and at or under 225% FPG; 3 for others at
    or under 175%. With 2 or 3, SAI = min(calculated, 0).
18. Minimum Pell indicator (Step 3): dependent at or under 325% (single parent) or 275%;
    independent at or under 400% (single parent), 350% (parent) or 275% (not a parent).
19. Assets are not counted when the family has maximum Pell, got a listed means-tested benefit, or
    has AGI under 60,000 with no Schedule A, B, D, E, F or H and Schedule C within 10,000 (AVG
    2026-27 ch. 3). For 2027-28 the AGI branch gives a review flag, because only the 2026-27 AVG
    states it.
20. Pell 2026-27 (GEN-26-01): maximum 7,395, minimum 740.
21. Maximum Pell indicator or SAI at or under 0 gets the maximum.
22. SAI at or under maximum minus minimum (6,655) gets maximum minus SAI, rounded to the nearest 5.
23. Otherwise the minimum Pell indicator with SAI under twice the maximum (14,790) gets the
    minimum; everyone else gets 0.
24. No 2027-28 maximum is published, so 2027-28 Pell gives a review flag and no award.
25. `aid_sai_compute` returns `sai`, `formula` (A, B, C or none), `lines`, both indicators and
    their threshold lines, `assets_counted`, `pell` and `flags`, and always calls the result an
    estimate.
26. Dependency (Appendix B): born before Jan. 1, 2003 (2026-27) or Jan. 1, 2004 (2027-28), or any
    yes to the listed questions, makes the student independent. Unusual circumstances gives
    `provisionally_independent`; only the aid office decides.
27. `aid_sai_from_taxes` reads `session["tax_facts"]`, runs the taxes engine without changing it,
    and maps the 2025 return to 2027-28 FAFSA questions: AGI 1040 line 11a; income earned from work
    1z + Schedule 1 lines 3 and 6 (negatives as 0); tax paid line 24 (floor 0); tax-exempt interest
    2a; untaxed IRA 4a - 4b; untaxed pension 5a - 5b; IRA deductions Schedule 1 lines 16 + 20;
    education credits Schedule 3 line 3 + line 29; EITC line 27a > 0; Schedule C Schedule 1 line 3;
    foreign exclusion Schedule 1 line 8d. The result is labeled "2025 tax return data for the
    2027-28 FAFSA". A 2026-27 case returns an error.

### Benefit screener (Rules 30 to 38)

30. `aid_benefit_screen` runs every program and returns, for each: `program`, `status`
    (`under_limit`, `over_limit` or `review`), `limit`, `your_amount`, `message`, `cite`,
    `source_url` and `apply`. Every result also carries `say`: "You may be eligible; the agency
    decides." and the PA COMPASS link. No result says "qualifies".
31. Sized tables use the printed value, then the printed add-on per extra person.
32. SNAP: PA gross guideline (200% FPIG, twice the FNS 100% net table). With a member 60 or older
    or disabled, FNS says only the net test applies: monthly net is compared to the FNS net limit,
    and with no net income the result is `review`.
33. WIC: 185% monthly limit, shown when someone is pregnant or a child is under 5.
34. LIHEAP: annual income (monthly times 12) against 150% FPG, with the season dates.
35. School meals: free 130% and reduced 185% of the 2026 FPG, annual rounded up; monthly is
    annual / 12 rounded up. Shown when a child is in school.
36. Medicaid: pregnant women and infants 215%, children 1 to 5 157%, children 6 to 18 133%
    (monthly); adults 138% (annual).
37. CHIP: the chart band for each child by age and annual income: free, 65, 91 or 104 average
    monthly premium, or above 314% (full-cost CHIP, premium 281).
38. `aid_snap_net_income` follows the FNS Table 3 worksheet: 20% earned income deduction, the
    standard deduction, dependent care, child support, medical over 35 for elderly or disabled,
    then excess shelter over half of adjusted income, capped unless elderly or disabled. FNS
    prints the standard deduction only for 1 to 3 people (217); larger households get a review
    flag and no net figure.

### College guidance (Rules 40 to 44)

40. `aid_pa_state_grant` returns the requirements, the deadline (Aug. 1 for first-time students
    in the listed program types, else May 1), the published maximum, and always a review flag that
    only PHEAA sets the award. An unpublished maximum is `null` with a review flag.
41. `aid_checklist` lists the steps and only dates in `college.toml`, each with its cite and
    `passed`. A missing date is a review flag, never a guess.
42. `aid_search_terms` returns search phrases, a checklist and official pointers. It never names
    a scholarship, sponsor or amount.
43. `aid_scam_check` matches whole words against the 12 FTC warning signs in `college.toml`,
    each with its quote and URL. A clean result says it does not prove the offer is safe. Both
    results give ReportFraud.ftc.gov.
44. No tool name or handler files, submits, sends, pays, transfers or signs in.

## 3. Tool interface

| Tool | Required | Optional | Returns |
| --- | --- | --- | --- |
| aid_poverty_line | year (2024, 2025, 2026), household_size | state, percent | guideline, area, exact, cite |
| aid_dependency_check | award_year | birth_date, married, graduate_student, active_duty, veteran, supports_dependents, orphan_foster_ward, emancipated_minor, legal_guardianship, homeless_determination, unusual_circumstances | status, reasons, cite |
| aid_sai_start | award_year, dependent, married, family_size | state, means_tested_benefit, student_is_parent | people_to_add |
| aid_sai_add_person | role (parent, parent_spouse, student, student_spouse), filed_taxes | filing_status, joint_return, agi, income_earned_from_work, income_tax_paid, ira_deductions, tax_exempt_interest, untaxed_ira, ira_rollover, untaxed_pension, pension_rollover, foreign_income_exclusion, taxable_grants, education_credits, work_study, eitc, schedule_c_net, schedules_abdefh | next |
| aid_sai_from_taxes | role | | label, tax_year, mapping |
| aid_sai_add_assets | group (parents, student) | child_support_received, cash, investments, business_farm | next |
| aid_sai_compute | | | Rule 25 |
| aid_pell | award_year, sai | max_pell_indicator, min_pell_indicator | status, scheduled_award, flags |
| aid_benefit_screen | household_size, monthly_gross | monthly_net, children_ages, pregnant, age_60_plus, disabled, children_in_school | Rule 30 |
| aid_snap_net_income | household_size | earned, unearned, dependent_care, child_support_paid, medical, shelter, elderly_or_disabled | worksheet lines, net, net_limit, flags |
| aid_pa_state_grant | award_year, first_time, program_type | pa_resident_12_months, high_school_diploma | Rule 40 |
| aid_checklist | award_year | | dates, steps, links, flags |
| aid_search_terms | | field_of_study, level, state, county, school, traits, affiliations, employer | search_terms, checklist, pointers |
| aid_scam_check | text | | verdict, matched, all_signs, report |
| aid_sources | | | every source |

Bad input returns `{"error": ...}`; no tool raises.

## 4. Cases

| Case | Input | Expected | Source |
| --- | --- | --- | --- |
| P1 to P3 | Parse FR poverty tables, 2026, 2025, 2024 | Data equals all 81 printed cells (3 years x 3 areas x 9) | fpg2026, fpg2025, fpg2024 |
| P4 | 2026, size 4, PA, 185% | 33,000; exact 61,050; AK size 1 19,950; 2023 error | fpg2026 |
| W1 | WIC table, 3 areas x 16 sizes x 10 columns | All 480 cells equal ceil(FPG x rate), then /12, /24, /26, /52 rounded up | wic2627 pp 23050-23051 |
| W2 | WIC 48-state 185% annual and monthly | Data equals printed rows and add-on | wic2627 |
| M1 | School meals sizes 1 to 16 | Reduced equals WIC 185%; free = ceil(FPG x 1.30); size 4 free 42,900 / 3,575 monthly | meals2627 |
| N1 | FNS SNAP Table 1 | 18 cells match; gross = ceil(FPG x 1.3 / 12), net = ceil(FPG / 12) | fns_snap |
| N2 | FNS Table 3 example, 4 people | 1,171 adjusted, 114.50 excess shelter, net 1,056.50, limit 2,750 | fns_snap |
| N3 | Size 4 with no standard deduction; size 2 net | Review, no net; size 2: excess shelter 769, net -186 | fns_snap |
| N4 | PA SNAP table | 11 cells match; each is 2 x the FNS net limit | pa_fpig, pa_snap_release |
| H1 | PA Medicaid tables | 27 monthly cells and 9 adult cells match and follow ceil rules | pa_fpig |
| H2 | CHIP chart | 130 cells match ceil(FPG x 157, 208, 133, 215, 262, 288, 314%) | pa_chip |
| H3 | CHIP example: size 4, 69,840 | Band low_65, premium 65 | pa_chip |
| H4 | LIHEAP | 11 cells match ceil(FPG x 1.5); season Nov. 2, 2026 to Apr. 23, 2027 | pa_liheap |
| H5 | Size 3, 2,000/month, ages 0, 4, 7, pregnant | Agency-decides wording, COMPASS link, cite on each; SNAP 4,554, WIC 4,212, LIHEAP 40,980, pregnant Medicaid 4,895, child 6 to 18 3,028 | all benefit sources |
| H6 | Size 2, 4,000/month; with 60+ and net 1,800; 60+ without net | over_limit; under_limit; review | pa_snap, fns_snap |
| S1 | 2027-28 Table 10 inputs | All 32 Table 11 lines; SAI 12,198 | sai2728 Appendix L, pp 46-56 |
| S2 | Same case | Pell review, no amount; 175% line 85,138, 275% line 133,788 | sai2728 Steps 1, 3; pell.toml |
| S3 | Payroll MFJ 350,000 + MFS 96,000 (2026-27) | HI 5,975 + 1,392 = 7,367 | sai2627 Table A1 pp 10-11 |
| S4 | Payroll MFJ 250,400 + Single 150,200 (2026-27) | OASDI 15,524.8 + 9,312.4 = 24,837 | sai2627 Table A1 p 11 |
| S5 | Two MFJ returns 300,000 + 100,000 (2027-28) | HI 7,150, OASDI 21,836 | sai2728 Table A1 note |
| S6 | Rounding 11.549, 11.449, -11.549, -11.449 | 12, 11, -12, -11 | sai2627 and sai2728 notes |
| S7 | AAI band edges, both years | 2027-28: -9,000 -> -1,958; 22,600 -> 4,972; 45,255 -> 12,198; 50,000 -> 14,404. 2026-27: -8,500 -> -1,870; 21,800 -> 4,796; 43,901 -> 11,870 | Tables A5, C6 |
| S8 | Business and farm bands | 2026-27: 200,000 -> 82,500; 600,000 -> 290,500; 900,000 -> 482,500. 2027-28: 600,000 -> 288,000 | Tables A3, B2, C4 |
| S9 | 2026-27 HoH parent, family 3, AGI 32,000 | Indicator 2, line 58,095, SAI -1,500, Pell 7,395, assets not counted | sai2627 Step 1, gen2601 |
| S10 | 2026-27 non-filer parents | Indicator 1, SAI -1,500, formula none | sai2627 Step 1 |
| S11 | 2026-27 Formula B, invented single student | SAI 4,098, Pell 3,295 | sai2627 Formula B (invented case, figured by the guide's lines) |
| S12 | 2027-28 Formula C, invented HoH student | SAI -199, min Pell indicator 3 at 84,600 | sai2728 Formula C (invented case) |
| G1 to G10 | Pell SAI -1,500, 0, 1,000, 2,003, 6,655, 6,656 (with and without min), 14,789, 14,790, max indicator | 7,395, 7,395, 6,395, 5,390, 740, 0, 740, 740, 0, 7,395 | gen2601, sai2627 Table 2 |
| G11 | 2027-28 Pell | Review, no amount | pell.toml |
| D1 | Birth dates at each cutoff; unusual circumstances | independent / dependent; provisionally_independent | Appendix B |
| X1 | HoH 2025 return, 32,000 wages | 2026-27 error; 2027-28 AGI 32,000, IEFW 32,000, EITC true, tax_year 2025; tax facts unchanged | fafsa2728 pp 10-17 |
| X2 | Joint return on parent, then spouse | Error; compute with no case errors; bad status errors | Rule 27 |
| X3 | PA grant and checklist | 2026-27 max 6,000, deadline Aug. 1, 2026; 2027-28 May 1, 2027, max null; checklist dates; corrections review flag for 2027-28, Sept. 11, 2027 for 2026-27 | pheaa_release, fafsa2728, fr_fafsa2627 |
| F1 | Scam text with fee, guarantee, gift card, FSA ID, account | Six signs matched, report link; clean text says not proven safe | ftc_scholarship, ftc_grants |
| F2 | Search profile | Terms with no names, amounts or numbers; CareerOneStop pointer marked unverified | Rule 42 |
| F3 | All tools and files | aid_ prefix, under 15 words, https sources, no em or en dashes | Rule 44 |
| F4 | Every `src` in data | Names a key in sources.toml | Rule 44 |

## 5. Official examples reproduced

6 of 6 attempted:

1. 2027-28 Formula A exemplar, Tables 10 and 11 (S1): every line, SAI 12,198.
2. 2026-27 HI example, Table A1 Step 1 (S3).
3. 2026-27 OASDI example, Table A1 Step 2 (S4).
4. Rounding examples, Notes for Calculating the SAI (S6).
5. FNS SNAP Table 3 net income example (N2). The page prints "$1,165 - $114.50"; the adjusted
   income it computed one line earlier is 1,171, and its printed result 1,056.50 matches 1,171.
6. PA CHIP chart example, 69,840 for 4 people, premium 65 (H3).

Printed tables checked cell by cell: FPG 81, WIC 480, FNS SNAP 18, PA SNAP 11, PA Medicaid 36,
CHIP 130, LIHEAP 11 (767 cells).

## 6. Unverified (review flag, no number)

- 2027-28 maximum and minimum Pell: not announced as of 2026-11-27.
- 2027-28 PA State Grant maximum: not announced.
- 2027-28 FAFSA corrections deadline: not published.
- CareerOneStop Scholarship Finder page did not load; pointer kept and marked unverified.
- SNAP standard deduction for 4 or more people: FNS prints only 1 to 3.
- 2027-28 asset exemption by AGI: the rule text read is the 2026-27 AVG.

## 7. Gaps

- The school meals table in FR 2026-06842 is an image; the values come from the notice's stated
  method and are cross-checked against the WIC 185% table.
- PA SNAP rules for elderly and disabled households beyond the FNS net-only rule were not found.
- The 2026-27 guide's own Formula A exemplar was not attempted; 2026-27 Formula A is covered by
  the shared code path, the payroll examples and the band tests.
- No SAI is official; the FAFSA result is.
