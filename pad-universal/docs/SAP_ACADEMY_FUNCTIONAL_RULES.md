# Question Set functional intelligence — v1.1.1

The four requested SAP Academy lessons were reviewed before modifying the engine. Functional rules are distinct from historically captured request shapes and current tenant evidence.

| Authority | Functional rule applied |
| --- | --- |
| [Custom screening questions and sets](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/creating-custom-application-screening-questions_d557a053-6712-48d2-8661-05323416b194) | Maximum 100 questions per set and 500 sets per advertisement type. Counts include preserved assignments and reserved valid incoming sets. Custom question text exceeding 1,440 characters or containing forbidden angle brackets/semicolon is reviewed without alteration. |
| [Standard screening questions](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/using-standard-application-screening-questions_ad606043-b779-49e6-87e5-41aaecf6b075) | Existing standard library questions are reused by resolved identity; assignment order, Required and answer visibility are set-specific. Standard questions are not recreated as custom records. |
| [Branching questions](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/creating-branching-application-screening-questions_cf14b894-da1b-4e75-869a-f3a3d2f491e7) | Single-select dropdown parents, one level, and one occurrence of a library identity across the complete set including branches. Existing and incoming graphs are validated together. |
| [Rejection questions](https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/creating-rejection-screening-questions_ed2425b9-fd44-4e3d-ab8b-e96adca1c225) | Assigned non-Diversity Yes/No or dropdown eligibility; at least one non-knockout answer; mandatory rejection reason; optional email. Documented delays are 1 hour, 2 days and 5 days. |

The documentation does not establish current tenant enum values or arbitrary matching precedence between overlapping custom sets. Existing default-set fallback is distinguished from custom-set conflicts. Equality uses resolved field/value IDs, normalized advertisement type and order-independent organization values. Potential custom overlaps are conservative review results for both active and inactive conflicting records; no criteria are removed and no existing set is deactivated/deleted.

## Identity and assignment handling

Technical names locate records; duplicate checks use saved IDs and canonical question IDs. Duplicate names, duplicate organization assignments, potential overlaps and repeated question identities have separate codes. The same library question can appear in different sets when their set identities and organizational configurations are valid.

Exact redundant assignment rows may be collapsed only after validating their effective Required/visibility/position and complete branch/knockout semantics. The retained/discarded source rows and resolved identity are reported. Any differing settings skip the whole affected set. Optional Position accepts Root, Branch or Auto; Auto derives branch membership from an explicit relationship. An explicitly Root question referenced as a child is rejected. The transport's flat assignment list plus a child relationship represents one use, not two separate positions.

Existing assignments, conditional rules and knockout rules are included when checking identity uniqueness, graph depth, child reuse, trigger validity, answer eligibility and the question limit. Unrelated valid assignments/rules survive supported updates. Unsupported rule replacement/removal remains gated.

## Continuation and recovery

Duplicates, missing dependencies, invalid branches, deterministic validation rejections and known conflicts are recorded and skipped without retry. Independent valid sets continue. A verified inactive record following rejected creation/activation is preserved with its system ID. Activation failure has a separate status. Corrected Update batches independently match the existing record and do not repeat its creation; an already matching inactive configuration can proceed directly from independent verification to approved activation.

Unknown network outcomes, mismatched readback, authentication/tenant changes and integrity failures retain the existing global halt/reconciliation safeguards. They are not relabeled as ordinary skippable validation errors.

## Read-only tenant inspection result

The existing Google Chrome tab was found at `smartrecruiters.com/settings/screening-questions/sets/screening`. No separate browser session was opened. Native browser accessibility exposed the tab and URL, but no page content; screenshots stayed blank after raising the existing window. The visible tenant identifier/test-environment context therefore could not be confirmed. No configuration was created, changed, saved, activated or deleted; no credentials/cookies/tokens were extracted.

The current tenant's delay labels/underlying values, knockout settings, organization restrictions and duplicate-validation messages remain **unverified**. The historical ONE_HOUR request value is retained. Two-day/five-day aliases are recognized functionally and produce TENANT_DELAY_OPTIONS_UNVERIFIED for new writes until an authorized visible option/value and persistence contract are obtained. No enum is invented. Existing unchanged rejection settings can be preserved from independently read configuration.

See results/read-only-browser-inspection.json for the exact evidence boundary. This is a read-only access attempt, not live acceptance of the write executor or native PAD execution.

## Separate reports

Each run writes execution.json/csv and errors.json/csv alongside the backward-compatible report.json/csv and dashboard.html. Error rows carry workbook/sheet/row, set/system ID, advertisement type, organization IDs/labels, question identities, exact category/reason, before/proposed conflicts, action, correction and create/verify/activate status. INFO rows explicitly record redundant assignment deduplication. Summary counters distinguish creation, update, already-existing, duplicate skip, conflict, validation failure, activation failure and unresolved state.

The executed mixed-batch artifacts are included as results/question-set-mixed-* and are explicitly synthetic. All five PAD pages remain complete; no subflow was added.
