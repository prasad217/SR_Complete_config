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
