# v1.2.1 corrections

| Reported issue | Concrete correction | Evidence / remaining boundary |
|---|---|---|
| Pasting did nothing | Fixed the generator's unescaped embedded quotes, added a strict literal round-trip scanner and complete-page Unicode clipboard helper, CRLF output and explicit classic PAD installation | Seven literal/structural checks and six embedded script equivalence/syntax checks PASS. Native PAD and Windows clipboard import NOT_RUN. User reported no diagnostic error, so exact installed failure cause is unconfirmed |
| Empty Job-Specific library prevented creation | Scoped lookup recognizes stable explicit empty evidence before requiring a search field. A previous different search, loading marker, contradictory existing rows or absent empty evidence cannot authorize creation | AUTO/FULL/TARGETED durable creation tests and DOM edge cases PASS |
| Tenant ID missing | Optional exact visible DEV/test/demo/sandbox label, rechecked on every browser dispatch. No fake or empty company-ID header. Test-label mode has conservative cross-mode lock exclusion | Synthetic guards/settings/lock checks PASS. Tenant-specific endpoints may still require a real company ID; those operations remain gated |
| Workbook appeared stuck | Progress callback every 200 rows plus worksheet transitions, Cancel import, 180-second processing boundary, cached fill/style interpretation, bounded XML size and duplicate-part rejection | 10,000 saved rows loaded with 57 progress events; cancellation/deadline tests PASS. Native WinForms responsiveness NOT_RUN |
| Confusing selection | Resizable DPI-aware layout, clear module list, no default selection, Select detected/Clear, separate operation/target/policy controls and inline validation | Selection contracts tested. Native visual/interaction acceptance NOT_RUN |
| Unrelated modules blocked the chosen task | Scope discovery to the selected module; don't load Screening inventory for Job-Specific-only FULL runs, unselected organization criteria or non-required currency dictionaries | Mixed selected/unselected and empty-library regressions PASS |
| Resume/target loopholes | Approval binds target identity, modules, mode and authorization. Keep legacy ID lock filenames; conservatively exclude simultaneous no-ID/ID runs | Binding mutation and lock regressions PASS. Uncertain writes still halt and reconcile |

Access Group creation/update is not silently enabled by the new target-label mode. Its independent criteria-readback/update contract remains missing in this browser transport. No live tenant authorization was provided for this round. No native or live execution is claimed.

Only the five existing PAD subflows are used. The helper is an installation convenience, not a runtime backend or a PAD importer.
