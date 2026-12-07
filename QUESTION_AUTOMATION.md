# SmartRecruiters question automation

The **Questions** page handles screening and job-specific questions from one workbook. It recognises inline answers, separate answer worksheets, and both in the same file. It supports the eight question variants from the Power Automate implementation.

## Run locally

From the `SR_Complete_config` directory:

```sh
python3 server.py --port 8796 --demo-only
```

Open [Questions in the local Workbench](http://127.0.0.1:8796/#questions). No SmartRecruiters connection or AI model is required for the steps below. Demo actions can write to sample data.

1. Open **Download synthetic Excel templates** and download **Separate answers**. Leave **Question scope** on **Both scopes** and upload the file.
2. Expect **20 question rows**, **18 eligible**, **2 Standard exclusions**, and **4 separate-sheet dropdown resolutions**. Search for `DEMO_SCREEN_SINGLE` and expand **Review question** to see its ordered choices and Excel cells.
3. Select **Prepare simulation plan**. A fresh local simulation library should show **18 new** and **2 excluded**. Type `RUN QUESTION SIMULATION` to approve that plan, then select **Start simulation**.
4. Expect **18 fully verified** records with `sim-` IDs. Ask the workbook chat to show the verified question IDs or download **Complete CSV**. Re-importing either equivalent template should find **18 existing full matches** in the same browser workspace.
5. Use **Negative test example** to try corrections and conflict filtering. It has **31 rows**, including **13 needing review**, plus **2 orphan-answer diagnostics**. A correction generates a new plan fingerprint. **Download corrected workbook** produces a new workbook with original sheet and row references.

The local SQLite database is created at `.state/questions.sqlite3`. Use `--question-db /absolute/path/questions.sqlite3` to choose a different location. The existing browser session cookie associates the same workspace with its history after reload or restart. The browser advances approved simulations while the batch is open. To continue after closing the page, reopen the batch from **Simulation history**. Pause and Stop take effect at a processing boundary. If a process stopped after save intent, wait for the short execution lease to expire, then reconcile the row. Reconciliation requires a full record match and the original simulated request identifier. If the exact save cannot be confirmed, skip the row to proceed with the remaining approved rows. Its outcome remains unresolved in the audit report.

## Workbook rules and provenance

- Identifies a question table by its headers and supports alternate sheet names, reordered and offset headers, section labels and merged answer keys. A worksheet name is one signal for scope. In **Both scopes** mode, ambiguous scope requires review.
- For separate answer tables, matches the workbook question ID first, then uses a scoped exact title. Blank repeated keys can be inherited within a contiguous group. Explicit answer order takes precedence over source row order. Conflicting or ambiguous answers need review.
- Resolves explicit CSV conventions, quoted CSV, recognised short technical lists, JSON arrays, multiline, pipe and semicolon lists, and patterned bullets or numbering. Cases such as standalone `Washington, D.C.` retain their punctuation. Unclear commas are flagged. Use one answer per line to resolve them.
- Processes `.xlsx`, `.xlsm`, and UTF-8 CSV without running workbook formulas or macros. Skips and lists hidden sheets while retaining hidden or filtered rows in visible sheets. The limits are 5 MB compressed input, 25 MB expanded archive content, 50 sheets, 12,000 physical rows per worksheet, 10,000 external answer rows, and 5,000 question rows per scope.
- Keeps row indices, mapped cell addresses, raw values, normalized values, answer order, diagnostics, and fingerprints. Question sets, filters, assignments, conditional logic, and Decision values can inform review. They do not generate execution requests.
- A dedicated title key is scoped and case-insensitive. Existing text-only matches and configuration mismatches are reported for review. The simulator never edits or deletes an existing question.

## Evidence and deployment readiness

| Evidence | Finding |
| --- | --- |
| Official Application API | `GET /postings/{uuid}/configuration` reads screening and diversity questions for a particular posting. OAuth uses `candidate_applications_manage`. [Application API guide](https://developers.smartrecruiters.com/docs/application-api) |
| Official Configuration API | The documented configuration catalog and existing Workbench operations remain available. Question-library write, exact lookup, authentication and readback contracts for both requested scopes could not be established in the public documentation. [Configuration API](https://developers.smartrecruiters.com/reference/configuration-api) |
| Observed browser requests | The supplied HAR includes a JSON free-text browser POST to `/settings/api/screening-questions/org-questions` with keys `label`, `title`, `type`, and `diversity`. It returned 200 with `id` and `canonicalQuestionId`. The captured detail GET identifies `ORG_SPECIFIC`. The library GET includes a page size and total pages. The HAR records a screen request in a signed-in browser and a 200 response. The capture does not establish API-key or OAuth access or the job-specific create route. The official public contracts document reads of posting questions and submitted candidate answers. |
| Power Automate sources | Reviewed the workbook intelligence script, ReportEngine, title-fix sources and audit material. Reused the question field aliases, authoritative title rule, scope checks, Standard exclusion, and durable save-intent pattern. PAD timing and workbook counts are historical. |
| Workbook files | Two similarly named original Excel uploads were identified. The available file transfer did not provide usable original workbook bytes for this run. The downloadable workbooks are reconstructed synthetic examples based on the available layout evidence. Compatibility with the actual originals is still unverified. |
| Offline Workbench | The new mock adapter tests exact lookup, full pagination, persisted create, independent readback, authorization and rate errors, and recovery with a durable journal. Mock IDs, status and timing are simulation evidence. |

The hosted entry point serves question previews, corrections, chat, and exports. Supported writes in other API areas require per-session opt-in and approval. Durable simulations require a private deployment with `WORKBENCH_QUESTION_DB` pointing to a writable, persistent volume. Use the local Workbench for customer workbooks. The production Render deployment does not receive these changes until it is explicitly deployed. API-only creation needs SmartRecruiters to verify the API host, create endpoint, per-scope payload, integration credential type and permissions, and a supported readback operation for each question library.

## Regression and acceptance checks

```sh
python3 -u -m unittest discover -s tests -q
SR_TEST_URL=http://127.0.0.1:8807 npm run test:ui
git diff --check
```

For the UI suite, install the existing JavaScript dev dependencies and run a separate server with `python3 server.py --port 8807 --demo-only --question-db /tmp/sr-ui-tests-fresh.sqlite3`. Use a fresh path for each run. This lets the suite exercise the existing write flow against sample data. The local usage command above uses the same demo-only mode. Add `--read-only` if you also want to lock ordinary demo writes.

The tests cover both Excel layouts, all eight variants, hybrid and invalid templates, corrections, CSV protections, approval invalidation, scoped duplicate prevention, simulated API errors, crash checkpoints, reconciliation, and server restart. The UI suite checks 325 existing operation renderings, the existing chat workflows, both Excel uploads, filtering, corrections, simulation approval and progress, chat answers, and CSV download.


| Test run | Observed result |
| --- | --- |
| Repository baseline before changes | 114 Python tests passed |
| Workbench Python regression | 142 tests passed |
| Workbench browser DOM regression | 915 checks passed across 59 feature boxes and 325 API operation renderings |
| Prior PAD offline fixtures, rerun from the supplied sources | 51 policy checks, 10 async guard checks and 2 syntax checks passed |
| Browser smoke test | Local Questions page loaded and displayed all four template links and API capability states. Manual file selection was blocked at the browser permission prompt. |

| Synthetic batch size | Fully verified mock records | Measured local run |
| ---: | ---: | ---: |
| 18 | 18 | 0.20 s |
| 300 | 300 | 3.20 s |
| 1,262 | 1,262 | 19.97 s |
| 2,572 | 2,572 | 58.66 s |
| 3,000 | 3,000 | 73.04 s |

The batch timings include workbook parsing, planning, SQLite checkpoints, simulated creation and readback. No live SmartRecruiters calls contributed to these results.


## Browser API plan (V1)

After importing a synthetic workbook, select **Prepare browser API plan**. The planner maps only captured variants: Screening radio, single/multiple select, information, checkbox and currency; Job-specific radio, single select, information, checkbox and currency. Explicit Small/Large input size and Job-specific multiple selection remain blocked. Required settings without observed library mappings are blocked. The plan is generated from the current server-validated workbook, not arbitrary request payloads.

The downloadable script is a manually invoked, same-origin demo browser tool, not an official integration or a hosted write endpoint. Confirm that direct use of these application routes is explicitly permitted, confirm the target demo tenant manually, inspect the generated script, and follow the second approval prompt. Do not run concurrent writers. It enumerates each targeted scope, blocks duplicate matches, journals save intent before each POST in the browser, independently GETs the created record and stops on uncertain saves. Browser storage can be cleared and is not a substitute for a durable enterprise ledger. Tenant identity is manually checked, not programmatically verified. Report import displays a user-supplied receipt, not a server-authenticated vendor response. Keep customer workbooks and results in your authorized local environment.

The hosted server does not send these internal API requests and does not collect browser credentials. A supported external integration contract is still required for server-side creation. Read-only mode blocks executable exports. The official /api/questions/create route remains blocked.
