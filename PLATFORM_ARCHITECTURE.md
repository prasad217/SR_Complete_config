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
