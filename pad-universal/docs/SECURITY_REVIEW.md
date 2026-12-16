> v1.2.0 scope extension: the existing three write modules remain active. Three additional logical queues are validation/planning/reporting gated as described in CAPABILITIES.md. The five-page contracts below are retained. No credential provider or OS HTTP client was added.

# Runtime security review

Reviewed sources: universal.js, browser-adapter.js, runtime-bridge.js, windows.ps1, dashboard.html and all five generated pages. Executed evidence includes blocked wrong tenant, expired session, forbidden endpoint, changed plan/baseline, stale receipt, dual-worker resume, pre-save cleanup, lost-response reconciliation, CSV escaping and HTML escaping. This is a source review and offline regression result, not an external security certification.

No credential entry, OAuth client, API-key storage, browser cookie reading, session-token extraction or separate authentication remains. Browser-native XMLHttpRequest automatically uses the existing same-origin authenticated session. The code never reads document.cookie, browser credential databases or authorization headers. Expired sessions require manual sign-in. Password fields, authentication/permission alerts, blocking dialogs, origin, settings route and the visible approved test-tenant banner are guarded before each browser dispatch. Disabled/read-only editor fields are explicitly rejected before any setter or synthetic change event can mutate them. Redirected/non-JSON results fail; uncertain writes reconcile.

## PowerShell command categories

| Category | Commands / .NET operations | Purpose and scope |
| --- | --- | --- |
| Local data serialization | ConvertTo/From-Json, Base64 UTF-8 codecs, Add-Member, collection/property operations | JSON data packets only; workbook values never interpolate as code |
| Local workbook reads | Add-Type for System.IO.Compression, ZipFile/XML readers, File/Directory, SHA-256/Get-FileHash, literal-path reads | Selected XLSX/XLSM OOXML only; macros, Excel automation, external workbook links and formulas are not executed; XML DTD/entity resolution is prohibited |
| Local dialogs | Add-Type Windows.Forms/Drawing; file pickers, MessageBox and form controls | Workbook selection, module/policy/tenant settings, batch approval and stopped-worker confirmation |
| State and reports | FileStream WriteThrough/Flush, File.Replace/Move, Get-Content, Add-Content, Set-Content, Get-ChildItem, Remove-Item, ConvertTo-Csv | Generated run/lock files under LOCALAPPDATA/SR_Universal; selected checkpoint resume; owned lock cleanup only; no configuration deletion |
| Display | Start-Process with one generated dashboard.html path | Opens the local report in the default browser; no shell command text supplied by workbook |
| Control and time | throw/try/finally, DateTime/Guid, environment lookup, Group/Where/ForEach-Object | Deterministic flow, bounded operations and reporting |

The runtime contains no Invoke-Expression, download/execute behavior, Invoke-WebRequest, Invoke-RestMethod, shell invocation, arbitrary process arguments, policy changes or security-control changes. Development scripts may invoke Node/Python/PowerShell compilers and local fixture servers; they are not called by the PAD runtime.

## Network destinations and operations

The browser attaches to the already signed-in SmartRecruiters tab and navigates to `https://www.smartrecruiters.com/settings/screening-questions/library`. The browser guard permits HTTPS `www.smartrecruiters.com` or `smartrecruiters.com` on settings routes only. All XHR paths are relative and allowlisted; there are no third-party destinations or PowerShell network calls. Normal editor/search controls may cause the application's own ordinary requests. Browser/extension standard product traffic is outside these scripts.

| Method | Same-origin path | Reason |
| --- | --- | --- |
| GET | /settings/api/screening-questions and /{id} | Question inventory/detail readback |
| GET | /settings/api/screening-questions/library-questions with JOB_SPECIFIC/page/size | Historically recovered scoped paging |
| POST | /settings/api/screening-questions/org-questions or /jssq | Historically observed/recovered scoped creation; explicit integration permission required |
| GET | /settings/api/dictionary/currencies | Currency dictionary |
| GET | /settings/api/criteria-question-sets and /{id} | Set inventory/detail readback |
| POST / PUT | /settings/api/criteria-question-sets and /{id} | Captured inactive creation, full update and activation |
| GET | /backoffice/web/criteria/fields and /{fieldId}/values | Organization metadata and values |

These historical browser endpoints are not represented as documented public APIs. They require explicit user authorization in settings and remain subject to current tenant/vendor permission. No new undocumented route or guessed pagination query is executed. The unused /activate route is in the defensive route allowlist but the engine uses the captured full PUT activation contract.

Only batch-approved configurations execute. Each operation and request is checked against replay fingerprints; a nonce/CAS guard prevents stale receipts. Unknown write outcomes and partial persistence do not trigger retries. Local ownership guards prevent two local workers from dispatching the same run; distributed locking is not claimed.

Logs contain no cookies, credentials or raw request/response headers. Durable checkpoints, plans, outcomes and reports necessarily contain configuration names/text, organization IDs and approved email content for recovery. Treat these local artifacts as confidential business data; do not put secrets or personal applicant data in implementation workbooks. The delivery includes fictional fixtures only, no raw HAR, live run folder, customer workbook or recovered archive. Reports use textContent and Base64 data, with CSV formula-prefix escaping. Original values stay data even if they contain quotes, percent signs, backticks or PowerShell-like syntax.

The v1.1.2 dependency refresh uses only the already-allowlisted same-origin Screening inventory GET. It compares saved record/canonical IDs, scope, question content/type/Diversity, variant metadata and answer identities against the approved snapshot. No new destination, credentials, mutation route or subflow was added. Unknown writes, contradictory reconciliation and authentication/integrity errors still halt. Resume reissues reads rather than trusting receipts captured before a pause.
