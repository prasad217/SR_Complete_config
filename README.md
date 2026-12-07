[Deploy free on Render](https://render.com/deploy?repo=https://github.com/prasad217/SR_Complete_config) · [Hosting instructions](DEPLOY.md)

# SR Workbench V4

A local SmartRecruiters API workspace with feature boxes and conversational actions.

Choose a feature, choose a documented action, and answer its questions in chat. Business actions do not require completing an API form. Advanced API tools remain available in a collapsed panel for optional inputs, JSON payloads and sensitive reads.

## Start

Requires Python 3.10 or newer and an internet connection if dependencies need installing.

On macOS, open `start_mac.command`, or run these commands from the extracted `SR_Workbench` folder:

```bash
python3 bootstrap.py
```

On Windows, open `start_windows.bat`, or run `python bootstrap.py`.

The bootstrap checks for `jsonschema` and `certifi`. If missing, it creates a project-local `.venv` and installs `requirements.txt`. It opens http://127.0.0.1:8792. Keep the terminal open; Ctrl+C stops the server. If that port is already in use, stop the previous preview or use `python3 bootstrap.py --port 8794`.

For a preview that cannot connect to an instance:

```bash
python3 server.py --demo-only --open
```

## Use chat

Try these in Job fields:

- `Is there a job field named Salary?`
- `Create a job field with label Annual Bonus`
- `Rename job field Salary to Annual Salary`

The assistant reads field configuration for name searches. It distinguishes exact from related matches and does not report a definite absence if its result is incomplete.

For creation, it asks for missing required details such as category and visibility. Completed job-field create/update requests execute automatically in demo mode, or after you connect and enable live changes. Other changes ask for confirmation in the conversation. All changes still pass the API schema validator. A successful submission is reported separately from a verified read-back result.

For other operations, choose a feature and an action. For example, Candidate details → Get candidate asks for the candidate ID. Career sites exposes the read operations actually published in the catalog. It does not invent create or update actions for read-only resources. Complex object maps, unions and arrays may require JSON in the conversation or Advanced API tools. File actions accept a chat attachment.

The built-in assistant handles field questions and guided actions without an AI service. Broader free-form intent interpretation requires an installed local Ollama model, selectable in Assistant settings at `127.0.0.1:11434`. No paid AI provider is configured. Arbitrary free-form requests are not guaranteed to resolve without a model; model-generated inputs remain subject to the same operation allowlist and validator.

## API coverage

Snapshot: 3 December 2026.

| Coverage | Count |
| --- | ---: |
| Feature boxes, including reference-only boxes | 59 |
| Catalogued HTTP operations | 325 |
| Current customer operations | 273 |
| Customer reads | 137 |
| Customer changes | 136 |
| Partner / legacy reference operations | 52 |
| Published webhook event names in the event inventory | 54 |

Every operation is assigned to one feature. Feature boxes include candidate details, candidate files, application values, access groups, approvals, career sites, jobs, positions, job ads, fields, departments, locations, hiring processes, offers, interviews, scheduling, users, notifications and webhooks. Select Partner & legacy to inspect reference-only integrations. Those operations are blocked from the customer executor.

The source scope is all 29 OpenAPI entries in the official Swagger initializer, the Notifications specification linked by its official overview, and four official Common Elements guide lookups. That is 30 published specifications plus one guide-derived contract. This is the documented scope of this snapshot, not a guarantee that a tenant licenses or authorizes every operation or that private APIs are included.

- `SmartRecruiters_All_API_Operations.csv`: full searchable operation list, methods, paths, scopes and availability.
- `SmartRecruiters_All_API_Operations.json`: machine-readable operation inventory.
- `SmartRecruiters_All_API_Operations.md`: operation tables grouped by feature.
- `SmartRecruiters_Webhook_Events.json`: event names and callback definitions. These 54 events are not additional executable customer HTTP actions.
- `contracts/`, `contract_sources_*.json`, `swagger-initializer.js`: bundled source contracts and source evidence, including hashes and source inconsistencies.

The current GET `/jobs` specification does not declare custom `propertyId` / `propertyValueId` query filters. Field-name questions use configuration reads instead. Screening-answer reads do not imply a published create-screening-question configuration endpoint.

## Connect an instance

1. Open Connect instance.
2. Choose an authorized API key, OAuth client credentials, or an existing bearer token. Do not enter a login password.
3. Optionally supply the expected company ID. A mismatch rejects the new connection.
4. Test & connect. Company configuration and a jobs read are tested independently. The company identity must be verified before live changes can be enabled.
5. Enable Allow live changes in this session when you want chat changes to execute.

Credentials remain in local server memory. Sessions expire after one hour of inactivity; reconnecting clears pending plans and disables live changes. Individual APIs still require the correct scopes, tenant permissions and product entitlement. A successful connection does not prove access to every endpoint.

All vendor requests use `https://api.smartrecruiters.com`. Arbitrary destinations, redirects and authentication overrides from chat are blocked. The local server binds to loopback and uses origin checks, session cookies and CSRF validation. Keep it local; this package is not a hosted multi-user service.

## Community workflows

The Workflows page provides chat-driven job enrichment and salary-component calculation. See `AUTOMATION.md` for the two source posts, actual API behavior, approved-rule mapping and the optional authenticated webhook receiver.

## Results and limitations

The included synthetic demo proves interface and orchestration behavior. Unknown generic demo reads may return empty sample results; they are not evidence about your instance. Reads, prepared changes and verification outcomes appear in Activity. Session results can be downloaded. Single-use write plans expire after ten minutes, and matching GET routes are used for read-back where available. Asynchronous acknowledgments and unverifiable operations remain explicitly unverified.

Writes are not retried automatically after an uncertain response. Inspect the tenant before retrying. Concurrent changes can invalidate prepared plans. The runtime does not persist credentials, conversation or result payloads to disk. Downloaded exports can contain business data; handle them according to your own requirements.

Live SmartRecruiters execution, real local-model inference and public webhook delivery have not been tested. Published API schemas may omit business constraints and are not a substitute for tenant testing. This package does not claim production readiness or implement an AI agent with unrestricted system access.

## Verification

Run the Python checks from this folder:

```bash
python3 -m unittest discover -s tests -q
```

The optional UI checks use Node and jsdom as a development dependency. With a demo-only server running on port 8792:

```bash
npm install
npm run test:ui
```

Set `SR_TEST_URL` to another local demo server URL if necessary. The UI checks use an in-process DOM and demo HTTP requests; they do not automate or modify a tenant. The application itself has no Node dependency. The local checks have passed; real tenant changes and hosted provider behavior need separate validation.

## Strict read-only server

Run `python3 bootstrap.py --read-only --port 8794` to lock every session to GET requests. The backend blocks enabling changes, write preparation, submission and non-GET transport calls, including in demo mode. Reconnecting preserves the lock. Existing API keys and access tokens are supported; OAuth token creation is disabled in this mode. Credentials remain in server memory.

## Field discovery and readable results

Chat understands active/inactive (including “in active” and “not active”), visible/hidden and required/optional field filters. Filters apply to explicit API values: missing status is reported as unknown. “Show all fields” clears filters. Field definitions use readable cards with status, category/type when supplied, availability, and collapsible identifiers and organization rules. Action URLs stay in the full API response; choices buttons use registered GET operations. Update controls are hidden under the read-only lock.

## Question workbook import

Open **Question import**, or choose **Screening questions** / **Job-specific questions** on Features. Upload an existing `.xlsx` or UTF-8 `.csv` workbook. The web reader uses the retained PAD WorkbookReader header aliases and canonical question fields: title, question, type, inputSize, selectionType, diversity, currency and answers. It detects screening/job-specific sheet names, question categories/section markers, and separate screening answer sheets. Hidden sheets are skipped; Excel filters do not exclude rows.

Review source sheet/row, mapping, answer conflicts, missing values and duplicate titles. Standard questions are skipped. Blank Diversity becomes No; explicit Yes is preserved for screening and flagged for job-specific questions. No formulas, macros, worksheet links, tenant requests or saves are executed. Limit: 5 MB file, 25 MB expanded ZIP, 5,000 selected question rows. Download review JSON or canonical automation JSON. Canonical export is an unapproved review artifact, not proof of creation or duplicate reconciliation against SR.

**Current boundary:** live question creation is disabled at the UI and server. The private captured creation requests were unavailable during implementation; no undocumented endpoint or authentication transport is assumed. Existing Power Automate, extension and question-engine projects are unchanged. Tests cover synthetic fixtures matching retained template headers; compatibility with the user's two current workbook files still needs a real upload test.

### Creation engine implementation
`question_creation.py` implements reviewed-batch creation with an explicitly supplied `QuestionTransport` (`find`, `create`, `get`). It checks existing records, stops on conflicts, records save intent, verifies all supported question fields after creation and never retries an uncertain save. Read-only reconciliation can identify a successful save after a lost response. The default is read-only; creation also requires explicit approval.

No live SR transport is implemented or registered. Tests use a fake transport, including all five example question types, duplicate conflicts, timeouts and readback mismatches. This module does not make the hosted Create button operational, and is not evidence of any tenant creation.
