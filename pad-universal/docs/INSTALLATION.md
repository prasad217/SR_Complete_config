# Install the single PAD flow

Native paste/execution is NOT_RUN. These are native clipboard action-text pages generated from the established export syntax, not an invented import format. Static references, variable interpolation and all embedded source equivalence/syntax checks pass. Confirm installed PAD acceptance in DEV before live use.

1. On Windows with Power Automate Desktop and its Chrome extension installed, extract the ZIP. Keep the templates/documents directory beside the Offer Template workbook if using the fictional sample.
2. Create one PAD flow. Keep its default Main page. Create exactly four subflows named `WorkbookReader`, `LibraryLookupEngine`, `DispatchRequest`, `ReportEngine` (case and spelling as shown).
3. Open each matching `pad/*.txt` in a plain-text editor. Copy its entire content and paste into the corresponding empty PAD page. Paste the four named subflows first, then all of `pad/MAIN.txt` into Main. Do not assemble script fragments or configure individual actions.
4. Open and manually authenticate the existing Chrome tab in the explicitly authorized SmartRecruiters test environment. The visible banner must identify the test/demo tenant and include its exact identifier in parentheses. No separate browser sign-in, cookie extraction or API-key setup is performed by this flow.
5. Run Main. Choose No at Resume, select the XLSX/XLSM workbook, check the detected modules, choose Analyze, enter the exact test tenant ID and confirm authorization for the captured same-origin integration. Hidden rows and Diversity blank/color policies are explicit settings. Review the generated validation and execution plan.
6. For supported writes, run again with the corrected workbook and Create or Update mode. Review the complete batch and approve it. Create and Update dispatch actual normal editor/internal writes for the three supported modules. Gated modules generate per-record review outcomes and dispatch zero writes.
7. Open `%LOCALAPPDATA%\SR_Universal\Runs\<run-id>\dashboard.html`. The same directory contains execution.csv/json, errors.csv/json, report.json, checkpoint.json and the durable journal. Dashboard statistics come from actual run outcomes, not demo values.
8. To resume an interrupted run, confirm the prior PAD execution is stopped, run Main, choose Yes, select that run's checkpoint.json and confirm ownership. An active worker lease cannot be taken over. Uncertain write intent enters reconciliation without retrying Save. After correcting failed workbook rows, start a new analyzed run; successful system identities are rediscovered and verified rather than recreated.

No additional software is needed for the deployed runtime beyond Windows/PAD/Chrome and the extension. Development-only tests use Node/jsdom, Python and PowerShell 7. They are not loaded by Main.

All engines reside inside the same five pages. The DispatchRequest page journals before dispatch. The ReportEngine page embeds the whole reporting engine and dashboard. Environment-specific settings are selected workbook, module/mode, tenant ID, authorization and explicit workbook policies. Existing v1.1.2 checkpoints must be completed with the preserved v1.1.2 runtime; version checks prevent mixed-version replay.

Offer Templates and Job-Specific Sets can be tested without a tenant by the automated offline harness. The PAD orchestration still uses an existing SmartRecruiters Chrome tab to host its embedded JavaScript, even when only offline-ready modules are selected. It does not provide a browser-free standalone Windows parser UI.

See TROUBLESHOOTING.md for errors and DEV_ACCEPTANCE.md for the remaining native/live checks.
