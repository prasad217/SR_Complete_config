# Final defect and checkpoint audit

The recovered full JavaScript log contained 203 passes, no failures or skips. A probe command failed because it tried reading a log before its asynchronous producer had created it; this was a command-ordering issue. An earlier functional-report test genuinely failed because error rows were nested in an outer array; that implementation was fixed and all eight report assertions now pass. The prior session had not generated the final v1.1.1 ZIP or source-matched scale evidence. No live-browser reconnection was repeated during finalization.

The final audit added explicit regression coverage and fixes:

| Defect | Resolution | Passing evidence |
| --- | --- | --- |
| DEF-001 | Preserve assignments/order/flags from either questionAssignments or questions; reject missing/conflicting inventories | Two DEF-001 schema regressions |
| DEF-002 | Preserve full reason/email/delay/rules from either knockoutConfiguration or knockOutConfiguration; reject conflicting forms | Two DEF-002 schema regressions |
| DEF-003 | Review unknown supplied fields and incomplete business rows rather than silently dropping them | Two DEF-003 regressions, plus existing zero-write cases |
| DEF-004 | Missing Diversity, selection or assignment flags cannot equal a verified false default | DEF-004 missing-metadata regression |
| DEF-005 | Compare actual readback record ID before any partial text-verification return | DEF-005 wrong-ID regression |

Exact passing test names are machine-recorded in results/five-defect-regressions.json and the complete TAP log. No acceptance threshold was reduced. Existing positive branching fixtures were corrected from radio to the documented single-select dropdown rule; invalid radio/multi-select parents have dedicated rejection tests.

See SAP_ACADEMY_FUNCTIONAL_RULES.md for the independently tested mixed batch, source-rich reports, corrected Update rerun and live limitations. Native PAD, Windows PowerShell 5.1 and live SmartRecruiters writes remain NOT_RUN.
