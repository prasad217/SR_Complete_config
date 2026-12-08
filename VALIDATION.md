# Configuration platform validation

The accepted baseline was reproduced on `c37ce5e` before source changes. The working checkout was kept on `codex/platform-implementation` with the baseline tag `baseline/platform-foundation-c37ce5e`.

| Check | Observed result |
| --- | --- |
| Accepted baseline | 157 Python tests in 165.46 seconds, 922 UI checks and 9 browser-runner tests passed. |
| Full implementation suite | 173 Python tests passed in 202.56 seconds on the final implementation. The focused planner, store and provider suite also passed. |
| Universal synthetic scale | 3,000 rows were independently verified in 40.39 seconds in the final full implementation run. |
| Existing Workbench UI | 922 checks passed, including 325 operation renderings and 59 feature boxes. |
| Configuration workspace UI | 14 checks passed against the local HTTP server. The existing hybrid workbook produced 18 proposals, all 18 passed independent simulator verification, and an extension fixture exercised pairing and command authorization through the actual server. |
| Browser smoke test | Created a local sample project and ran the built-in workbook. Workbench displayed `COMPLETED · 2 verified` for a field and its dependent option. |
| Connector and browser-runner regressions | 5 packaged connector fixture tests and 9 existing runner tests passed. Coverage includes sender validation, tampered and expired commands, tenant binding, duplicate prevention, and recovery from an interrupted save. |
| Archive | ZIP integrity passed. All six archive entries match the packaged source. The Manifest V3 package requests loopback access. |

The isolated Chrome startup exited before an installation test could complete. The MV3 permission model, ZIP and worker behavior were checked offline. The browser signed out of SmartRecruiters, so fresh tenant settings discovery and SmartRecruiters write verification remain outstanding. Tests used synthetic data. The hosted configuration feature remains disabled.

## Sprints 5–7 validation

The recovered implementation branch resolved to `4f5ca2e37951f1927a5108ed74f7d1155b633f1b`. Its 173 Python tests passed before changes. The foundation commit and baseline tag were preserved.

| Layer | Observed result |
| --- | --- |
| Full Python regression | 184 tests passed in 220.293 seconds. Includes snapshot completeness, approval expiry, tenant checks, receipt validation and durable reconciliation. |
| Existing Workbench UI | 922 checks passed against a local demo server. |
| Workbook-to-execution UI | 28 checks passed with the website, Python HTTP service, SQLite ledger and actual packaged extension protocol using Chrome API fixtures. The legacy-style stuck batch finished with six question receipts and two dependent configuration receipts. One existing exact match retained its ID. Loss of the first reply was recovered from the saved checkpoint without repeating the write. A second batch verified an ID-preserving update. |
| Backend simulation | Separate 18-row UI exercise and a 3,000-row universal configuration run passed. The latter independently verified all records in 50.13 seconds. |
| Connector fixtures | 20 tests passed, including batches of 6, 18, 100, 300, 1,262, 2,572 and 3,000 rows. |
| Browser-runner fixtures | 9 baseline tests passed. |
| Local launcher | Port 18814 responded with demo mode, read-only tenant transport and configuration simulation available. |
| Manifest V3 archive | Six entries matched packaged source. SHA-256 `04d872da06c339e526df21ad2485cf0df0940bae3c05c0bb787503305aeace9f`. |
| Native Chrome v0.2.0 | The Mac ledger shows the resumed six-row plan `f79f0ad8` completed with five creates and one exact match. A separate mixed-module plan completed with eight verified creates. An additional update through the installed connector changed the synthetic grade label while preserving its record ID. The next comparison skipped both sample rows. |
| Saved-plan status follow-up | 30 configuration UI checks, 922 existing UI checks and 29 JavaScript connector and browser-runner tests passed. The regression checks that the saved-plan menu displays Completed as soon as the connector finishes a batch. |
| Live SmartRecruiters | The Mac run used local demo mode with tenant writes disabled. Live tenant behavior remains unverified. |

## Reproduce

```bash
python3 -m unittest discover -s tests -q
node --test tests/test_question_browser_runner.cjs tests/test_configuration_connector.cjs tests/test_connector_recovery.mjs
```

For the UI suites, start the sample server in a second terminal without `--read-only`, which lets the baseline suite exercise vendor request preparation against demo fixtures. Use an isolated pair of local databases.

```bash
python3 server.py --demo-only --port 18815 --question-db /tmp/sr-validation/questions.sqlite3 --platform-db /tmp/sr-validation/platform.sqlite3
```

After installing the optional Node development dependencies, run:

```bash
SR_TEST_URL=http://127.0.0.1:18815 npm run test:ui
SR_TEST_URL=http://127.0.0.1:18815 node tests/test_configuration_ui.cjs
```
