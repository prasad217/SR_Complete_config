"""Generate three full-page classic PAD replacements. Runtime files and save contracts are untouched."""
from pathlib import Path
import json, re, hashlib
HERE=Path(__file__).resolve().parent
PAGES=HERE/'pages'; PAGES.mkdir(exist_ok=True)
RUNTIME=HERE.parents[1]/'runtime'
if not RUNTIME.is_dir():RUNTIME=HERE.parent/'repo'/'pad-universal'/'runtime'
pins=json.loads((RUNTIME/'SHA256SUMS.json').read_text())
assert all(hashlib.sha256((RUNTIME/k).read_bytes()).hexdigest()==v for k,v in pins.items())
IN=65536
OUT=12000
MAX=67108864
footer='''\n# [ControlRepository][PowerAutomateDesktop]\n\n{\n  "ControlRepositorySymbols": [],\n  "ImageRepositorySymbol": {\n    "Name": "imgrepo",\n    "ImportMetadata": {},\n    "Repository": "{\\r\\n \\"Folders\\": [],\\r\\n \\"Images\\": [],\\r\\n \\"Version\\": 1\\r\\n}"\n  }\n}\n'''
def literal(s):
    # Only named PAD substitutions are left unescaped; literal JS percent signs are doubled.
    s=s.replace('\\','\\\\').replace("'", "\\'").replace('"','\\"').replace('%','%%')
    s=re.sub(r'%%([A-Za-z][A-Za-z0-9]*)%%',r'%\1%',s)
    return "$'''"+s+"'''"
def action(script,output,indent=''):
    return indent+'Scripting.RunPowershellScript.RunScript Script: '+literal(script)+' ScriptOutput=> '+output+'\n'
def guard(out,var,indent=''):
    return f"""{indent}IF {out} = $'''''' THEN
{indent}    EXIT Code: 1 ErrorMessage: $'''PowerShell returned no output. Inspect the highlighted action; resume the checkpoint if execution may have started.'''
{indent}END
{indent}Variables.ConvertJsonToCustomObject Json: {out} CustomObject=> {var}
{indent}IF {var}['status'] = $'''ERROR''' THEN
{indent}    EXIT Code: 1 ErrorMessage: {var}['message']
{indent}END
"""
def ps(body):return "$ErrorActionPreference='Stop'\ntry{\n"+body+"\n}catch{@{status='ERROR';message=$_.Exception.Message}|ConvertTo-Json -Compress}"
def runpath():
    return """$dir=@'
%RunFolder%
'@
$dir=[IO.Path]::GetFullPath($dir)
if(!(Test-Path -LiteralPath $dir -PathType Container)){throw 'Run directory missing.'}
"""
def runtime():
    return """$runtime=Join-Path $env:LOCALAPPDATA 'SR_Universal\\Runtime\\v1.4.0-api1'
function Get-SRVerifiedFile([string]$Name,[string]$Expected){
 $p=Join-Path $runtime $Name
 if(!(Test-Path -LiteralPath $p -PathType Leaf)){throw ('Missing runtime file: '+$Name)}
 if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Expected){throw ('Runtime SHA-256 differs: '+$Name)}
 return $p
}
"""+f". (Get-SRVerifiedFile 'windows.ps1' '{pins['windows.ps1']}')\n"
checkpoint="""function Read-Checkpoint {
 $p=Join-Path $dir 'checkpoint.json'
 $f=Get-Content -LiteralPath $p -Raw -Encoding UTF8|ConvertFrom-Json
 if($f.version -ne '1.3.3' -or !$f.runId -or [IO.Path]::GetFullPath([string]$f.runDir) -ine $dir){throw 'Run checkpoint identity differs.'}
 return $f
}
function Set-Progress([string]$Stage,[string]$Detail){
 Write-SRAtomic (Join-Path $dir 'progress.json') (ConvertTo-Json -InputObject @{stage=$Stage;detail=$Detail;updatedAt=[DateTime]::UtcNow.ToString('o')} -Compress)
}
"""
def pathfn():
    return f"""function PacketPath([string]$Id,[string]$Kind){{
 if($Id -cnotmatch '^[a-f0-9]{{32}}$' -or $Kind -notin @('frame','tick','response')){{throw 'Invalid transfer identifier.'}}
 return (Join-Path $dir ('transport-'+$Kind+'-'+$Id+'.b64'))
}}
"""
# All response packets are either <= OUT inline or streamed into a run-local file.
# No nonlocal listeners, no new native PAD action families.
meta_js=f"""function __SRPadMeta(value,id){{if(typeof value!=='string'||value.length<1||value.length>{MAX}||!/^[A-Za-z0-9+/]+={{0,2}}$/.test(value))throw Error('Invalid or oversized automation packet.');if(value.length<={OUT}){{delete window.__SRPadOutput;return {{id,length:value.length,lastIndex:-1,inlineB64:value}};}}window.__SRPadOutput={{id,value}};return {{id,length:value.length,lastIndex:Math.ceil(value.length/{OUT})-1,inlineB64:''}};}}"""
# Bootstrap synchronization only on first cycle. Important: resume may reset trace/worker id.
boot=ps(runpath()+runtime()+checkpoint+"""$fresh=ConvertFrom-SRB64 '%FrameB64%'
$disk=Read-Checkpoint
if($fresh.runId -cne $disk.runId -or $fresh.contextHash -cne $disk.contextHash -or $fresh.cursor -ne $disk.cursor -or [IO.Path]::GetFullPath([string]$fresh.runDir) -ine $dir -or $fresh.phase -ne $disk.phase){throw 'Bootstrap checkpoint differs. Stop and resume the correct checkpoint.'}
if($fresh.phase -eq 'EXECUTE'){Enter-SRTenantLock $fresh}
Save-SRCheckpoint $fresh
@{status='READY'}|ConvertTo-Json -Compress""")
prep=ps(runpath()+runtime()+checkpoint+pathfn()+f"""
$f=Read-Checkpoint
$flag=Join-Path $dir 'transport-context-required.flag'
$hydrate=([int]'%EngineCycle%' -eq 1) -or (Test-Path -LiteralPath $flag -PathType Leaf)
Set-Progress 'PREPARE_FRAME' ('cycle '+[string]'%EngineCycle%'+'; phase '+$f.phase)
$mem=[IO.MemoryStream]::new()
$gz=[IO.Compression.GZipStream]::new($mem,[IO.Compression.CompressionMode]::Compress,$true)
try{{
 $raw=$hydrate -and $f.phase -eq 'DISCOVER'
 if($hydrate -and !$raw){{$f=Expand-SRContext $f}}
 $prefix=[Text.Encoding]::UTF8.GetBytes(('['+(ConvertTo-Json -InputObject $f -Depth 100 -Compress)))
 $gz.Write($prefix,0,$prefix.Length)
 if($raw){{
  $ctx=[IO.File]::OpenRead($f.contextFile)
  try{{
   $actual=(Get-FileHash -InputStream $ctx -Algorithm SHA256).Hash
   if($actual -ne $f.contextHash){{throw 'Immutable workbook hash differs.'}}
   $ctx.Position=0
   $gz.WriteByte(44)
   $ctx.CopyTo($gz)
  }}finally{{$ctx.Dispose()}}
 }}
 $gz.WriteByte(93)
}}finally{{$gz.Dispose()}}
$packet=[Convert]::ToBase64String($mem.ToArray());$mem.Dispose()
$id=[Guid]::NewGuid().ToString('N')
$source=[IO.File]::ReadAllText((Get-SRVerifiedFile 'LibraryLookupEngine.js' '{pins['LibraryLookupEngine.js']}'),[Text.Encoding]::UTF8)
$marker="const frame=decode('__SR_FRAME_PACKET__');"
if(!$source.Contains($marker)){{throw 'Library adapter marker differs.'}}
$last=-1;$hash='';$inline=''
if($packet.Length -le {IN}){{$inline=$packet}}
else{{
 [IO.File]::WriteAllText((PacketPath $id 'frame'),$packet,[Text.Encoding]::ASCII)
 $hash=(Get-FileHash -LiteralPath (PacketPath $id 'frame') -Algorithm SHA256).Hash
 $last=[int][Math]::Ceiling($packet.Length/{IN}.0)-1
}}
$source=$source.Replace($marker,'const frame=inputFrame;').Replace('function ExecuteScript() {{','function __SRPadTick(inputFrame) {{')
$meta=@'
{meta_js.replace(str(MAX),'536870912')}
{(HERE/'bridge.js').read_text()}
'@
$wrapper="return startTransfer('"+$id+"',"+($last+1)+","+$packet.Length+",'"+$inline+"');}}"
if($hydrate -and (Test-Path -LiteralPath $flag)){{Remove-Item -LiteralPath $flag}}
Set-Progress 'FRAME_READY' ('cycle '+[string]'%EngineCycle%'+'; '+$packet.Length+' Base64 chars; '+($last+1)+' transfer chunks')
@{{status='READY';id=$id;lastIndex=$last;length=$packet.Length;hash=$hash;script=("function ExecuteScript() {{`n"+$source+"`n"+$meta+"`n"+$wrapper)}}|ConvertTo-Json -Depth 4 -Compress""")
upload=ps(runpath()+pathfn()+f"""
$id='%LibraryTransferId%';$index=[int]'%UploadIndex%';$length=[int]'%LibraryLength%'
if($index -lt 0 -or $length -lt 1){{throw 'Invalid frame chunk parameters.'}}
$p=PacketPath $id 'frame';if($index -eq 0 -and (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash -cne '%LibraryHash%'){{throw 'Staged frame hash differs.'}};$stream=[IO.File]::OpenRead($p)
try{{
 if($stream.Length -ne $length){{throw 'Frame staging length differs.'}}
 $start=[long]$index*{IN};if($start -ge $length){{throw 'Frame chunk outside staging file.'}}
 $count=[int][Math]::Min({IN},$length-$start);$part=New-Object byte[] $count
 [void]$stream.Seek($start,[IO.SeekOrigin]::Begin);$read=0
 while($read -lt $count){{$n=$stream.Read($part,$read,$count-$read);if($n -le 0){{throw 'Incomplete frame read.'}};$read+=$n}}
}}finally{{$stream.Dispose()}}
$chunk=[Text.Encoding]::ASCII.GetString($part)
if($chunk -cnotmatch '^[A-Za-z0-9+/]+={{0,2}}$'){{throw 'Invalid staged Base64 chunk.'}}
$js="function ExecuteScript(){{const id='"+$id+"',i="+$index+",s='"+$chunk+"';if(i===0)window.__SRPadFrame={{id,parts:[],length:0}};const p=window.__SRPadFrame;if(!p||p.id!==id||p.parts.length!==i)throw Error('Frame chunk order differs');p.parts.push(s);p.length+=s.length;return 'OK';}}"
@{{status='READY';script=$js}}|ConvertTo-Json -Compress""")
library="""SET ProgressText TO $'''Preparing library context for engine cycle %EngineCycle%'''
IF EngineCycle = 1 THEN
"""+action(boot,'BootSyncJson','    ')+guard('BootSyncJson','BootSync','    ')+"""END
SET LibraryPacketJson TO $''''''
"""+action(prep,'LibraryPacketJson')+guard('LibraryPacketJson','LibraryPacket')+"""SET LibraryTransferId TO LibraryPacket['id']
SET LibraryLength TO LibraryPacket['length']
SET LibraryHash TO LibraryPacket['hash']
SET UploadLastIndex TO LibraryPacket['lastIndex']
SET LibraryScript TO LibraryPacket['script']
IF UploadLastIndex >= 0 THEN
    LOOP UploadIndex FROM 0 TO UploadLastIndex STEP 1
        SET ProgressText TO $'''Uploading workbook context chunk %UploadIndex% / %UploadLastIndex% (zero-based)'''
"""+action(upload,'UploadJson','        ')+guard('UploadJson','UploadChunk','        ')+"""        SET UploadScript TO UploadChunk['script']
        WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: UploadScript Result=> UploadAck
        IF UploadAck <> $'''OK''' THEN
            EXIT Code: 1 ErrorMessage: $'''Browser rejected the context chunk. Stop and resume the saved checkpoint.'''
        END
    END
END
SET ProgressText TO $'''Running library analysis (cycle %EngineCycle%)'''
WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: LibraryScript Result=> TransferStart
SET TransferPoll TO $'''function ExecuteScript(){const s=window.__srTransfer;return JSON.stringify(s&&s.id===\\'%LibraryTransferId%\\'?s.result:{status:\\'ERROR\\',message:\\'Browser page changed during analysis.\\'});}'''
LOOP TransferIndex FROM 1 TO 600 STEP 1
    WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: TransferPoll Result=> TickInfoJson
    Variables.ConvertJsonToCustomObject Json: TickInfoJson CustomObject=> TickInfo
    IF TickInfo['status'] = $'''READY''' THEN
        EXIT LOOP
    END
    IF TickInfo['status'] = $'''ERROR''' THEN
        EXIT Code: 1 ErrorMessage: TickInfo['message']
    END
    WAIT 0.2
END
IF TickInfo['status'] <> $'''READY''' THEN
    EXIT Code: 1 ErrorMessage: $'''Browser analysis timed out. Check progress.json and resume the checkpoint.'''
END
SET TickCodec TO TickInfo['codec']
"""
# Browser output retrieval and local appending. Splitting ensures no multi-megabyte PAD -> PowerShell substitution.
append=ps(runpath()+pathfn()+f"""
$id='%ReceiveId%';$kind='%ReceiveKind%';$index=[int]'%ReceiveIndex%';$length=[int]'%ReceiveLength%'
$chunk='%ReceiveChunk%'
if($index -lt 0 -or $length -lt 1 -or $length -gt {MAX}){{throw 'Invalid output packet parameters.'}}
$start=[long]$index*{OUT};$expected=[int][Math]::Min({OUT},$length-$start)
if($expected -le 0 -or $chunk.Length -ne $expected -or $chunk -cnotmatch '^[A-Za-z0-9+/]+={{0,2}}$'){{throw 'Output packet length or format differs.'}}
$p=PacketPath $id $kind
if($index -eq 0){{$stream=[IO.File]::Open($p,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)}}
else{{$stream=[IO.File]::Open($p,[IO.FileMode]::Append,[IO.FileAccess]::Write,[IO.FileShare]::None)}}
try{{if($stream.Length -ne $start){{throw 'Output packet chunk order differs.'}};$bytes=[Text.Encoding]::ASCII.GetBytes($chunk);$stream.Write($bytes,0,$bytes.Length);$stream.Flush()}}finally{{$stream.Dispose()}}
@{{status='READY'}}|ConvertTo-Json -Compress""")
def receive(meta,kind,indent=''):
    s=f"""SET ReceiveId TO {meta}['id']
SET ReceiveLength TO {meta}['length']
SET ReceiveLastIndex TO {meta}['lastIndex']
SET ReceiveInline TO {meta}['inlineB64']
SET ReceiveKind TO $'''{kind}'''
IF ReceiveLastIndex >= 0 THEN
    LOOP ReceiveIndex FROM 0 TO ReceiveLastIndex STEP 1
        SET ProgressText TO $'''Receiving {kind} chunk %ReceiveIndex% / %ReceiveLastIndex% (zero-based)'''
        SET ReceiveScript TO $'''function ExecuteScript(){{const p=window.__SRPadOutput;if(!p||p.id!==\\'%ReceiveId%\\'||p.value.length!==%ReceiveLength%)throw Error(\\'Output transfer changed\\');return p.value.slice(%ReceiveIndex%*{OUT},(%ReceiveIndex%+1)*{OUT});}}'''
        WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: ReceiveScript Result=> ReceiveChunk
"""+action(append,'AppendJson','        ')+guard('AppendJson','AppendStatus','        ')+"""    END
END
"""
    return ''.join(indent+line+'\n' for line in s.rstrip('\n').split('\n'))
# Do not indent script body or blank lines inside PAD literals by using receive() only at top level.
readout=f"""
function Read-OutputPacket {{
 $id='%ReceiveId%';$kind='%ReceiveKind%';$length=[int]'%ReceiveLength%';$last=[int]'%ReceiveLastIndex%'
 if($length -lt 1 -or $length -gt {MAX}){{throw 'Output packet outside supported size.'}}
 if($last -lt 0){{$b64='%ReceiveInline%'}}else{{$p=PacketPath $id $kind;$b64=[IO.File]::ReadAllText($p,[Text.Encoding]::ASCII)}}
 if($b64.Length -ne $length -or $b64 -cnotmatch '^[A-Za-z0-9+/]+={{0,2}}$'){{throw 'Incomplete automation response packet.'}}
 return $b64
}}
function Remove-OutputPacket {{
 if([int]'%ReceiveLastIndex%' -ge 0){{$p=PacketPath '%ReceiveId%' '%ReceiveKind%';if(Test-Path -LiteralPath $p -PathType Leaf){{Remove-Item -LiteralPath $p -Force}}}}
}}
"""
report_finish=ps(runpath()+runtime()+checkpoint+pathfn()+readout+f"""
Set-Progress 'PROCESS_TICK' ('cycle '+[string]'%EngineCycle%')
$b64=Read-OutputPacket
if('%TickCodec%' -eq 'gzip'){{
 $mem=[IO.MemoryStream]::new([Convert]::FromBase64String($b64),$false)
 $gz=[IO.Compression.GZipStream]::new($mem,[IO.Compression.CompressionMode]::Decompress)
 $reader=[IO.StreamReader]::new($gz,[Text.Encoding]::ASCII)
 try{{$b64=$reader.ReadToEnd()}}finally{{$reader.Dispose();$mem.Dispose()}}
}}
$tick=ConvertFrom-SRB64 $b64;$disk=Read-Checkpoint
if($tick.frame.runId -cne $disk.runId -or [IO.Path]::GetFullPath([string]$tick.frame.runDir) -ine $dir -or $tick.frame.cursor -ne $disk.cursor){{throw 'Tick identity differs from saved checkpoint.'}}
$template=[IO.File]::ReadAllText((Get-SRVerifiedFile 'dashboard.html' '{pins['dashboard.html']}'),[Text.Encoding]::UTF8)
if($tick.kind -eq 'NEED_CONTEXT'){{
 Write-SRAtomic (Join-Path $dir 'transport-context-required.flag') $disk.runId
 $result=@{{status='CONTINUE';frameB64=''}}
}}else{{
 $result=Invoke-SRProcessTick $b64 $template
 # No large frame or request is returned through PAD. The original function saved the checkpoint.
 $result.frameB64='';$result.requestB64=''
}}
Remove-OutputPacket
$p=PacketPath '%LibraryTransferId%' 'frame';if(Test-Path -LiteralPath $p -PathType Leaf){{Remove-Item -LiteralPath $p -Force}}
Set-Progress ([string]$result.status) ('cycle '+[string]'%EngineCycle%'; if($result.message){{[string]$result.message}})
$result|ConvertTo-Json -Depth 10 -Compress""".replace("('cycle '+[string]'%EngineCycle%'; if($result.message){[string]$result.message})","('cycle '+[string]'%EngineCycle%'+$(if($result.message){'; '+[string]$result.message}else{''}))"))
report=receive('TickInfo','tick')+"""SET ProgressText TO $'''Processing analysis result (cycle %EngineCycle%)'''
SET ControlJson TO $''''''
"""+action(report_finish,'ControlJson')+guard('ControlJson','Control')+"""SET ProgressText TO Control['status']
"""
dispatch_prep=ps(runpath()+runtime()+checkpoint+f"""
$f=Read-Checkpoint;$pending=@($f.trace)[-1]
if(!$pending -or !$pending.request -or !$pending.nonce -or $null -ne $pending.response){{throw 'No pending request in checkpoint; no request dispatched.'}}
if($f.phase -eq 'EXECUTE'){{Enter-SRTenantLock $f}}
Set-Progress 'DISPATCH_REQUEST' ([string]$pending.request.tag)
$id=[Guid]::NewGuid().ToString('N')
$mini=@{{runId=$f.runId;objectKey=$f.objectKey;workerId=$f.workerId;trace=@(@{{nonce=$pending.nonce}})}}
$source=[IO.File]::ReadAllText((Get-SRVerifiedFile 'DispatchRequest.js' '{pins['DispatchRequest.js']}'),[Text.Encoding]::UTF8)
$source=$source.Replace('__SR_FRAME_PACKET__',(ConvertTo-SRB64 $mini)).Replace('__SR_REQUEST_PACKET__',(ConvertTo-SRB64 $pending.request)).Replace('function ExecuteScript() {{','function __SRPadDispatch() {{')
$meta=@'
{meta_js}
'@
$wrapper="const r=JSON.parse(__SRPadDispatch());if(r.pending)return JSON.stringify({{pending:true}});return JSON.stringify({{pending:false,...__SRPadMeta(r.responseB64,'"+$id+"')}});}}"
@{{status='READY';id=$id;nonce=$pending.nonce;script=("function ExecuteScript() {{`n"+$source+"`n"+$meta+"`n"+$wrapper)}}|ConvertTo-Json -Depth 4 -Compress""")
dispatch_finish=ps(runpath()+runtime()+checkpoint+pathfn()+readout+"""
$f=Read-Checkpoint;$pending=@($f.trace)[-1]
if(!$pending -or $pending.nonce -cne '%PendingNonce%' -or $null -ne $pending.response){throw 'Pending request changed; do not repeat a save.'}
if('%ResponseReady%' -eq 'True'){$response=Read-OutputPacket}
else{$response='eyJzdGF0dXMiOiAwLCAiYm9keSI6IHsibWVzc2FnZSI6ICJCb3VuZGVkIHRyYW5zcG9ydCBwb2xsaW5nIGV4cGlyZWQuIFJlY29uY2lsZSBhbnkgd3JpdGUuIn19'}
$result=Invoke-SRCompleteRequest (ConvertTo-SRB64 $f) $response
if('%ResponseReady%' -eq 'True'){Remove-OutputPacket}
$result.frameB64=''
Set-Progress 'REQUEST_RECEIPT' ([string]$pending.request.tag)
$result|ConvertTo-Json -Depth 10 -Compress""")
# Receive is top level; use the bounded timeout packet as a small synthetic meta object when no browser result.
dispatch="""SET ProgressText TO $'''Preparing next authorized request'''
SET DispatchPacketJson TO $''''''
"""+action(dispatch_prep,'DispatchPacketJson')+guard('DispatchPacketJson','DispatchPacket')+"""SET PendingNonce TO DispatchPacket['nonce']
SET DispatchScript TO DispatchPacket['script']
SET ResponseReady TO False
LOOP PollIndex FROM 1 TO 160 STEP 1
    SET ProgressText TO $'''Waiting for request response (poll %PollIndex% of 160)'''
    WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: DispatchScript Result=> PollJson
    Variables.ConvertJsonToCustomObject Json: PollJson CustomObject=> Poll
    IF Poll['pending'] = False THEN
        SET ResponseReady TO True
        EXIT LOOP
    END
    WAIT 0.2
END
IF ResponseReady = False THEN
    SET PollJson TO """+literal('{"id":"00000000000000000000000000000000","length":1,"lastIndex":-1,"inlineB64":""}')+"""
    Variables.ConvertJsonToCustomObject Json: PollJson CustomObject=> Poll
END
"""+receive('Poll','response')+"""SET ProgressText TO $'''Recording request receipt'''
SET ControlJson TO $''''''
"""+action(dispatch_finish,'ControlJson')+guard('ControlJson','Control')+"""SET FrameB64 TO Control['frameB64']
"""
report=report.replace(str(MAX),'536870912')
for name,body in [('LibraryLookupEngine',library),('ReportEngine',report),('DispatchRequest',dispatch)]:
    (PAGES/(name+'.txt')).write_bytes((body.rstrip('\n')+'\n'+footer).replace('\n','\r\n').encode('ascii'))
    print(name,len(body),len((PAGES/(name+'.txt')).read_bytes()))
