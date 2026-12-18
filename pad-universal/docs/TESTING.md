# Executed regression evidence

- Final PAD runtime: **308 JavaScript/DOM tests passed**, zero failed/skipped. Includes strict assignment/knockout aliases, every DEF-001–007 regression, stale dependency identities/metadata/triggers, duplicate/overlap isolation, activation failures, uncertain writes, safe resume, Shadow DOM controls and security.
- PowerShell 7.4.6 on macOS: **31 existing checks**, **17 document/new-module checks**, **8 report checks**, plus **14 reader/selection/target/lock checks** passed. Windows PowerShell 5.1 NOT_RUN.
- Seven clipboard literal/block/encoding checks passed. All six exact embedded scripts were decoded with the new escape-aware lexer before syntax/equivalence validation. Native clipboard/PAD acceptance remains NOT_RUN.

Six saved workbook lifecycle fixture suites passed through the persistent synthetic write executor.
- Six-module mixed batch passed: three independently verified creations, three explicit capability-gate results, five report files, exact source/correction/status fields and a second run with three existing matches and zero additional writes.
- All 13 saved workbooks parsed. Ten existing template hashes match the preserved v1.1.2 release. Thirty saved-file checks retained for those identical files; nine new saved-file checks passed. All three new sheets visually reviewed. Native Excel NOT_RUN.
- All six embedded scripts pass syntax and source-equivalence checks. Five PAD pages, 51 static action lines, valid cross-subflow references and interpolation allowlist. Native paste/execution NOT_RUN.
- Previously executed unchanged local Workbench (v1.2.0 evidence retained): 144 Python tests and 917 UI checks passed (325 operation renderings across 59 feature boxes). Pre-existing root changes were preserved; the PAD delivery is a separate directory on the remote repository.
- Persistent synthetic benchmarks completed at 300, 1,000, 3,000 and 10,000 saved workbook rows. All created objects independently verified; final source hashes recorded. Access Group preflight-only scales of 300/1,000/3,000 rows passed separately with zero writes.

The prior v1.1.2 failing-before/passing-after proof for DEF-006/007 is retained as historical evidence. Current source coverage is the new complete test run, not a claim that the old proof's source hash belongs to v1.2.0. Native PAD, Windows PowerShell 5.1 and live tenant acceptance remain NOT_RUN. Original confidential workbook compatibility remains unverified.

## Reproduce development checks

From this directory with Node/jsdom available: `npm test`. On macOS/Linux set `SR_TEST_PWSH` to a PowerShell executable; on Windows the default is powershell. No tenant access is needed. Localhost HTTP test servers require local server permission.

Run `tests/windows.tests.ps1`, `tests/sprint-documents.ps1`, `tests/read-workbooks.ps1 -OutputDirectory <temporary-directory>` with PowerShell. Then run `node tests/fixture-lifecycle.cjs <temporary-directory>` and `node tests/v11-benchmarks.cjs <temporary-directory>`. Use `node tests/sprint-scale.cjs` for gate/preflight scale only.

Generate all pages with `python tests/build_pad.py`. Validate exact embedded source with `python tests/validate_embedded.py <temporary-directory> <powershell-executable>`. Package with `python tests/build_release.py <output-directory>`; independently check using `python tests/verify_release.py <zip-path>`.

Template builders require the development artifact library and are not runtime dependencies. Existing Workbench tests must be run from its own root; its UI suite requires the local demo server. Command failures and their resolution are recorded in results/command-resolution.json. No acceptance criteria were relaxed.

Eight selected defects were reproduced against the exact preserved v1.2.0 release source (8 failed baseline cases). All eight pass with v1.2.1. The filtered proof skips other cases intentionally; the complete current suite has 308 passes and zero skips. See results/usability-before-after.json.
