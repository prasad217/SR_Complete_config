# SmartRecruiters Complete Automation — API-first development candidate

**Current candidate:** [v1.4.0-api1 installation, exact capabilities, security and verification](docs/V1_4_0_API_FIRST.md). Install all five compatible [native PAD pages](native-action-match/pages/) from this branch. No live or native Windows acceptance has been claimed. The q9 notes below remain historical.

# SmartRecruiters PAD Universal Configuration v1.3.3 — group updates and email template creation

**Bounded transport and simplified selector:** [Current five-page paste instructions](native-action-match/README.md). Existing simplified-selector users replace LibraryLookupEngine, ReportEngine and DispatchRequest together; MAIN and WorkbookReader remain unchanged. [Transport details](native-action-match/bounded-transport/README.md). Native Windows execution of the changed transport is untested.

**Matched to the user's working PAD export:** [Native .RunScript action pages](native-action-match/README.md) | [Smoke test](native-action-match/00_NATIVE_SMOKE.txt). Includes five-page and single-Main variants; runtime unchanged.

**PowerShell Unknown action?** [System action compatibility candidate](system-action-compat/README.md) | [Download ZIP](system-action-compat/SR_Universal_v1.3.3_System_Action_Candidate.zip). Test the one-action smoke page before installing; five-page and single-Main variants included. Native acceptance NOT_RUN.

**New single-page installation candidate:** [Full-page paste instructions](full-page/README.md) | [Complete ZIP](full-page/SR_Universal_v1.3.3_FullPage_Candidate.zip) | [MAIN_FULL_PAGE.txt](full-page/MAIN_FULL_PAGE.txt). No extra subflows; existing v1.3.3 pages are preserved. Native Windows paste remains untested.

**Current release:** [New save/readback contracts](docs/V1_3_3_GROUP_AND_EMAIL.md), [native installation](docs/NATIVE_EDITOR_INSTALL.md), [operation selector](src/operation-selector.html), [sample workbook](templates/SR_Universal_Sample_Workbook.xlsx), [validation](results/validation-summary.json).

Five modules have create paths: Screening Questions, Job-Specific Questions, Screening Question Sets, restricted Access Groups, and generic single-language Communication Templates. Access Groups now support Update using full detail readback on both writes. Email template creation checks the full persisted subject, body, locale and organization criteria, and never sends an email. Application Fields remain exactly as before: validation/report only. Job-Specific Sets and Offer Templates remain gated. Exact authorized tenant ID required for Access Group and Communication Template writes. No unrestricted Access Group writes, communication updates, other communication types, or multilingual saves. Native Windows/PAD paste, PowerShell 5.1, and live execution of this release are NOT_RUN.

The unchanged workbook has historical Instructions text. Its multi-language communication example remains review-only; the single-language example can plan for Create after replacing fictional criteria codes with the authorized tenant's real codes. The following release descriptions are historical.

# SmartRecruiters PAD Universal Configuration v1.3.2 — actual Access Group create candidate

**Current release:** [Access Group creation contract and evidence](docs/V1_3_2_ACCESS_GROUP_CREATE.md), [native installation](docs/NATIVE_EDITOR_INSTALL.md), [operation selector](src/operation-selector.html), [sample workbook](templates/SR_Universal_Sample_Workbook.xlsx), [validation](results/validation-summary.json).

Four modules now have implemented create paths: Screening Questions, Job-Specific Questions, Screening Question Sets, and restricted Access Groups. Access Group success means returned criteria + independently retrieved ID/name/description, not independently reread criteria. Exact authorized tenant ID required for this module in Create mode. No Access Group updates/unrestricted creation. Application Fields, Communication Templates, Job-Specific Sets and Offer Templates are still gated. Native Windows/PAD paste, PowerShell 5.1, and live execution of this release are NOT_RUN. The sample workbook Instructions sheet describes the earlier candidate; its data format is unchanged.

The following release descriptions are historical and do not describe the new capability.
 
# SmartRecruiters PAD Universal Configuration v1.3.1 — targeted organization search candidate

New: captured server-side label search for paginated organization fields, with exact paired code/ID resolution and fresh pre-save verification for the existing Screening Question Set engine. The full v1.3.0 sample workbook and operation selector remain included. Read [V1_3_1_ORG_SEARCH.md](docs/V1_3_1_ORG_SEARCH.md) for current behavior, actual evidence, and remaining write gates. Install the matching v1.3.1 runtime and five PAD pages; do not mix versions.

The v1.3.0 release text below describes the previous release.

# SmartRecruiters PAD Universal Configuration v1.3.0 — extension candidate

Continuation of v1.2.2 (base Git commit 9104409dc84c212258647e9562d683688ceabda5). Eight selectable modules; application field and communication template planning, actual captured crossSystemDataCode support, explicit non-test target identity, integrated local webpage selector and canonical sample workbook.

**Start here:** [Current release and exact limits](docs/V1_3_0_CURRENT.md), [native installation](docs/NATIVE_EDITOR_INSTALL.md), [sample workbook](templates/SR_Universal_Sample_Workbook.xlsx), [local selector](src/operation-selector.html), [validation summary](results/validation-summary.json).

Five file-backed compact PAD pages and native-action fallbacks, with five hash-verified runtime files. No paid AI/backend dependency. Existing three write modules are preserved. Access Groups, Job-Specific Sets, Offer Templates, Application Fields and Communication Templates are review-only. Native PAD/Windows PowerShell 5.1/live SmartRecruiters execution remains NOT_RUN. Do not use production as a first test.

The older release description below is historical, not current capability or evidence.

---

# SmartRecruiters PAD Universal Configuration v1.2.1


Usability correction, 18 December 2026: explicit module selection, responsive cancellable import, empty Job-Specific library creation, strict selected-module discovery and optional visible test-label targeting when a tenant ID is absent. Embedded quotes are escaped in the generated PAD text, and Copy-PAD-Page.ps1 copies whole pages as Unicode. Native paste/runtime and the Windows UI remain NOT_RUN; no claim of universal installed-version compatibility is made.

Continues the verified 16 December delivery. Five complete native PAD clipboard pages, embedded JavaScript and PowerShell. This is an extension of v1.1.2; the three established write engines and DEF-001–007 safeguards remain in place. Prior release ZIPs are preserved locally.

**Execution boundary:** Screening Questions, Job-Specific Questions and Screening Question Sets have implemented create/update/readback/recovery paths, exercised against durable synthetic HTTP and browser DOM fixtures. Native PAD, Windows PowerShell 5.1 and live tenant acceptance are NOT_RUN. Access Groups, Job-Specific Sets and Offer Templates are recognized and reported, but live writes are gated for the precise reasons below. This is not a claim of completed live automation for all requested P0/P1 modules.

Start with [Installation](docs/INSTALLATION.md), [Capabilities](docs/CAPABILITIES.md), [Final acceptance](docs/FINAL_ACCEPTANCE.md) and [Workbook mappings](docs/WORKBOOK_GUIDE.md).

| Logical engine | Execution delivered |
|---|---|
| ScreeningQuestionEngine | Eight established variants, native editor create/update, independent complete persisted-field reads |
| JobSpecificQuestionEngine | Separate JOB_SPECIFIC scope, scoped lookup, pagination, supported create/update and readback |
| QuestionSetEngine | Screening sets, preserved assignments/knockout, branching, criteria, activation reconciliation, conflict isolation |
| AccessGroupEngine | Recovered browser contract; dynamic criteria/value IDs, duplicate checks, canonical payload preflight, persistent review report; writes gated |
| JobSpecificSetEngine | Separate workbook queue and assignment validation; set API contract gated |
| OfferTemplateEngine | Local DOCX/ODT structure, token occurrence and hash checks; DOC manual review; upload/admin API gated |
| Workbook intelligence / ReportEngine | Shared normalization, source rows, local document resolution, five output reports and dashboard |

The runtime has no Codex, Python, Node, hosted backend or paid AI dependency. Node/Python and jsdom are development-only test/build tools. No credentials, session cookies, client workbooks, raw HARs or real offer documents are included.

The five pages are [Main](pad/MAIN.txt), [WorkbookReader](pad/WorkbookReader.txt), [LibraryLookupEngine](pad/LibraryLookupEngine.txt), [DispatchRequest](pad/DispatchRequest.txt) and [ReportEngine](pad/ReportEngine.txt). Logical engines are consolidated inside these pages. Do not create extra engine subflows.

`results/validation-summary.json` records the executed tests. `results/benchmarks.json` contains final source hashes and genuine synthetic timing. `SHA256SUMS.json` covers every packaged file except itself.
