# PAD clipboard compatibility candidate

Source: v1.2.0 release commit 243ac185642b597d3a3bf74c6031c3cb2320eb5c. This folder is an alternative clipboard serialization, not a new runtime release. The tested original release remains unchanged.

Changes: escape single and double quotes in the six embedded script bodies, preserve existing backslash and PAD percent escaping and interpolation, append an empty ControlRepository footer, and write CRLF line endings. Reverse quote escaping was checked against each original action text before publication. This is a compatibility candidate, not proof of native Windows PAD acceptance.

1. Keep the Main page that already pasted successfully. Save a backup of any existing flow.
2. Create a temporary empty subflow and download 00_PowerShellTest.txt. Open the actual downloaded file in Windows Notepad, select all and copy. Paste into the blank PAD action canvas, not into an action field. Run only this isolated test; expected output 12345.
3. If the test succeeds, download WorkbookReader.txt, LibraryLookupEngine.txt, DispatchRequest.txt and ReportEngine.txt from THIS folder. Paste each into the matching empty subflow using Notepad as above. Do not append duplicates to a partial page. Keep the original subflow names. Keep all footer text.
4. If the tiny PowerShell test fails, manually insert a native Run PowerShell script action with Write-Output 12345. Select the action, copy it from PAD, paste into Notepad and compare the exact action identifier, parameters and footer. Share that small export and PAD version for further diagnosis. No SAP access is involved in the smoke test.
5. If the tiny test passes but a full page fails, capture the exact paste error and try the native action editor rather than the action canvas. The source scripts can be extracted from the original release for manual field insertion. Do not paste clipboard escape sequences into a script editor: use source-equivalent script text with PAD percent interpolation retained.
6. Do not run Create or Update until all pages import and Analyze succeeds in an authorized test environment. Capability gates remain unchanged.

Original release manifest covers the original release only; this added folder is not included in that manifest. Native PAD paste/execution has NOT been tested by the author of this compatibility patch.
