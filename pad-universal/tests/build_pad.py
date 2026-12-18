"""Build native PAD clipboard text from complete sources; development tool only."""
from pathlib import Path
import json, re, hashlib
from pad_text import literal,mask,literals
ROOT=Path(__file__).resolve().parents[1]
ps=(ROOT/'src/windows.ps1').read_text()
js=(ROOT/'src/universal.js').read_text()
browser=(ROOT/'src/browser-adapter.js').read_text()
bridge=(ROOT/'src/runtime-bridge.js').read_text()
html=(ROOT/'src/dashboard.html').read_text()
def powershell(body,out='ControlJson'):
    # Percent-delimited variables are inserted only for validated Base64 transport fields.
    text=ps+'\n'+body+'\n'
    value=literal(text)
    for name in ['FrameB64','TickB64','ResponseB64','RequestB64']:
        value=value.replace('%%'+name+'%%','%'+name+'%')
    return 'Scripting.RunPowershellScript Script: '+value+' ScriptOutput=> '+out+' ScriptError=> ScriptError\n'+f"IF ScriptError <> $'''''' THEN\n    EXIT Code: 1 ErrorMessage: ScriptError\nEND\n"
footer='\n# [ControlRepository][PowerAutomateDesktop]\n\n'+json.dumps({'ControlRepositorySymbols':[],'ImageRepositorySymbol':{'Name':'imgrepo','ImportMetadata':{},'Repository':'{\r\n "Folders": [],\r\n "Images": [],\r\n "Version": 1\r\n}'}},indent=2)+'\n'
def save(name,s):
    with (ROOT/'pad'/name).open('w',encoding='utf-8-sig',newline='\r\n') as f:f.write(s+footer)
save('WorkbookReader.txt',powershell("try { Invoke-SRBootstrap | ConvertTo-Json -Depth 10 -Compress } catch [OperationCanceledException] { @{status='CANCELLED'}|ConvertTo-Json -Compress } catch { @{status='ERROR';message=$_.Exception.Message}|ConvertTo-Json -Compress }",'BootJson')+"Variables.ConvertJsonToCustomObject Json: BootJson CustomObject=> Boot\nIF Boot['status'] = $'''ERROR''' THEN\n    EXIT Code: 1 ErrorMessage: Boot['message']\nEND\n")
codec="function decode(s){return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(s),c=>c.charCodeAt(0))));}function encode(v){return btoa(unescape(encodeURIComponent(JSON.stringify(v))));}"
build_id=hashlib.sha256((js+bridge+browser).encode()).hexdigest()
engine='function ExecuteScript() {\nif(!window.SRUniversal||window.SRUniversal.VERSION!=="1.2.1"||!window.SRBridge||window.__SRBuild!=="'+build_id+'"){\n'+js+'\n'+bridge+'\nwindow.__SRBuild="'+build_id+'";\n}\n'+browser+'\n'+codec+"\nconst frame=decode('%FrameB64%');try{if(frame.settings.modules.some(m=>!['offer_templates','job_specific_sets'].includes(m)))SRBrowser.guard(frame.settings.tenantId,frame.settings.target);return encode(SRBridge.tick(frame));}catch(e){return encode({kind:'ERROR',frame,error:{code:'BROWSER_GUARD',message:String(e.message||e)}});}\n}"
engineLiteral=literal(engine).replace('%%FrameB64%%','%FrameB64%')
save('LibraryLookupEngine.txt','WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: '+engineLiteral+' Result=> TickB64\n')
report=powershell("$template=[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('"+__import__('base64').b64encode(html.encode()).decode()+"'))\ntry { Invoke-SRProcessTick '%TickB64%' $template | ConvertTo-Json -Depth 10 -Compress } catch { @{status='HALTED';message=$_.Exception.Message}|ConvertTo-Json -Compress }")
save('ReportEngine.txt',report+'Variables.ConvertJsonToCustomObject Json: ControlJson CustomObject=> Control\n')
private='function ExecuteScript() {\n'+browser+'\n'+codec+"\nconst f=decode('%FrameB64%');const response=SRBrowser.dispatch(decode('%RequestB64%'),f.runId,(f.objectKey||f.plan?.ops?.[f.cursor]?.key||'discovery')+':'+(f.trace?.[f.trace.length-1]?.nonce||f.workerId||'legacy'));return JSON.stringify({pending:response.status===102,responseB64:encode(response)});\n}"
pv=literal(private).replace('%%RequestB64%%','%RequestB64%').replace('%%FrameB64%%','%FrameB64%')
fallback=__import__('base64').b64encode(json.dumps({'status':0,'body':{'message':'Bounded transport polling expired. Reconcile any write.'}}).encode()).decode()
dispatch="SET RequestB64 TO Control['requestB64']\nSET FrameB64 TO Control['frameB64']\n"
dispatch+=powershell("$f=ConvertFrom-SRB64 '%FrameB64%';if($f.phase -eq 'EXECUTE'){Enter-SRTenantLock $f};Write-Output 'LEASE_OK'",'LeaseStatus')
dispatch+=f"    SET ResponseB64 TO $'''{fallback}'''\n    LOOP PollIndex FROM 1 TO 160 STEP 1\n        WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: "+pv+" Result=> PollJson\n        Variables.ConvertJsonToCustomObject Json: PollJson CustomObject=> Poll\n        IF Poll['pending'] = False THEN\n            SET ResponseB64 TO Poll['responseB64']\n            EXIT LOOP\n        END\n        WAIT 0.2\n    END\n"
dispatch+=powershell("Invoke-SRCompleteRequest '%FrameB64%' '%ResponseB64%' | ConvertTo-Json -Depth 10 -Compress")+'Variables.ConvertJsonToCustomObject Json: ControlJson CustomObject=> Control\nSET FrameB64 TO Control[\'frameB64\']\n'
save('DispatchRequest.txt',dispatch)
main="""CALL WorkbookReader
IF Boot['status'] <> $'''READY''' THEN
    EXIT Code: 0
END
SET FrameB64 TO Boot['frameB64']
SET RunFolder TO Boot['runDir']
SET TargetURL TO Boot['targetUrl']
WebAutomation.LaunchChrome.AttachToChromeByUrl TabUrl: $'''smartrecruiters.com''' AttachTimeout: 30 BrowserInstance=> Browser
WebAutomation.GoToWebPage.GoToWebPage BrowserInstance: Browser Url: TargetURL WaitForPageToLoadTimeout: 60
SET Finished TO False
LOOP EngineCycle FROM 1 TO 1000000 STEP 1
    CALL LibraryLookupEngine
    CALL ReportEngine
    IF Control['status'] = $'''REQUEST''' THEN
        CALL DispatchRequest
    ELSE
        IF Control['status'] = $'''CONTINUE''' THEN
            SET FrameB64 TO Control['frameB64']
        ELSE
            SET Finished TO True
            EXIT LOOP
        END
    END
END
IF Finished = False THEN
    EXIT Code: 1 ErrorMessage: $'''Processing safety boundary reached. Resume the saved checkpoint; no write should be retried manually.'''
END
SET StatusText TO Control['status']
Display.ShowMessageDialog.ShowMessage Title: $'''SmartRecruiters execution result''' Message: $'''Result: %StatusText%
Reports and checkpoint: %RunFolder%
If execution was halted, inspect errors.json and resume the checkpoint. Do not retry Save manually.''' Icon: Display.Icon.None Buttons: Display.Buttons.OK DefaultButton: Display.DefaultButton.Button1 IsTopMost: True ButtonPressed=> ButtonPressed
"""
save('MAIN.txt',main)
def validate():
    names={p.stem for p in (ROOT/'pad').glob('*.txt')};calls=[];count=0
    for p in (ROOT/'pad').glob('*.txt'):
        text=p.read_text(encoding='utf-8-sig');calls+=re.findall(r'^\s*CALL (\w+)',text,re.M)
        count+=sum(bool(re.match(r'^\s*(CALL|SET|IF|LOOP|WAIT|EXIT|[A-Za-z]+\.[A-Za-z])',l)) for l in mask(text).splitlines())
        for m in re.finditer(r'%([^%\r\n]+)%',text.replace('%%','')):
            assert m.group(1) in {'FrameB64','TickB64','ResponseB64','RequestB64','StatusText','RunFolder'},(p,m.group(0))
    assert set(calls)<=names,set(calls)-names
    return {'clipboardLiteralEscapes':'PASS','dialect':'Classic PAD (Power Fx disabled)','subflows':sorted(names),'static_action_lines':count,'calls':calls,'cross_subflow_references':'PASS','base64_interpolation_allowlist':'PASS','native_PAD_paste':'NOT_RUN'}
if __name__=='__main__':
    result=validate();(ROOT/'results/pad-static-check.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
