# Professional standards this kit is held to

The bar is what careful tax offices, financial counselors and investment professionals already
hold themselves to. Each standard below becomes a check in code, a required interview question,
or a refusal. "Enforced" means a test fails if the behavior breaks. "Documented" means the skill
text tells the model, with no automated check yet. "Unconfirmed" marks a source summary that was
not read in full from the official document in this build and must be confirmed before release.

## Tax preparation

| Standard | What it requires | How the kit meets it | Status |
| --- | --- | --- | --- |
| IRS Pub 5166, VITA/TCE Quality Site Requirements | Intake with Form 13614-C, an interview, and a quality review of every return by a second person before filing | `tax_interview` lists the 13614-C questions that change this return; every result carries the `human_review` flag and the status "PREPARED ONLY. Not filed."; no tool can file | Enforced (SPEC case 13, `test_case13_no_filing_tool`); Pub 5166 text unconfirmed |
| Form 13614-C intake | Ask every listed question, even when the answer seems obvious | SKILL.md step 1 and `tax_interview.rule` | Documented |
| Form 8867 and Treas. Reg. 1.6695-2 (EIC, CTC/ACTC/ODC, AOTC, HOH due diligence) | Four duties: complete Form 8867, compute the credit with worksheets, make reasonable inquiries when facts look incomplete or inconsistent (knowledge), keep records for 3 years | Credits come only from the official worksheets in code; `due_diligence_eic`, `due_diligence_ctc`, `due_diligence_aotc` and `due_diligence_hoh` flags tell the reviewer which 8867 parts apply; strict facts validation rejects inconsistent input | Enforced (flags tested in spec cases); 8867 itself is the human preparer's job |
| Circular 230 section 10.22, diligence as to accuracy | Exercise due diligence preparing returns and in representations to the IRS | Every line has a citation (`tax_explain`); all figures come from TOML files with source and page; Tax Table and EIC Table verified row by row | Enforced (`tests/test_tables.py`) |
| Circular 230 section 10.34, standards for returns | No positions without a reasonable basis; tell the client about penalties that may apply | The engine takes no positions: out-of-scope items are refused with a citation; `penalty_2210` flag for underpayment | Enforced (refusal tests) |
| AICPA Statements on Standards for Tax Services (2024) | Rely on client information in good faith but make reasonable inquiries; use estimates only when reasonable | Missing facts produce errors that name the field instead of defaults that change tax; "review" flags where an answer may change the result (state refund taxability, under-24 AOTC) | Enforced for validation; SSTS text unconfirmed |
| IRS MeF ATS scenarios (1040, 2025) | Software must reproduce the published test returns | ATS worksheet values used as checks where the scenario is in scope | Partial: ATS PDFs are schema-heavy; see EVALS-oracles.md |
| Outside oracle cross-check | Two independent computations agree | UntoCaesar goldens and OpenTaxSolver 2025 v23.07 compared line by line | Enforced (`tests/test_oracle_*.py`) |
| Reconciliation tie-out (in the spirit of PCAOB AS 1105, audit evidence) | Totals agree with source documents | W-2 and 1099 totals tie to lines 1z, 2b, 3b, 25a, 25b; PA line 13 to W-2 box 17; local line 10 to box 19 | Enforced in hand-checked cases |

## Data security

| Standard | What it requires | How the kit meets it | Status |
| --- | --- | --- | --- |
| FTC Safeguards Rule, 16 CFR part 314 (tax preparers are financial institutions under it) and IRS Pub 4557 | A written security plan, access control, encryption, least data | Local-first: no network calls in any skill; data files are written mode 0600 under `$ERASTUS_HOME`; no tool stores SSNs (the schema has no SSN field); credentials only through the OS keyring protocol in `finance/accounts/interface.py` | Enforced for SSN absence and file mode; a written plan is the operator's job |

## Debt and credit

| Standard | What it requires | How the kit meets it | Status |
| --- | --- | --- | --- |
| Regulation Z, 12 CFR 1026.7(b)(12) and Appendix M1 | Card minimum-payment repayment estimate and the 36-month payment, computed the prescribed way | `card_` tools implement Appendix M1 and are tested on its examples | Enforced (`tests/test_debts.py`) |
| Regulation Z Appendix J and 1026.22 | APR by the actuarial method within tolerance | Closed-end APR tested on Appendix J examples | Enforced (`tests/test_debts.py`) |
| FTC Telemarketing Sales Rule, 16 CFR 310.4(a)(5) | Debt relief sellers may not charge before settling a debt | Hardship plan warns and cites it | Enforced (output test) |

## Investing and planning

| Standard | What it requires | How the kit meets it | Status |
| --- | --- | --- | --- |
| FINRA Rule 2111 (suitability) and CFA Institute Standard III(C) | Recommendations must fit the client's profile; a tool with no profile must not recommend | No tool names a fund, stock or allocation; savings math uses returns the person chooses and always shows 0 percent; outputs refer advice to a fee-only fiduciary | Enforced (savings tests check no picks) |
| CFA Standard V(B), communication | Separate fact from opinion, disclose assumptions | Every projection labels its assumptions; rules of thumb are labeled as such | Documented and tested in budgeting and savings |

Savings, loan and budget math is checked against the methods of public simulators
(Investor.gov, Federal Student Aid, CFPB): [SIMULATORS.md](SIMULATORS.md).

## Student aid and benefits

| Standard | What it requires | How the kit meets it | Status |
| --- | --- | --- | --- |
| FAFSA Simplification Act SAI and Pell formulas (ED's SAI and Pell Grant Eligibility Guide) | The Student Aid Index computed exactly as published | `aid_` tools reproduce the guide's worked examples exactly; figures the guide does not confirm return a review flag, not a number | Enforced (`tests/test_aid.py`) |
| HHS Federal Poverty Guidelines | Exact limits by household size | Every printed cell tested | Enforced |
| Agencies decide eligibility; FTC scholarship and grant scam guidance | Never promise aid; warn about fees and guarantees | Screener says "you may be eligible; the agency decides"; `aid_scam_check` cites the FTC warning signs; no tool submits an application | Enforced |

## The verification rule ("P vs NP")

Computing an answer may be hard; checking it must be easy and exact. Every number a tool returns
traces to an official formula, table or worked example that a test reproduces to the dollar (or
cent where the source keeps cents). A figure that cannot be checked that way is not shown as a
number: the tool returns a review flag naming what a person must confirm. Model quality is
measured the same way: an eval case passes only when every scored line matches exactly
(evals/harness).

## Careers

| Standard | What it requires | How the kit meets it | Status |
| --- | --- | --- | --- |
| Honesty in applications | Never invent experience, degrees, dates or numbers | `career_bullet` refuses to fill a number not given; `career_match` tells the model to add a keyword only if true | Enforced (`tests/test_careers.py`) |
