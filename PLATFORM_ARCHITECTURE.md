# SmartRecruiters platform foundation

## Baseline

The implementation branch starts at `8af96af` on GitHub. The original checkout has local changes and is kept separate. The bundled 3 December 2026 contract snapshot contains 325 operations across 31 API families and 59 feature categories. The existing client classifies 273 as current customer operations, including 137 reads and 136 changes. The remaining 52 are reference entries. The webhook inventory contains 54 event types. These counts describe the bundled evidence and can change on a subsequent contract refresh.

The 8 December 2026 recheck compared the official Swagger index and all 30 referenced vendor specifications with the bundled route inventory. No routes were added or removed. The partner assessment application YAML uses numeric response keys for two statuses, which the bundled JSON represents as strings. Four additional standard-choice lookups come from vendor guides. The registry uses the client’s HTTP-method review classification and leaves tenant entitlements and undocumented idempotency unknown.

| Component | Reuse and next engineering concern |
| --- | --- |
| `catalog.py`, `contracts/`, provenance manifests | Reuse operation identities, validation and bundled source data. Export one canonical inventory with exact schema pointers and provenance. Keep tenant access unknown until tested. |
| `server.py`, `hosted_server.py`, `engine.py` | Reuse the session boundary, fixed vendor transport, request validation and reviewed write flow. General plans and receipts need durable persistence and cross-process coordination before production use. |
| `assistant.py`, `wizard.py`, `workflows.py` | Preserve deterministic guidance, local model selection and the existing guided operations. Separate provider transport from governance. Model output must remain a proposal. |
| `question_import.py`, `question_batches.py`, `question_creation.py`, `question_chat.py`, `question_reports.py`, `templates/` | Reuse workbook validation, correction, scoped duplicate checks, simulation ledger and reporting. General configuration imports need their own typed resource mappings and independent verification. |
| `question_browser_plan.py`, `question_browser_runner.js` | The baseline has a specialized question planner and demo runner. A production connector needs an authorized operation contract, explicit origin allowlist, reviewed commands, job identity and independent result verification. The website owns planning and approval. |
| `event_service.py`, webhook inventory | Keep signature verification and separate event processing. Confirm durable delivery, credential isolation and tenant ownership before using events to trigger production changes. |
| `web/`, `tests/`, Render blueprint | Extend the existing client and tests without a framework migration. Production hosting needs authenticated project ownership, tenant isolation, durable audit records and secrets management. |

## Provider decision

- Built-in guidance works without a model. Local Ollama runs through this workstation's loopback address and is an explicit selection.
- OpenAI describes a local/open-source Sign in with ChatGPT flow that separately authorizes eligible Responses API usage. The Workbench's local edition is a candidate for that integration. The baseline has no tracked project license, so public repository visibility alone does not establish open-source status. Registration, the account grant, secure token storage, refresh, disconnect and streamed inference need a dedicated implementation and test. The preview requires streaming and `store: false` and limits supported request fields and tools.
- Remotely hosted Plan usage requires OpenAI participation. Website identity sign-in is a separate limited trial. A Plus subscription and a public GitHub repository do not establish approval for this hosted application.
- OpenAI's separate API credit benefit currently lists eligible Pro and Business subscriptions. It does not list Plus. A separate OpenAI API credential or enterprise provider requires explicit configuration. Paid calls stay disabled until a budget and enforceable spending controls are implemented and approved.

Source documentation [OpenAI local plan usage](https://developers.openai.com/siwc/token-sharing-open-source), [model discovery and streaming](https://developers.openai.com/siwc/token-sharing-open-source/models-and-inference), [token refresh and revocation](https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions), [preview limits](https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations), [website sign-in](https://developers.openai.com/siwc/website), [API credit eligibility](https://developers.openai.com/api/docs/guides/chatgpt-api-credits), [SmartRecruiters API policy](https://developers.smartrecruiters.com/docs/the-smartrecruiters-platform).

## Delivery order

1. Export searchable, versioned API evidence and show provider availability. Use existing operations and contract files as the source of truth.
2. Add typed desired-state and observed-state records, compare them deterministically and produce dependency-aware proposals with evidence and unresolved inputs.
3. Store approvals, per-item execution intent and independent readback durably. An uncertain write requires reconciliation before retry.
4. Add authorized, narrowly scoped execution adapters and tenant-specific integration tests. Apply the same plan and verification contracts to supported API and browser adapters.

## Rollback

The first increment adds a public-contract export and provider diagnostics with no database migration. Revert its Git commit or run the baseline commit. Existing workbooks, session data and bundled evidence do not require migration for rollback.

## Universal configuration implementation

The recoverable starting point is `baseline/platform-foundation-c37ce5e`. The implementation lives on `codex/platform-implementation`. The API browser, assistant, workflows and specialized Questions page remain available alongside **Configure**.

| Boundary | Implementation |
| --- | --- |
| Desired configuration | `configuration_workbook.py` reuses the bounded XLSX, XLSM and CSV reader. It accepts the existing question workbook layouts, typed module sheets and a mixed `Configurations` sheet. Proposals keep cell addresses for identifiers and mapped values, including external lists and question answers. Standard questions and unrecognized sheets appear in the review exclusions. |
| Comparison | `configuration_platform.py` tracks target identity, stable observed ID, exact before values, version, dependencies and expected readback. Duplicate titles or IDs, incomplete scope, dependency cycles and unknown inputs require review. |
| Governance | `configuration_store.py` holds browser-session-owned synthetic projects, tenant IDs, snapshots, plans, approvals, execution state, leases, verification and audit events in SQLite WAL. Approvals bind tenant, revision and plan fingerprint and expire in 30 minutes. Starting a batch reserves a new project revision and makes competing old plans stale. |
| Execution | An operation records durable `SAVE_INTENT` before applying an effect. A separate read transaction compares its exact synthetic record ID and values. Verification can resume after interruption. An unconfirmed effect can be recorded and halted. |
| Connector | The Manifest V3 package uses versioned external messages, a project challenge, an extension ID bound to the local project, and a short-lived command permit fetched by the service worker. The worker trusts its paired loopback origin and packaged schema. It persists its save intent and checks the synthetic record in a fresh storage read. The connector receipt is reported separately from backend simulator verification. |
| Providers | The gateway validates all structured proposals. An injected fixture exercises the ChatGPT plan model discovery and streamed response protocol. Built-in chat and local Ollama remain available independently. The web app has no connected ChatGPT plan transport. |
| Coverage | `business_actions.py` builds and exports 353 rows from 325 bundled operations and 28 product actions. It includes evidence, permissions, dependencies, update semantics, verification, recovery, status and blockers. Public contract presence is distinct from effective permissions or a verified tenant write. The signed-out SmartRecruiters browser blocked fresh tenant discovery. |

### Comparison and data model

| Mode | Deterministic decision |
| --- | --- |
| Automatic | Create an unambiguous missing resource when the module snapshot is complete. Update supplied properties on a unique existing record. Skip unchanged targets. |
| Create missing and skip existing | Plan creation for missing targets and leave matching records as they are. |
| Update existing | Require a single existing identity and overlay supplied fields. |
| Merge | Overlay supplied scalar values and combine ordered lists without duplicate entries. |
| Replace configuration | Replace the mapped configuration values of one existing resource and keep its ID. Missing required fields block the proposal. |
| Synchronize | Synchronize the managed values from the workbook. Preserve unlisted records and keep unmatched list values because removal semantics are unknown. |
| Compare only | Return evidence-backed differences without an executable action. |
| Migrate | Require an explicit `SourceKey` and use the supplied desired values. Cross-tenant transfer is unavailable. |
| Manual review | Preserve the proposal and reasons without a write action. |

There are 23 typed module schemas. Job fields, organization fields, field options, departments, predefined locations and both question scopes have synthetic creation and update. The other schemas support review and comparison. Generic sheets have a `Key` column and module property names. Mixed CSV or `Configurations` sheets add `Module`. Separate `Values` sheets use `Module`, `Key`, `Property`, `Value` and optional `Order` for list properties. Ordered rows require unique explicit positions and preserve the source cell for each position. Use `|` to delimit inline values or dependencies. A field option uses a parent-qualified key such as `grade/a` and one explicit dependency such as `job_field:grade`. A dependency must be uniquely observed or satisfied by the ordered batch. The configuration registry JSON exposes every schema and required property.

Synthetic snapshot imports can declare complete coverage for specific modules. Unknown coverage, missing data, ambiguous identities and unavailable adapters produce distinct evidence and fail closed. Immutable snapshots preserve coverage for each revision. Identical draft plans reuse their existing reference when the workbook, mode, decision and configuration revision match.

### Approved connector batches

The website binds an approved plan to one extension, persists the current operation and increments the project revision. It dispatches one operation at a time with a short-lived claim. The worker validates its pairing, plan, tenant, command and values. It saves a checkpoint before changing local fixture storage and independently compares the resource ID and exact persisted values. After receipt validation, one database transaction records the verification, advances the plan and preserves completed identifiers. The report distinguishes verified creation, verified update and an existing identical record. Duplicate command delivery rechecks the saved outcome.

A reload resumes by reading the existing command before issuing another. A command claimed by the connector is never dispatched again as an approved write. If a worker returns no checkpoint after the lease window, the operation needs reconciliation. A plan that was started in the simulator can switch to the connector while all its execution rows are untouched. Project-level revocation removes the server binding and expires unclaimed commands when no connector batch is active.

### Read-only configuration discovery

The local Workspace uses the existing authorized connection and a fixed GET allowlist to read job fields, organization fields, departments, predefined locations, hiring processes, application-field definitions and access groups. It supports bounded cursor pagination, tenant verification, normalized inventory, per-module status, search and comparison. Hiring process and access group rows project identity and names. The official discovery API does not persist customer observations, transfer them to the extension, approve a plan or submit changes. Public operation coverage and separately documented product actions are available from `/api/business-actions.csv` and `/api/business-actions.json`.

### Hosted database and identity design

Use managed PostgreSQL for production persistence. Bring forward separate tables for principals, principal-to-tenant grants, projects, snapshots, plans, approvals, execution items, verification receipts, connector pairings and append-only events. Each resource row carries a tenant ID. Enforce cross-table tenant identity with composite foreign keys, a unique tenant-scoped external ID, and row-level policies based on the authenticated principal. A trusted OIDC session must map the user to an approved tenant grant. Persist only principal IDs and secret references in execution records. Tenant authorization and credential handling must precede live connector access.

Use one locked plan revision when approving, a transaction for each claim and a separate transaction for verification. A production worker should claim via row locks and `SKIP LOCKED`, record an expiring lease and fencing token, and commit the intent before contacting SmartRecruiters. Keep the fencing token for reconciliation and prevent a replacement worker from replaying an uncertain write. Preserve an immutable before-state and verification hashes. Use a managed backup, a restore drill and an audit retention policy. The running implementation uses SQLite for local projects. The PostgreSQL transport, production identity mapping, migration tests and monitored worker remain deployment gates.

### Remaining discovery and implementation checklist

- [ ] Obtain authenticated read-only access to an authorized demo tenant. Compare its visible Settings modules and entitlements against the matrix, including regional, licensed and role-dependent modules.
- [ ] Have SAP or the tenant owner identify approved contracts and exact permissions for both question library scopes. Prior sanitized captures establish some browser behavior. They leave some types, in-use updates, lookup completeness and integration authorization unresolved.
- [ ] Confirm per-module scope completeness, identity, idempotency, replacement semantics, exact verification and approved recovery for question sets, hiring processes, approval rules, organization bulk imports, roles, career sites and compliance.
- [ ] Verify Chrome installation and native service-worker suspension on a clean browser profile. The package and worker behavior were validated with fixtures. Full browser installation and live tenant interactions remain unverified.
- [ ] Implement production auth, tenant allowlisting, durable database migrations, worker fencing and connector device authentication before any live universal execution. The loopback connector permits synthetic commands only.
- [ ] Verify ownership and distribution rights before applying a license or requesting local OpenAI registration. Complete granted-scope testing, token storage, revocation and observed usage against an authorized account.

### Sprints 8–10

| Sprint | Work to take forward | Acceptance evidence |
| --- | --- | --- |
| 8 | Verify native Chrome with the unpacked connector, import the signed-session and configuration database pair on the Mac, and reconcile the original interrupted plan. Expand the read-only tenant matrix against verified roles and entitlements. | A fresh browser profile and the existing profile each produce an export with six connector receipts. Authorized discovery distinguishes documented, inaccessible and unknown capabilities. |
| 9 | Build the PostgreSQL migration and OIDC principal-to-tenant grants. Scope every hosted project and connector device to approved tenants and origins. Add worker fencing, encrypted credential storage and restore drills. | Cross-tenant tests, revocation, upgrade and rollback drills, and security validation pass on an isolated staging service. |
| 10 | Add approved live adapters one contract at a time and complete local ChatGPT registration if eligible and authorized. | Each enabled adapter has a confirmed permission, exact readback and recovery contract. The provider demonstrates consent, renewal and revocation against an approved account. |
