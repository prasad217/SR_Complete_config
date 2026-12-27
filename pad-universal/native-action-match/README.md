# Five-page PAD flow — automatic bundled startup

**Already pasted the five native-action-match pages? Replace only [WorkbookReader.txt](pages/WorkbookReader.txt).** Keep MAIN, LibraryLookupEngine, DispatchRequest and ReportEngine unchanged. The older single-Main variant does not contain this correction.

1. Open the complete WorkbookReader text, copy it, replace the actions on the WorkbookReader subflow canvas, then run Main in the classic desktop flow (Power Fx disabled).
2. The first native PAD dialog asks for the implementation workbook (.xlsx or .xlsm), or checkpoint.json for resume. Cancel exits cleanly.
3. The first run automatically materializes the five bundled runtime files under `%LOCALAPPDATA%\SR_Universal\Runtime\v1.3.3`. All files and the archive are SHA-256 checked. No separate ZIP download, extraction, folder selection, script-file selection, or external runtime download is needed. Subsequent runs reuse the verified cache. A differing installed file causes a clear stop rather than an overwrite.
4. The unchanged operation selector and approvals follow workbook processing. If you choose the browser operation selector, its JSON handoff still follows the existing flow. Select only the intended modules and verify the target, then authorize the intended mode. The existing module capabilities, restrictions, duplicate prevention and independent readback gates are unchanged.

The bundled page uses the same observed native action signature: `Scripting.RunPowershellScript.RunScript Script: $'''...''' ScriptOutput=> ...`, with no ScriptError output. The runtime is ordinary repository source in a deterministic ZIP, embedded across short script actions. It is not a download or a security-policy bypass.

Offline verification: seven transport/archive regression tests passed. The embedded archive restores exactly the five existing runtime files. Native Windows/PAD paste and execution are NOT_RUN; the full page is approximately 136 KB (13 chunk actions, each decoded script below 9 KB). The runtime requires the same permitted native PowerShell support as the earlier flow. If PowerShell itself cannot run, use the existing [00_NATIVE_SMOKE.txt](00_NATIVE_SMOKE.txt) in a scratch flow to confirm native behavior; do not bypass organizational controls. No tenant access or writes were performed in this correction.

For maintainers only: [bundled-startup](bundled-startup/) contains the reproducible generator, archived input page, manifest, and offline test. These files are not installation steps. Run the generator and test with Python 3 from that directory; the generator produces a candidate WorkbookReader.txt beside itself.
