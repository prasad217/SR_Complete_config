> **Current v1.3.0:** Read [V1_3_0_CURRENT.md](V1_3_0_CURRENT.md) for the new modules, crossSystemDataCode, exact non-test tenant targeting, selector and current evidence. Earlier text below describes the previous release.

> **v1.2.2 update:** See ORG_CODE_RESOLUTION.md for duplicate-label/code, explicit ID, and paired-column handling. See NEXT_MODULE_EVIDENCE.md for the supplied Application Fields workbook.

# Workbook field mappings

All 13 XLSX files are fictional implementation fixtures. The ten prior templates are retained byte-for-byte; three small additions cover the restored/new module queues. Native Excel compatibility and original client workbook acceptance remain NOT_RUN. Saved OOXML was independently parsed by PowerShell, and new exports reopened by the typed spreadsheet library.

| Table | Recognition / required fields | Optional handled fields |
|---|---|---|
| Screening / Job-Specific Questions | Question Name, Question Text, Question Type; explicit Scope or established worksheet scope | Question Category Standard/Custom, Diversity, Values, Input Size, Currency, Selection Type, Answer Delimiter; external answer sheet Question Name + Answer Value + optional Scope/Answer Order |
| Screening Sets | Set Name / Question Set Name / Screening Question Set Name, Question Name | Job Ad Type Public/Internal, Org Field: exact active label, Required, Visibility, Active, Allow Pictures, parent/child/trigger, knockout reason/email/delay, ordering |
| Job-Specific Sets | Job Specific Question Set Name or Set Name on Job Specific worksheet, Question Name | Required, positive Position, explicit job_specific Scope; writes gated |
| Access Groups | Access Group Name / Group Name, Description, criterion columns | Plain active field labels or Org Field: exact label; explicit All or semicolon/pipe/newline-separated exact values; dynamic field IDs; writes gated |
| Offer Templates | Template Name / Offer Template Name, Document Path / File Path | Language, Availability, Date Format, Merge Fields, Org Field: exact label; preserved for review, no guessed tenant enums |

Workbook intelligence retains question and answer content, source sheet/row/cell, merged-cell inheritance, repeated tables, original values and deterministic normalization. Titles and aliases use Unicode compatibility normalization and case/spacing/punctuation intelligence. Answers retain content; ambiguous comma delimiters require explicit delimiter or quoted CSV. Blank criteria are unspecified, never All. Formulas/error cells and precision/date uncertainty require review. Unknown populated business columns are never silently ignored. Standard questions are not recreated.

Question type aliases cover Information Text, Small/Large Free Text, Yes/No Radio, single/multiple Dropdown, Checkbox and Currency with explicit supported code. INR/Indian Rupee/₹ and equivalent formatting resolve deterministically. No unsupported Numeric question type is invented.

`AccessGroups_Synthetic.xlsx` uses fictional Country/Department labels that must be replaced with exact authorized tenant labels/values; every active field must be represented. Missing/new fields produce review results rather than broader permissions. Multiple rows are separate groups, so repeated group names are flagged, not silently combined.

`JobSpecificSets_Synthetic.xlsx` demonstrates repeated set rows and ordering. It does not imply a vendor endpoint exists for a reusable job-specific set.

`OfferTemplates_Synthetic.xlsx` resolves local paths relative to the workbook directory. Its documents/ samples contain fictional text and illustrative token labels, not accepted vendor token definitions or employment terms. Only local paths are accepted. DOCX/ODT packages are size-bounded, XML is parsed with DTD/external resolution disabled, macro/unsafe/OLE archive parts are rejected, token occurrences and SHA-256 are captured. Declared Merge Fields must occur exactly in the document. Language/availability/date settings are preserved, not treated as tenant-verified enums. DOC files require manual binary-structure validation; an OLE signature alone never proves a valid Word file. No upload is performed.

Local preflight follows SAP Academy's 2 MB file and 400-character name bounds. Vendor processing, clause limits/combined clause size, merge-token existence, language and availability require tenant acceptance. No clause engine is implemented.

Source: [SAP Academy: Creating Offer Templates](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/creating-offer-templates_a6706712-b75c-4dd0-8727-550df78356d2).
