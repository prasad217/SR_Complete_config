# PAD System-module compatibility candidate (v1.3.3)

Observed: the single-page flow pasted successfully, but PAD displayed **Unknown action** for the PowerShell action. Missing ScriptError/ControlJson variables are downstream errors. The native Scripting namespace may not match the installed designer. Published classic PAD exports also use `System.RunPowershellScript` (same Script, ScriptOutput, ScriptError fields). Microsoft's troubleshooting stack trace identifies RunPowershellScript under Modules.System.Actions. These are evidence for testing the alternate identifier, not proof of native compatibility.

References:
- https://community.powerplatform.com/forums/thread/details/?threadid=b0d432a6-f424-4d25-acd2-135383278f22
- https://learn.microsoft.com/en-us/troubleshoot/power-platform/power-automate/desktop-flows/failed-to-run-powershell-script-error
- https://learn.microsoft.com/en-us/troubleshoot/power-platform/power-automate/desktop-flows/actions-not-available

## First: verify the action identifier

Create an empty classic (Power Fx off) scratch flow. Paste the entire `01_POWERSHELL_SMOKE.txt` into the empty action canvas. It must appear as **Run PowerShell script**, not Unknown action. Run it; PowershellOutput must equal 12345, ScriptError empty. If this fails, search the native Actions pane for Run PowerShell script. If available, insert the native action, save Write-Output 12345, select the native action and copy to Notepad to get the installed designer's exact identifier and syntax. If missing or blocked by policy, contact the administrator; do not bypass policy. No credentials or tenant data are required for this test.

## Complete five-page installation

Download [the standalone ZIP](SR_Universal_v1.3.3_System_Action_Candidate.zip). Extract locally. In Windows File Explorer copy the extracted SR_Universal folder into %LOCALAPPDATA%, merging folders without deleting existing Runs or Locks. Verify that %LOCALAPPDATA%\SR_Universal\Runtime\v1.3.3\windows.ps1 exists. Use a new classic flow. Create four empty subflows named WorkbookReader, LibraryLookupEngine, DispatchRequest and ReportEngine. Paste the matching entire file from `pages/` into each blank canvas, then paste `pages/MAIN.txt` last. Do not mix with the previous Scripting namespace candidate. Verify all actions are recognized; check the two interactive script actions are not set to fail after a short timeout. Save and use Analyze for first native acceptance, then Create/Update for supported actual writes after approval.

## Alternative: one full page

Use ONLY `MAIN_FULL_PAGE.txt` in a new classic Main, without creating subflows. This variant requires %LOCALAPPDATA%\SR_Universal\NativeOneFlow\v1.3.3\NativeOneFlow.ps1 (also included in the standalone ZIP). The five-page and single-Main variants share the original configuration runtime and retain the existing approval, execution and verification gates. Application Fields remain review-only.

## Validation

All eight clipboard text files are ASCII, CRLF, no BOM, with valid ControlRepository JSON. Each is exactly equivalent to its source when the action identifier is reversed and BOM/line endings normalized. Five PowerShell actions in the four compact subflows, two in single Main, one in the harmless smoke. Core runtime is byte-for-byte unchanged.

Windows native PAD import and execution, and live tenant: NOT_RUN. This is a candidate for installations which register the native System action; it cannot enable unavailable or blocked scripting actions.
