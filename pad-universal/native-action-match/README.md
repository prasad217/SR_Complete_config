# PAD pages matched to the user's working native action export

The user supplied screenshots of their working flow's PowerShell action. They show the exact action and output syntax:

```text
Scripting.RunPowershellScript.RunScript Script: $'''Write-Output 12345''' ScriptOutput=> PowershellOutput
```

Earlier GitHub variants used Scripting.RunPowershellScript or System.RunPowershellScript, with an extra ScriptError output. These differ from the user's actual export. This candidate uses the observed .RunScript variant and only ScriptOutput, and resets the output before each invocation, stopping on an empty result. Native script errors must stop the flow; do not configure continue-on-error or automatic retry. JSON parsing and the existing verification/approval/receipt checks remain unchanged. The screenshot shows no footer for the single native action, so the smoke file exactly follows that form. Full pages retain the ControlRepository footer that was already accepted by the user's designer.

## Installation

1. Paste 00_NATIVE_SMOKE.txt into an empty classic PAD flow (Power Fx off). Expect Run PowerShell script and, when run, output 12345. If that fails, do not run the automation; export an exact native dummy action and confirm the installed version.
2. If not already installed, use the runtime directories from [the previous standalone ZIP](../system-action-compat/SR_Universal_v1.3.3_System_Action_Candidate.zip). Extract, copy the SR_Universal folder into %LOCALAPPDATA%, merging without deleting existing Runs or Locks. The runtime is unchanged. Do NOT use the old action files inside that ZIP.
3. For the five-page variant, create four empty subflows named WorkbookReader, LibraryLookupEngine, DispatchRequest, ReportEngine. Copy each corresponding file from pages/ into its own canvas; paste pages/MAIN.txt last. This uses the Runtime/v1.3.3 directory.
4. Alternatively, paste MAIN_FULL_PAGE.txt into Main of a fresh classic flow (no subflows). This uses NativeOneFlow/v1.3.3.
5. Check all actions recognized, then Analyze first in the authorized tenant. Actual supported saves use Create/Update with approval as before. No unsupported module writes were enabled.

Six pages checked offline: exact original PowerShell bodies, reverse-equivalent surrounding action changes, valid footer, no ScriptError references. Native paste/run of these new pages is NOT_RUN. The screenshot establishes the previously working action signature, not successful execution of these new flows. No tenant connected or changed.
