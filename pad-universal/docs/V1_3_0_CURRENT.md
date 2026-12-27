# v1.3.0 current release candidate

## Start with the compact PAD flow

Use [NATIVE_EDITOR_INSTALL.md](NATIVE_EDITOR_INSTALL.md) for the three installation paths. Install five hash-verified local runtime files, then import five pages into one classic Power Automate Desktop flow. The standard PowerShell editor and JavaScript editor smoke tests must pass on the actual Windows machine. No tenant or production configuration was changed.

After workbook selection, choose the local web operation selector (Yes) or the native Windows form (No). In the web selector choose modules, mode, target, and authorization, then download `SR_Run_Selection.json`. Return to PAD and select that JSON. PAD validates it again. The local webpage makes no network requests, collects no password, token or cookie, and is not an approval to write. The full plan and its fingerprint must be reviewed separately. In the self-contained embedded fallback, the native form is available; the web selector is integrated automatically in the compact file-backed variant.

## Modules

| Module | Candidate capability |
|---|---|
| Screening Questions | Existing implemented create/update/readback |
| Job-Specific Questions | Existing implemented create/update/readback |
| Screening Question Sets | Existing implemented create/update/readback |
| Access Groups | Read inventory and resolve code/ID criteria; save gated |
| Job-Specific Sets | Validate assignment plan; save gated |
| Offer Templates | Validate document and merge tokens; save gated |
| Application Fields | Parse standard/custom, types, validation, options, placements/required toggles, reapproval, visibility, organization scope; save gated |
| Communication Templates | Parse default language and translations, subject, literal plain/HTML body, type and organization scope; read existing inventory, observed type/required merge field/locale usage dictionaries; save gated |

All eight modules default to unchecked. Selecting a review-only module never dispatches a write. Create/Update also require an explicitly authorized integration and separate reviewed approval; status is not inferred from a successful HTTP response. Three existing write modules were regression-tested offline, not live acceptance.

## Universal tenant identity

For an authorized non-test tenant, enter its exact ID and its complete visible banner ending with the ID in parentheses, and confirm the exact banner. The runtime verifies that same complete visible banner before discovery and each dispatch, and binds it to batch approval. No DEV/test keyword is required for this exact-ID mode. A production tenant with no visible identity cannot proceed; obtain independently verifiable current tenant identity evidence before implementing another target mode. Legacy test ID-only behavior is kept for the matching visible test banner; no-ID mode still requires an exact confirmed, unique DEV/test/demo/sandbox label. Company name alone is not sufficient.

This is not permission to change production. Follow customer authorization, change control and separate batch approval. The Access Group criteria-readback gate is not lifted by target selection.

## Sample workbook

`templates/SR_Universal_Sample_Workbook.xlsx` contains an Instructions sheet (explicitly ignored as data), five Application Fields, three Communication Template rows grouped into two templates, and three Access Groups. Values are fictional; replace the example codes with exact authorized tenant codes. The final XLSX was reopened and independently read from its ZIP/XML parts into the real runtime parser: ten objects, no parser issues, text codes and multiline email body preserved. Actual native Windows workbook reader remains NOT_RUN.

For custom application fields, specify an explicit Standard/Custom kind, field type, placements and required flags (No, Yes (Required), Yes (Not Required)), reapproval and visibility. Use None/Email/Custom pattern for free text. Dropdown options may be JSON string arrays. The SF equivalence column is preserved as source metadata, not used as a guessed SmartRecruiters ID. Offer-template and org-field source notes are preserved for review; no undocumented controls are written.

For communications use one row per locale with identical template name/type/criteria. Exactly one locale is default. `NORMAL_MESSAGE` represents the observed generic-message type; other type IDs must exist in the tenant's type dictionary. Required merge tokens are checked verbatim. The captured languages API records locales in use, not necessarily all supported languages; new locale codes are noted, not assumed supported. Rich-text HTML is kept as literal plan content, never rendered/executed by the selector.

Use `Org Field: <exact tenant label> [Code]`, `[ID]`, `[Label]`, or explicit code/ID qualifier. An optional aligned companion label verifies a code pair. Explicit Other org fields = All is allowed for unlisted criteria; blank listed criteria are not interpreted as All. Access Groups must have at least one restricted criterion. Apply to all org fields = Yes is allowed for application fields and templates, and cannot contradict restricted values.

## New capture evidence (sanitized structural summary)

Application Fields HAR: 16 entries, all GET. Organization value responses observed. Screenshots demonstrate editor/controls, not the underlying save/readback contract.

Communication Templates HAR: 19 entries, all GET. Observed:
- `/settings/api/communication-templates` — array of wrappers with template ID/name/type/default locale, channel content, locale metadata.
- `/settings/api/communication-templates/types` — exact type strings.
- `/settings/api/required-merge-fields` — mapping from type to mandatory literal tokens.
- `/settings/api/communication-templates/languages` — locale usage counts.
- `/backoffice/web/criteria/fields` and `/backoffice/web/criteria/<field-id>/values` — criteria metadata. Business codes are actually returned as `crossSystemDataCode`. Several lists return duplicate labels and a nextChunkId, but neither capture shows a continuation request. The shared resolver checks complete inventory, matches codes case-sensitively with leading zeros, and uses returned persisted value IDs. If continuation is not verified, only affected restricted rows are gated; unrelated rows can be planned.

No POST, PUT, PATCH or DELETE was captured in either file. Do not infer such an endpoint from a read path or replay a session with credentials from HAR. The new GET paths are narrowly allowlisted; new POST/PUT paths are denied. Raw HARs and client data are deliberately excluded.

## Remaining evidence to enable saves

In an authorized, disposable test tenant, record sanitized Network HAR with **no method:GET filter**, Preserve log enabled:
1. Application Fields: add one existing standard field, create one dummy custom field (free-text plus one select variant), save, return to its library, reopen the saved field and capture independent readback of type/options, placements/required flags, validation, privacy and org criteria. For updates, edit a dummy and reopen.
2. Communication Templates: create one generic email template with a dummy subject/body, a restricted company code, and one added language; save, reopen and capture content, criteria and language readback. Repeat a dummy update. Capture exact merge-field insertion behavior if required.
3. Access Groups: create or edit a disposable restricted group with an exact duplicate-label code, save, reopen and capture independent persisted criteria/value IDs.
4. For any long organization dropdown: scroll until a second page is requested, or use the normal search UI and record its request and complete results.
5. Record PAD About/version and a native copied single-action file if small-page import still fails.

Redact cookies, authorization headers, tokens, personal data and real client content before sharing. No live tests are implied by any offline result.
