# v1.3.3 installation — native action editor fallback
This is a candidate for the user's installed PAD version. No native Windows/PAD GUI, Windows PowerShell 5.1 or tenant acceptance has been performed. Do not change corporate execution or clipboard security policy.

## A. Check the installation first
1. In PAD console, open Help/About (or Settings/About) and record the exact installed version. Create a **new classic flow** with Power Fx disabled; do not overwrite the existing flow.
2. Insert a native **Run PowerShell script** action and paste only `Write-Output 12345` into its Script field; run only that action. Expected output is `12345`, ScriptError blank.
3. Select that action in the native action canvas, Ctrl+C, paste into Windows Notepad, and save as .txt. If the supplied `00_PowerShellSmoke.txt` does not paste into PAD, send that native .txt export (from this dummy action) and the exact paste error. Check that the cursor is on the action canvas, not a code editor. If even plain text cannot be copied to Notepad, ask IT about clipboard/VDI policy.
4. Insert native **Run JavaScript function on web page** in a disposable flow with a manually attached browser instance and use `native-editor/00_JavaScriptSmoke.js.txt`. Expect SR_JS_OK, with no access to data. If it fails, capture the PAD/browser extension versions and error.
5. In the extracted folder, run `Install-LocalRuntime.ps1` using the normal approved Windows PowerShell 5.1 process. It verifies the five file hashes and copies them to `%LOCALAPPDATA%\SR_Universal\Runtime\v1.3.3`. If scripts are blocked, use File Explorer to create that exact folder and copy the five files from `runtime/` into it. The runtime checks hardcoded hashes on every access. If execution policy blocks dot-sourcing, obtain IT approval or use the embedded native-editor fallback; do not bypass policy.

## B. Compact installation (recommended)
Create exactly four subflows: WorkbookReader, LibraryLookupEngine, DispatchRequest, ReportEngine (Main exists).
- Open `pad-compact/*.txt` directly in Notepad, Ctrl+A, Ctrl+C, paste into each corresponding empty action canvas.
- Or run `Copy-PAD-Page.ps1` in approved Windows PowerShell (STA); select Compact, and copy each page. It verifies exact Unicode clipboard readback.
- Paste MAIN last. Confirm each full action count and nesting against the text; don't append a partial page or mix compact and embedded pages.
- The largest compact page is under 4 KB. The JavaScript function remains identical to the embedded runtime and is passed as a text variable to the native Run JavaScript function on web page action. The files are local and hash-verified; no local server, extension installation or new browser session needed.

## C. If action-canvas paste rejects even small pages, build the actual native actions
Use `pad-compact/*.txt` as a visual recipe only. Each line outside a multiline script literal corresponds to a native action shown in PAD. Enter the same variable names and nesting. No clipboard serialization is required for the script fields below. Native editor input names may vary by installed PAD version; record any difference.

| Subflow | Native action | Text field / configuration | Variable outputs |
| --- | --- | --- | --- |
| WorkbookReader | Run PowerShell script | Paste native-editor/01_WorkbookReader.ps1.txt | BootJson, ScriptError |
| LibraryLookupEngine | Run PowerShell script | native-editor/02_LibraryLookupEngine.ps1.txt | LibraryScript, ScriptError |
| LibraryLookupEngine | Run JavaScript function on web page | Browser instance = %Browser%, Javascript = %LibraryScript% (text variable, not quoted) | TickB64 |
| ReportEngine | Run PowerShell script | native-editor/03_ReportEngine.ps1.txt | ControlJson, ScriptError |
| DispatchRequest | Run PowerShell script after assigning RequestB64 and FrameB64 | native-editor/04_Dispatch_Prepare.ps1.txt | DispatchScript, ScriptError |
| DispatchRequest | Run JavaScript function on web page inside bounded loop | Browser = %Browser%, Javascript = %DispatchScript% (not quoted) | PollJson |
| DispatchRequest | Run PowerShell script after loop | native-editor/05_Dispatch_Receipt.ps1.txt | ControlJson, ScriptError |

For each PowerShell action, rename both produced variables exactly; immediately follow it with **If ScriptError is not empty -> Stop flow with error**. WorkbookReader then converts BootJson from JSON to custom object Boot; stop on Boot.status ERROR. LibraryLookupEngine has one JavaScript action and no other logic. ReportEngine converts ControlJson to Control. DispatchRequest sets RequestB64 = Control['requestB64'] and FrameB64 = Control['frameB64']; prepares and hashes script once, taking the tenant lease if executing; initializes ResponseB64 to the exact Base64 fallback in its recipe; loops PollIndex 1–160; converts PollJson to Poll; when Poll['pending'] is False sets ResponseB64 = Poll['responseB64'] and exits loop; otherwise waits 0.2 seconds. Then record receipt via PowerShell, convert ControlJson to Control and set FrameB64 = Control['frameB64'].

Main uses the existing recipe exactly: Run subflow WorkbookReader; stop if not READY; set FrameB64, RunFolder, TargetURL; attach the already signed-in authorized Chrome tab by URL; navigate to the target; run the bounded engine loop and other subflows; show final status. Use the native actions "Run subflow", "If", "Set variable", "Launch new Chrome" in attach mode, "Go to web page", "Loop", "Exit loop", "Display message" and "Stop flow" where indicated by the recipe.

Native classic PAD editor expressions use %Variable% and %Object['key']%. The provided native-editor text files include only script field bodies (no Robin triple quotes, no ControlRepository footer). Do not insert the content of an entire page into the native script field. The compact files contain only intentional Base64 interpolation; the embedded files double literal percent signs and preserve only intended PAD variables.

## D. Optional self-contained/fast path
If file-backed PowerShell actions are unavailable due to policy or the dynamic JavaScript text variable is rejected by your PAD version, use the original-style `pad/` embedded pages. If whole-page paste fails but the native action editor works, use `native-editor/embedded-*.txt`, matching action order and output names in `pad/`. This mode avoids the added PowerShell preparation action per engine tick. Neither route was measured on Windows. Choose one variant consistently.

## E. Operation selection
After choosing the workbook, select Yes to open the local operation webpage from compact PAD, or No for the native Windows form. Download JSON, return to PAD and choose the file. The embedded fallback uses native selection. See [V1_3_0_CURRENT.md](V1_3_0_CURRENT.md) for tenant identification and capabilities.

## F. Acceptance gate
- Smoke tests pass, all five pages save/reopen in the same installed version.
- Run Analyze with a fictional small workbook in an authorized DEV/test tenant; confirm exact target and chosen modules, no writes, and reports generated.
- Test each existing supported write variant individually only after authorization. Verify saved fields independently. Review any uncertain write rather than rerunning Save.
- Access Groups remain gated for writes until independent persisted criteria and update contracts are evidenced; a successful code-resolution preflight does not remove that gate.
- Resume only matching v1.3.3 checkpoints; preserve v1.3.2, v1.3.1, v1.3.0, v1.2.2 and v1.2.1 runs and their original runtime.

Microsoft documentation:
https://learn.microsoft.com/en-us/power-automate/desktop-flows/how-to/share-export-desktop-flows
https://learn.microsoft.com/en-ca/power-automate/desktop-flows/designer-workspace
https://learn.microsoft.com/power-automate/desktop-flows/actions-reference/webautomation
