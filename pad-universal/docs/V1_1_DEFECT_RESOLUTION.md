# v1.1.1 resolution record

The interrupted implementation was preserved and revised in place. Prior v1.0.0 and the pre-scope v1.1 source/evidence snapshots remain outside this release. The active product now has exactly three modules and one browser-session transport. Credential prompts/storage, public API authentication, obsolete execution handlers, approval logic, workbook sheets and module-specific tests were removed from the delivery.

| Defect / requirement | Implemented resolution | Executed evidence |
| --- | --- | --- |
| Silent radio/info/checkbox answer discard | Fixed-option semantics; reject incompatible supplied answers | Zero-write matrix and lifecycle/DOM tests |
| Currency Values conflicts / ABC inferred as currency | Compare all explicit sources, reject unknown types, validate against tenant dictionary | Zero-write matrix and alias tests |
| Active accepted as Diversity | Field-specific Boolean vocabulary | Boolean regressions |
| Combined scope and historical fill policy | Explicit combined parser; direct/indexed/theme/tint fill resolution; uncertain fill review | JS and PowerShell fill tests |
| Unhandled workbook/assignment fields | Field dispositions; unknown supplied columns/IDs reviewed; external answer fields validated | Revised scope and independent review tests |
| Split/multi-row headers | Two-row header composition and automatic module detection | JS and PowerShell regressions |
| Job-Specific variants/update gates | Recovered scope accordion/search/create/selectors; native text/multi-select/update operations | Historical recovery tests plus all-eight synthetic lifecycle and DOM checks |
| Scope leakage | Scope-specific containers required, detail scope/identity compared | Wrong-scope/selector and lifecycle checks |
| Assignment metadata/rules ignored | Compare supplied metadata, explicit branch/knockout flags, exact triggers; unsupported reason/template/rule mutation reviewed | Zero-write assignment matrix and rule tests |
| 422 persisted inactive state | Reconcile returned identity and full inactive configuration; no repeated create/activation | Create and activation mismatch regressions |
| Stale metadata/active overlap | Fresh organization and overlap reads immediately before affected write/activation | Fresh-overlap regressions |
| Lost response / crash boundary | Durable intent/receipt/outcome; read-only reconciliation | Four crash boundaries and lost-response restart |
| Two resumed workers | run+worker lease, filesystem guard, nonce/CAS receipt | Multi-process ownership and stale-receipt tests |
| Approval crash invalidated context | Immutable hashed filenames, checkpoint before approval, resumable APPROVAL state | PowerShell old-context survival and JS approval-interruption tests |
| Browser error missing from dashboard | Persist guard-error outcome and report before halting | PowerShell actual-report regression |
| Embedded source/paste generation | Complete five pages, syntax/equivalence/reference/interpolation checks; safe literal terminator newline; source-hash browser cache key | Embedded and PAD static results |
| Disabled/read-only native controls | Reject value/type changes before setters/events; preserve permitted unchanged controls | Disabled title/type and read-only title DOM regressions |
| Performance measurement fidelity | Compact durable runner; fixture set list corrected to captured summary envelope; final runtime hashes pinned at benchmark start/end | Final four-scale measured results |

Reconstructed functions are explicitly labeled in capability/source registries. Historical source tests, integrated fixture tests, PowerShell tests and scale execution are separate result sets. No offline result is labeled as native PAD or live vendor validation. Precise unresolved contracts are listed in CAPABILITIES.md.
