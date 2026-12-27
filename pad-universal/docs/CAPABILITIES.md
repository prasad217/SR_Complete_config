> **Current v1.3.0:** Read [V1_3_0_CURRENT.md](V1_3_0_CURRENT.md) for the new modules, crossSystemDataCode, exact non-test tenant targeting, selector and current evidence. Earlier text below describes the previous release.

> **v1.2.2:** Access Group/Screening Set organization criteria code/ID resolution corrected; write capability gates unchanged. Communication Templates and Application Fields are in discovery, not delivered write modules.

> v1.2.1: target identification may use an exact confirmed visible DEV/test/demo/sandbox label when the tenant ID is absent. This does not establish API authentication or enable gated Access Group writes. No live authorization was provided; native/live acceptance is NOT_RUN.

# Capability matrix

| Configuration | Create / update in this PAD runtime | Independent verification | Classification / gate |
|---|---|---|---|
| Screening Questions | Implemented through captured normal editor controls | Full persisted fields, identity and scope | Browser automation supported; synthetic/DOM PASS, live NOT_RUN |
| Job-Specific Questions | Implemented, separate scope, established eight variants only | Same full persisted checks and scoped identity | Browser automation supported; synthetic/DOM PASS, live NOT_RUN |
| Screening Question Sets | Implemented create, assignment-preserving update, activation | Full strict detail readback, canonical criteria, assignments and knockout | Internal endpoints observed; synthetic PASS, live NOT_RUN |
| Job-Specific Question Sets | Disabled | No captured inventory/association contract | Partially supported: parsing/planning/reporting only. Do not repurpose Screening Set endpoints. Need exact target job/set definition plus authorized inventory/save/readback evidence |
| Access Groups, browser session | Disabled after canonical preflight | Captured list verifies ID/name/description only, no criteria | Internal GET/POST observed. Need independent persisted criteria readback; updates also need observed update contract. No tenant-specific IDs hardcoded |
| Access Groups, public API | Not wired into session-only PAD transport | Public GET-by-ID documented | Official API supports GET/POST/PUT/DELETE; requires a separately approved API credential provider/scopes and acceptance. No undocumented browser route is inferred from it |
| Offer Templates, Settings/Admin | Disabled | No captured independent template metadata/document readback | Partially supported: parser, local document checks, planning, persistent error reports, diagnostic script. Need inventory, upload, metadata save, download/readback and tenant merge-token dictionary |
| Offer / Job Properties | Not dispatched here | Catalog contract evidence only | Official configuration operations classified individually in API_COVERAGE.csv. Read support does not imply write support |
| Hiring Processes | Not dispatched here | Catalog evidence only | Official reads/catalog classification; admin writes not yet investigated |
| Approval Workflows | Not dispatched here | Catalog evidence only | Approval-instance actions are not workflow-definition configuration |
| System Roles | Not dispatched here | Catalog evidence only | Role assignment/read is distinct from editing role definitions. Admin writes not yet investigated |

All methods in the recovered 325-operation catalog are classified by exact method/path. That is catalog coverage, not 325 implemented PAD operations, a complete current vendor inventory, or independent endpoint acceptance. Missing P1 admin contracts remain Not yet investigated. No deletes are enabled in PAD.

## Existing retained gates

Unknown or contradictory persisted metadata never verifies. Reconciliation is read-only. Unknown write outcomes halt. Deterministic set validation/conflicts skip only that set. Activation errors preserve inactive IDs; do not recreate. Existing assignments, conditional branches and knockout rules omitted from an update are preserved. Library identity, required metadata and triggering answers are independently refreshed before set save and before activation.

Organization cursor continuation requires an observed permitted request parameter. A response token alone does not enable guessed pagination. A GET Link next page cannot be treated as a complete inventory. Access Group criteria require every active organization field, exact resolved values or explicit All, and at least one restriction. Blank fields never mean All.

ONE_HOUR rejection delay is implemented from historical evidence. Documented 2/5-day tenant enum mappings remain gated. Active-set overlap is conservative; undocumented organization matching precedence is never assumed.

## Live validation still required

1. Installed-version native PAD paste and execution on Windows, including embedded JavaScript language support and Windows PowerShell 5.1.
2. Explicitly authorized DEV/test tenant banner, permissions and current editor/endpoint acceptance, all supported types and update restrictions.
3. Full criteria readback / update method for Access Groups, or separately approved public API credential integration.
4. Job-Specific Set product model and exact inventory/save/association contracts.
5. Offer Template inventory/upload/edit/download contracts, tenant merge fields, availability/date/language options, DOC binary validation and real converter acceptance.
6. Original client workbook compatibility; delivered templates are fictional reconstructions.

Historical working code and raw customer evidence remain outside the public release.
