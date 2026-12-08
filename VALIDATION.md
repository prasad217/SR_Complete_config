# Configuration platform validation

The accepted baseline was reproduced on `c37ce5e` before source changes. The working checkout was kept on `codex/platform-implementation` with the baseline tag `baseline/platform-foundation-c37ce5e`.

| Check | Observed result |
| --- | --- |
| Accepted baseline | 157 Python tests in 165.46 seconds, 922 UI checks and 9 browser-runner tests passed. |
| Full implementation suite | 173 Python tests passed in 206.62 seconds on the implementation. The focused planner, store and provider suite was also rerun after reporting changes. |
| Universal synthetic scale | 3,000 rows were independently verified in 37.09 seconds in the full implementation run. |
| Existing Workbench UI | 922 checks passed, including 325 operation renderings and 59 feature boxes. |
| Configuration workspace UI | 14 checks passed against the local HTTP server. The existing hybrid workbook produced 18 proposals, all 18 passed independent simulator verification, and an extension fixture exercised pairing and command authorization through the actual server. |
| Browser smoke test | Created a local sample project and ran the built-in workbook. Workbench displayed `COMPLETED · 2 verified` for a field and its dependent option. |
| Connector and browser-runner regressions | 5 packaged connector fixture tests and 9 existing runner tests passed. Coverage includes sender validation, tampered and expired commands, tenant binding, duplicate prevention, and recovery from an interrupted save. |
| Archive | ZIP integrity passed. All six archive entries match the packaged source. The Manifest V3 package requests loopback access. |

The isolated Chrome startup exited before an installation test could complete. The MV3 permission model, ZIP and worker behavior were checked offline. The browser signed out of SmartRecruiters, so fresh tenant settings discovery and SmartRecruiters write verification remain outstanding. Tests used synthetic data. The hosted configuration feature remains disabled.

## Reproduce

```bash
python3 -m unittest discover -s tests -q
node --test tests/test_question_browser_runner.cjs tests/test_configuration_connector.cjs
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
