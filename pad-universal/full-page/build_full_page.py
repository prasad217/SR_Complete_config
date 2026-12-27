"""Generate a single classic PAD action page; no native designer/import available."""
from pathlib import Path
import hashlib, json
ROOT=Path(__file__).resolve().parent
RUNTIME=ROOT/'runtime' 
if not RUNTIME.is_dir(): RUNTIME=ROOT/'SR_Universal'/'NativeOneFlow'/'v1.3.3'
FOOTER='\n# [ControlRepository][PowerAutomateDesktop]\n\n'+json.dumps({'ControlRepositorySymbols':[],'ImageRepositorySymbol':{'Name':'imgrepo','ImportMetadata':{},'Repository':'{\r\n "Folders": [],\r\n "Images": [],\r\n "Version": 1\r\n}'}},indent=2)+'\n'
def literal(s): 
    return "$'''"+s.replace('\\','\\\\').replace("'","\\'").replace('"','\\"').replace('%','%%').replace('%%StateB64%%','%StateB64%').replace('%%BrowserResultB64%%','%BrowserResultB64%')+"'''"
def page(name,code):
    contents=(code+FOOTER).replace('\n','\r\n').encode('ascii')
    (ROOT/name).write_bytes(contents)
def ps(n):
    s=(ROOT/n).read_text().strip()
    # Single-line PowerShell: join only the top-level statements of the audited short loaders.
    assert len(s.splitlines())==5
    return '; '.join(s.splitlines())
def power(s):
    return 'Scripting.RunPowershellScript Script: '+literal(s)+' ScriptOutput=> ControlJson ScriptError=> ScriptError'
start,step=ps('01_START.ps1.txt'),ps('02_STEP.ps1.txt')
driver_hash=hashlib.sha256((RUNTIME/'NativeOneFlow.ps1').read_bytes()).hexdigest()
assert driver_hash in start and driver_hash in step
main=f"""{power(start)}
IF ScriptError <> $'''''' THEN
    EXIT Code: 1 ErrorMessage: ScriptError
END
Variables.ConvertJsonToCustomObject Json: ControlJson CustomObject=> Control
IF Control['status'] <> $'''READY''' THEN
    SET StatusText TO Control['message']
    Display.ShowMessageDialog.ShowMessage Title: $'''SmartRecruiters''' Message: StatusText Icon: Display.Icon.None Buttons: Display.Buttons.OK DefaultButton: Display.DefaultButton.Button1 IsTopMost: True ButtonPressed=> ButtonPressed
    EXIT Code: 0
END
SET RunFolder TO Control['runDir']
SET TargetURL TO Control['targetUrl']
WebAutomation.LaunchChrome.AttachToChromeByUrl TabUrl: $'''smartrecruiters.com''' AttachTimeout: 30 BrowserInstance=> Browser
WebAutomation.GoToWebPage.GoToWebPage BrowserInstance: Browser Url: TargetURL WaitForPageToLoadTimeout: 60
LOOP EngineCycle FROM 1 TO 1000000 STEP 1
    SET StateB64 TO Control['stateB64']
    SET BrowserScript TO Control['script']
    WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: BrowserScript Result=> BrowserResultB64
    {power(step)}
    IF ScriptError <> $'''''' THEN
        EXIT Code: 1 ErrorMessage: ScriptError
    END
    Variables.ConvertJsonToCustomObject Json: ControlJson CustomObject=> Control
    IF Control['status'] <> $'''READY''' THEN
        EXIT LOOP
    END
    WAIT 0.2
END
IF Control['status'] = $'''READY''' THEN
    EXIT Code: 1 ErrorMessage: $'''Processing safety boundary reached. Resume the saved checkpoint; do not retry Save manually.'''
END
SET StatusText TO Control['status']
SET StatusMessage TO Control['message']
Display.ShowMessageDialog.ShowMessage Title: $'''SmartRecruiters execution result''' Message: $'''Result: %StatusText%
%StatusMessage%
Reports and checkpoint: %RunFolder%''' Icon: Display.Icon.None Buttons: Display.Buttons.OK DefaultButton: Display.DefaultButton.Button1 IsTopMost: True ButtonPressed=> ButtonPressed
"""
page('MAIN_FULL_PAGE.txt',main)
page('00_PASTE_SMOKE.txt',"SET SRPasteCheck TO $'''SR_PAD_OK'''\n")
page('01_POWERSHELL_SMOKE.txt',"Scripting.RunPowershellScript Script: $'''Write-Output 12345''' ScriptOutput=> PowershellOutput ScriptError=> ScriptError\n")
print('Full Main bytes:',(ROOT/'MAIN_FULL_PAGE.txt').stat().st_size)
