"""Generate compact, file-backed PAD pages and native editor field bodies.
No dynamic eval/browser credentials, no local HTTP server. Native PAD import remains unverified.
"""
from pathlib import Path
import base64, hashlib, json, re
import build_pad as original
from pad_text import literal,literals,mask
ROOT=original.ROOT
VERSION='1.3.3'
runtime=ROOT/'runtime'; compact=ROOT/'pad-compact'; editor=ROOT/'native-editor'
for d in [runtime,compact,editor]:d.mkdir(exist_ok=True)
def write(p,s):p.write_bytes(s.encode('utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for n in ['windows.ps1','dashboard.html','operation-selector.html']:(runtime/n).write_bytes((ROOT/'src'/n).read_bytes())
TOKENS={'FrameB64':'__SR_FRAME_PACKET__','RequestB64':'__SR_REQUEST_PACKET__'}
for name,source in [('LibraryLookupEngine.js',original.engine),('DispatchRequest.js',original.private)]:
 for k,t in TOKENS.items():
  n=source.count('%'+k+'%')
  if k=='FrameB64' or name.startswith('Dispatch'):assert n==1,(name,k,n)
  else:assert n==0,(name,k,n)
  assert t not in source
  source=source.replace('%'+k+'%',t)
 write(runtime/name,source)
hashes={p.name:sha(p) for p in runtime.iterdir() if p.is_file() and p.name!='SHA256SUMS.json'}
write(runtime/'SHA256SUMS.json',json.dumps(hashes,indent=2)+'\n')
prefix=r"""$ErrorActionPreference='Stop'
$runtime=Join-Path $env:LOCALAPPDATA 'SR_Universal\Runtime\v1.3.3'
function Get-SRVerifiedFile([string]$Name,[string]$Expected){
  $p=Join-Path $runtime $Name
  if(!(Test-Path -LiteralPath $p -PathType Leaf)){throw ('Missing runtime file: '+$p+'. Extract and install the supplied runtime directory.')}
  if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Expected){throw ('Runtime SHA-256 differs: '+$Name)}
  return $p
}
"""
def get(n):return "(Get-SRVerifiedFile '"+n+"' '"+hashes[n]+"')"
def decode(k):return "$"+k+"='%"+k+"%'\n[void][Convert]::FromBase64String($"+k+")\nif($"+k+" -notmatch '^[A-Za-z0-9+/]+={0,2}$'){throw 'Invalid Base64 transport packet.'}\n"
def field_escape(s):
 v=s.replace('%','%%')
 for k in ['FrameB64','TickB64','RequestB64','ResponseB64']:v=v.replace('%%'+k+'%%','%'+k+'%')
 return v
def powershell(name,body,out):
 code=prefix+body+'\n'
 write(editor/(name+'.ps1.txt'),field_escape(code))
 val=literal(code)
 for k in ['FrameB64','TickB64','RequestB64','ResponseB64']:val=val.replace('%%'+k+'%%','%'+k+'%')
 return 'Scripting.RunPowershellScript Script: '+val+' ScriptOutput=> '+out+' ScriptError=> ScriptError\nIF ScriptError <> $\'\'\'\'\'\' THEN\n    EXIT Code: 1 ErrorMessage: ScriptError\nEND\n'
def save(name,s):
 (compact/(name+'.txt')).write_bytes(('\ufeff'+s+original.footer).replace('\n','\r\n').encode('utf-8'))
def source():return '. '+get('windows.ps1')+'\n'
def jsbody(name,keys):
 body='$script=[IO.File]::ReadAllText('+get(name)+',[Text.Encoding]::UTF8)\n'
 for k in keys:body+=decode(k)+"$script=$script.Replace('"+TOKENS[k]+"',$"+k+")\n"
 return body+"Write-Output $script"
# Same orchestration as original; script bodies loaded from verified local files.
save('WorkbookReader',powershell('01_WorkbookReader',source()+"$script:SRSelectorPath="+get('operation-selector.html')+"\ntry { Invoke-SRBootstrap | ConvertTo-Json -Depth 10 -Compress } catch [OperationCanceledException] { @{status='CANCELLED'}|ConvertTo-Json -Compress } catch { @{status='ERROR';message=$_.Exception.Message}|ConvertTo-Json -Compress }",'BootJson')+"Variables.ConvertJsonToCustomObject Json: BootJson CustomObject=> Boot\nIF Boot['status'] = $'''ERROR''' THEN\n    EXIT Code: 1 ErrorMessage: Boot['message']\nEND\n")
save('LibraryLookupEngine',powershell('02_LibraryLookupEngine',jsbody('LibraryLookupEngine.js',['FrameB64']),'LibraryScript')+'WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: LibraryScript Result=> TickB64\n')
save('ReportEngine',powershell('03_ReportEngine',source()+"$template=[IO.File]::ReadAllText("+get('dashboard.html')+",[Text.Encoding]::UTF8)\ntry { Invoke-SRProcessTick '%TickB64%' $template | ConvertTo-Json -Depth 10 -Compress } catch { @{status='HALTED';message=$_.Exception.Message}|ConvertTo-Json -Compress }",'ControlJson')+'Variables.ConvertJsonToCustomObject Json: ControlJson CustomObject=> Control\n')
dispatch="SET RequestB64 TO Control['requestB64']\nSET FrameB64 TO Control['frameB64']\n"
dispatch+=powershell('04_Dispatch_Prepare',source()+"$f=ConvertFrom-SRB64 '%FrameB64%';if($f.phase -eq 'EXECUTE'){Enter-SRTenantLock $f}\n"+jsbody('DispatchRequest.js',['FrameB64','RequestB64']),'DispatchScript')
dispatch+=f"""SET ResponseB64 TO $'''{original.fallback}'''
LOOP PollIndex FROM 1 TO 160 STEP 1
    WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: DispatchScript Result=> PollJson
    Variables.ConvertJsonToCustomObject Json: PollJson CustomObject=> Poll
    IF Poll['pending'] = False THEN
        SET ResponseB64 TO Poll['responseB64']
        EXIT LOOP
    END
    WAIT 0.2
END
"""
dispatch+=powershell('05_Dispatch_Receipt',source()+"Invoke-SRCompleteRequest '%FrameB64%' '%ResponseB64%' | ConvertTo-Json -Depth 10 -Compress",'ControlJson')+"Variables.ConvertJsonToCustomObject Json: ControlJson CustomObject=> Control\nSET FrameB64 TO Control['frameB64']\n"
save('DispatchRequest',dispatch)
# Preserve Main exactly; no extra subflows or parameters.
(compact/'MAIN.txt').write_bytes((ROOT/'pad/MAIN.txt').read_bytes())
# Optional manual native editor smoke steps. No tenant/browser is touched by PowerShell smoke.
write(editor/'00_PowerShellSmoke.ps1.txt','Write-Output 12345\n')
# Browser smoke manually on a blank/test tab (no network or DOM access).
write(editor/'00_JavaScriptSmoke.js.txt','function ExecuteScript() { return "SR_JS_OK"; }\n')
smoke="Scripting.RunPowershellScript Script: $'''Write-Output 12345''' ScriptOutput=> PowershellOutput ScriptError=> ScriptError\n"
(ROOT/'00_PowerShellSmoke.txt').write_bytes(('\ufeff'+smoke+original.footer).replace('\n','\r\n').encode())
# Plain field bodies from the embedded version also ship as last-resort editor input, with safe PAD percent escaping.
for path in sorted((ROOT/'pad').glob('*.txt')):
 i=0
 for start,end,decoded in literals(path.read_text(encoding='utf-8-sig')):
  prefixLine=path.read_text(encoding='utf-8-sig')[:start].split('\n')[-1].strip()
  if prefixLine in ['Scripting.RunPowershellScript Script:','WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript:']:
   i+=1;ext='ps1' if prefixLine.startswith('Scripting') else 'js'
   write(editor/(f'embedded-{path.stem}-{i}.{ext}.txt'),field_escape(decoded))
# Assert exact template equivalence, no unexpanded sentinels in a prepared script.
for n,src in [('LibraryLookupEngine.js',original.engine),('DispatchRequest.js',original.private)]:
 built=(runtime/n).read_text()
 for k,t in TOKENS.items():built=built.replace(t,'%'+k+'%')
 assert built==src,n
print(json.dumps({'version':VERSION,'compactPageBytes':{p.name:p.stat().st_size for p in compact.glob('*.txt')},'embeddedPageBytes':{p.name:p.stat().st_size for p in (ROOT/'pad').glob('*.txt')},'runtimeHashes':hashes,'nativeAcceptance':'NOT_RUN'},indent=2))
