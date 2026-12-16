> v1.2.0 scope extension: the existing three write modules remain active. Three additional logical queues are validation/planning/reporting gated as described in CAPABILITIES.md. The five-page contracts below are retained. No credential provider or OS HTTP client was added.

# Runtime and variable contracts

| Variable | Producer | Consumer / meaning |
| --- | --- | --- |
| BootJson, Boot | WorkbookReader | Main: READY/CANCELLED/ERROR, initial encoded frame |
| Browser | Main attachment | Both browser subflows; existing signed-in Chrome tab |
| FrameB64 | Bootstrap/ReportEngine/receipt | UTF-8 JSON Base64; compact mutable capsule or restored full context |
| TickB64 | LibraryLookupEngine | ReportEngine: NEED_CONTEXT, REQUEST, APPROVAL, OUTCOME, COMPLETE, ERROR |
| ControlJson, Control | ReportEngine/receipt | Main: REQUEST, CONTINUE, HALTED, COMPLETE, CANCELLED |
| RequestB64 | Control | DispatchRequest: allowlisted browser request, integration authorization, exact tag |
| PollJson, Poll | Browser dispatcher | Pending condition and encoded response |
| ResponseB64 | Browser dispatcher | Durable receipt; status/body, no cookies/headers |
| LeaseStatus | Local ownership check | LEASE_OK before actual transport; failure exits |
| ScriptError | PAD PowerShell action | Any infrastructure error stops before advancing |
| EngineCycle, PollIndex, Finished, ButtonPressed | Main/Dispatch | Bounded loops, terminal state and final dialog |

Only FrameB64, TickB64, RequestB64 and ResponseB64 are interpolated into executable literals; their contents are generated JSON encoded as Base64. Workbook text is never source. Scripts return ordinary strings, not Promises. No subflow input/output parameter setup is required: variables are shared in one flow.

State: DISCOVER → APPROVAL → EXECUTE → COMPLETE. An interrupted APPROVAL returns to approval. Immutable context files have SHA-derived filenames; writing a new context cannot invalidate an older checkpoint. Compact checkpoints contain version/run/directory, phase/settings/cursor, trace/reconciliation, approval fingerprint, timestamps, context path/hash, worker ID and current object key. NEED_CONTEXT restores the hashed context and verified outcome history before resuming.

ReportEngine persists WRITE_INTENT before dispatch. A trace entry contains the exact request, response initially null and a unique nonce. Receipt completion uses an exclusive filesystem guard and cursor/nonce compare-and-swap. Confirmed receipts replay without dispatch. Resume with any prior write trace clears that trace and enters read-only reconciliation; absence of a matching record does not authorize a retry.

Batch and per-operation fingerprints detect accidental changes; SHA-256 protects context integrity. They are not signatures protecting against a malicious local administrator. Fresh update baselines, scoped duplicate lookup, current organization metadata and active-set overlap checks run before affected writes. A worker lease identifies both run and process owner, with a 120-second stopped-worker takeover boundary. Ownership is checked before transport and receipt/report handling. It is local to the Windows user/machine.

Canonical objects retain source cells, original values, normalized configuration and per-field dispositions. Blank fields are preserved/unspecified, supported fields implemented, established informational Decision/Notes/Comments/Region retained without controlling writes, and unhandled supplied configuration requires review. New Question Set defaults are inactive, pictures false, Required false and visibility false; omitted existing assignments/flags/rules survive updates. Workbook order leads.

| Outcome | Meaning |
| --- | --- |
| CREATED_VERIFIED / UPDATED_VERIFIED | Actual write and separate matching detail readback |
| EXISTING_VERIFIED | Independently discovered identical configuration; no write |
| RECONCILED_VERIFIED | Unique complete persisted match after uncertainty; no repeated write |
| TEXT_VERIFIED | Exposed fields match but persisted text size is absent; partial success |
| CREATED_INACTIVE | Complete inactive set independently matched after partial success/conflict; activation unresolved |
| FAILED_PRE_SAVE | Owned draft cancelled and cleanup independently observed before Save |
| WRITE_UNCONFIRMED | Write may have persisted; halt and reconcile |
| REVIEW_REQUIRED / CONFLICT / VALIDATION_FAILED | Inspect precise code, message, original values and source row |
| STANDARD_NOT_CREATED | Standard question excluded from custom creation |

Every outcome is flushed to journal.jsonl. report.json, report.csv and dashboard.html are folded snapshots, normally every 20 records and on coded errors/halts/final completion; they can lag the journal during a run. Context reconstruction uses authoritative journal outcomes even if the verified-question cache write was interrupted. The HTML dashboard contains all HTML/CSS/JS and refreshes its own actual snapshot; it can also load a report JSON. Verified throughput excludes partial/inactive/unconfirmed results.

The v1.1.1 outcomes additionally include DUPLICATE_SKIPPED and ACTIVATION_FAILED. Known deterministic conflicts continue to the next independent configuration; a verified inactive record retains its ID and lifecycle state. Unknown writes/security failures still halt. Both assignment response schemas and knockout key variants are preserved; missing metadata cannot verify a false default.

Separate execution.json/csv and errors.json/csv share the durable journal. The included example-run folder is the actual synthetic mixed-batch report, with exact runtime filenames.

For v1.1.2, setView/equivalent share strict baselineAssignments and baselineKnockout normalization with planning and reconciliation. Both simultaneous representations must agree, including order/flags and null-versus-configured knockout state. Contradictory recovery readback remains WRITE_UNCONFIRMED and halts. Referenced Screening dependencies are refreshed by saved IDs through the existing bulk GET before a set save/update and again before activation; cached results are not shared between sets or boundaries. Resume discards read receipts while retaining reconciliation for prior write intents.
