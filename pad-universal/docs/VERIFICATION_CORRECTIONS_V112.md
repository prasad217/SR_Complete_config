# v1.1.2 targeted verification corrections

The three-module architecture and five PAD pages are unchanged. v1.1.1 is preserved. No browser connection, live write, new endpoint, module or subflow was introduced.

## DEF-006: strict assignment readback

setView/equivalent now call the same baselineAssignments normalizer used for preservation. Each supplied questionAssignments/questions representation must be an array with complete ID, Required and visibility metadata. If both are supplied, their ordered normalized assignments must agree. Contradictory identities, flags, order or empty/nonempty lists fail explicitly; one valid representation cannot hide a contradictory second representation. Display-only extra fields do not create false conflicts. Planning placeholders for same-batch questions can never compare as already identical; persisted readback remains strict, and unresolved placeholders never authorize a write. An existing-set update with a newly created question has a dedicated preservation regression.

## DEF-007: strict knockout readback

setView/equivalent now call baselineKnockout before rule normalization. Either property spelling is supported, matching simultaneous forms are accepted, and conflicting simultaneous forms fail. Explicit null versus configured knockout is a conflict; invalid scalar/array shapes fail rather than being treated as no knockout.

The shared comparison is used during inactive save verification, 422 persisted-state reconciliation, activation verification and lost-response reconciliation. Contradictory readback never yields verified success. Recovery failures keep WRITE_UNCONFIRMED and halt; they do not silently advance an unresolved write.

## Fresh approved library dependencies

Before a Question Set save/update, the executor reads the existing same-origin bulk Screening inventory and resolves every expected assignment by saved ID, including retained assignments omitted from the workbook. It compares record/canonical identity, scope, title/text/type/Diversity, size/currency metadata, field configuration and answer identities/labels/order with the approved snapshot. Unrelated inventory entries are not substituted by name. The approved payload is never rebuilt silently from changed data.

A missing, duplicate, deleted, archived, inactive or changed referenced record skips the affected set before a write; independent valid sets continue. The read runs again after inactive verification and immediately before activation. A dependency change there preserves the verified inactive ID, reports ACTIVATION_FAILED / FAILED_DEPENDENCY_CHANGE and continues independently. Authentication, network uncertainty after writes and integrity failures retain their halt safeguards.

Read results are not reused for another set or activation boundary. Resume discards cached read receipts so pre-pause dependency checks cannot authorize a later write. Any prior write intent still forces read-only reconciliation, and an existing reconciliation flag cannot be cleared by resume.

These are boundary checks, not a server-side transaction: another administrator can change the library after the read. An incomplete bulk response or unavailable approved metadata causes review/skip, not guessed continuation or undocumented pagination.

## Executed evidence

The completed before run executed 16 schema tests against the exact universal.js from the preserved v1.1.1 ZIP: 6 passed and 10 failed. All ten previously failing cases pass in the final 44-case correction suite, which also covers full executor verification, 422 reconciliation, restart reconciliation, changed identities/metadata/answers, retained dependencies, activation boundaries and unchanged dependencies. The 44 cases are included in the full suite, not counted a second time.

See results/verification-corrections-proof.json, verification-corrections-before.tap and verification-corrections-after.tap for source hashes and exact cases. The legacy all-knockout-answers fixture unintentionally supplied null plus non-null knockout forms; it was corrected to the actual single-property response shape so its original all-answer rejection assertion remains exercised. Dedicated new tests require contradictory forms to fail.

PowerShell resume assertions confirm cached reads are cleared, prior write intent forces reconciliation, and reconciliation cannot be cleared. Embedded script syntax, exact source equivalence and cross-subflow references are checked on the regenerated pages. Final counts and source-matched synthetic scale results are in validation-summary.json and benchmarks.json.

Native PAD, Windows PowerShell 5.1 and live SmartRecruiters acceptance remain NOT_RUN. Previously unverified tenant-specific delay, template/reason lookup, rule-removal and criteria-pagination contracts remain gated.

## Install

Create a new desktop flow and four subflows: WorkbookReader, LibraryLookupEngine, DispatchRequest and ReportEngine. Paste their entire pad/*.txt files in that order, then paste pad/MAIN.txt into Main. Use shared variables. Run Analyze first against the manually authenticated authorized test tenant, review the plan, then approve supported writes. No external script assembly is required.

Finish unresolved older-version runs with their preserved runtime; old checkpoints are rejected by the new runtime version. See INSTALLATION.md for the complete native acceptance and recovery procedure.
