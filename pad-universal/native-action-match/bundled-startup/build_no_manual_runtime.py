"""Generate just WorkbookReader with a bundled, hash-pinned runtime. No external source/download.
The archive is normal ZIP packaging of existing readable repository source, never a policy bypass.
"""
from pathlib import Path
import io, json, zipfile, hashlib, base64, re

HERE=Path(__file__).resolve().parent
RUNTIME=HERE.parents[1]/'runtime'
if not RUNTIME.is_dir():
    RUNTIME=HERE.parent/'repo'/'pad-universal'/'runtime'
SOURCE=HERE/'source-WorkbookReader.txt'
OUT=HERE/'WorkbookReader.txt'
CHUNK_BYTES=6000
expected=json.loads((RUNTIME/'SHA256SUMS.json').read_text())
assert len(expected)==5
runtime={name:(RUNTIME/name).read_bytes() for name in sorted(expected)}
assert all(hashlib.sha256(raw).hexdigest()==expected[n] for n,raw in runtime.items())
archive=io.BytesIO()
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,data in runtime.items():
        info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
        info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
payload=archive.getvalue()
chunks=[payload[i:i+CHUNK_BYTES] for i in range(0,len(payload),CHUNK_BYTES)]
zipsha=hashlib.sha256(payload).hexdigest()
def ps_literal(source):
    """Same escaping as PAD source. Preserve only the verified PAD transport token."""
    s=source.replace('\\','\\\\').replace("'", "\\'").replace('"','\\"').replace('%','%%')
    return "$'''"+s.replace('%%InstallToken%%','%InstallToken%')+"'''"
def ps_action(source,out,indent='    '):
    s=indent+'Scripting.RunPowershellScript.RunScript Script: '+ps_literal(source)+' ScriptOutput=> '+out
    return s
def result_guard(out,object_var,indent='    '):
    return (
        f"{indent}IF {out} = $'''''' THEN\n"
        f"{indent}    EXIT Code: 1 ErrorMessage: $'''PowerShell returned no output while preparing the bundled runtime. Stop and inspect the action error. No SmartRecruiters save was started by this startup.'''\n"
        f"{indent}END\n"
        f"{indent}Variables.ConvertJsonToCustomObject Json: {out} CustomObject=> {object_var}\n"
        f"{indent}IF {object_var}['status'] <> $'''READY''' THEN\n"
        f"{indent}    EXIT Code: 1 ErrorMessage: {object_var}['message']\n"
        f"{indent}END\n"
    )
stage_code=r"""$ErrorActionPreference='Stop'
$token='%InstallToken%'
if($token -cnotmatch '^[a-f0-9]{32}$'){throw 'Invalid local installer token.'}
$stage=Join-Path (Join-Path $env:LOCALAPPDATA 'SR_Universal\InstallStage') $token
if(!(Test-Path -LiteralPath $stage -PathType Container)){throw 'Local staging directory is missing.'}
"""
def chunk_script(index,data):
    b64=base64.b64encode(data).decode()
    name=f'part-{index:03d}.bin'
    return "try {\n"+stage_code+f"""$part=Join-Path $stage '{name}'
$bytes=[Convert]::FromBase64String('{b64}')
if($bytes.Length -ne {len(data)}){{throw 'Embedded runtime chunk length differs.'}}
$stream=[IO.File]::Open($part,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try{{$stream.Write($bytes,0,$bytes.Length);$stream.Flush($true)}}finally{{$stream.Dispose()}}
@{{status='READY';message='Runtime chunk {index+1} stored.'}}|ConvertTo-Json -Compress
}}catch{{@{{status='ERROR';message=$_.Exception.Message}}|ConvertTo-Json -Compress}}"""
exp_ps="@{\n"+'\n'.join(f" '{n}'='{h}'" for n,h in sorted(expected.items()))+"\n}"
lengths="@("+','.join(str(len(c)) for c in chunks)+")"
final_source=r"""$ErrorActionPreference='Stop'
$stage=$null
try {
"""+stage_code+f"""$expected={exp_ps}
$lengths={lengths}
$runtime=Join-Path $env:LOCALAPPDATA 'SR_Universal\\Runtime\\v1.4.0-api1'
function Get-SRBytesHash([byte[]]$data){{
 $h=[Security.Cryptography.SHA256]::Create()
 try{{return [BitConverter]::ToString($h.ComputeHash($data)).Replace('-','').ToLowerInvariant()}}finally{{$h.Dispose()}}
}}
$memory=New-Object IO.MemoryStream
try {{
 for($i=0;$i -lt $lengths.Count;$i++){{
  $part=Join-Path $stage ('part-{{0:D3}}.bin' -f $i)
  if(!(Test-Path -LiteralPath $part -PathType Leaf)){{throw ('Missing embedded runtime chunk: '+$i)}}
  if((Get-Item -LiteralPath $part).Length -ne $lengths[$i]){{throw ('Runtime chunk length differs: '+$i)}}
  $bytes=[IO.File]::ReadAllBytes($part)
  $memory.Write($bytes,0,$bytes.Length)
 }}
 $archiveBytes=$memory.ToArray()
}}finally{{$memory.Dispose()}}
if($archiveBytes.Length -ne {len(payload)} -or (Get-SRBytesHash $archiveBytes) -ne '{zipsha}'){{throw 'Bundled runtime archive SHA-256 differs. Do not continue.'}}
Add-Type -AssemblyName System.IO.Compression
$memory=[IO.MemoryStream]::new($archiveBytes,$false)
$zip=$null
$verified=@{{}}
try {{
 $zip=[IO.Compression.ZipArchive]::new($memory,[IO.Compression.ZipArchiveMode]::Read,$false)
 if($zip.Entries.Count -ne $expected.Count){{throw 'Embedded runtime has an unexpected number of files.'}}
 foreach($name in $expected.Keys){{
  $matches=@($zip.Entries | Where-Object{{$_.FullName -ceq $name}})
  if($matches.Count -ne 1){{throw ('Embedded runtime file missing or duplicated: '+$name)}}
  $entry=$matches[0]
  if($entry.Length -lt 1 -or $entry.Length -gt 1048576){{throw ('Unexpected embedded runtime file size: '+$name)}}
  $entryStream=$entry.Open();$buffer=New-Object byte[] 8192;$fileMemory=New-Object IO.MemoryStream
  try {{
   while(($read=$entryStream.Read($buffer,0,$buffer.Length)) -gt 0){{
    if($fileMemory.Length+$read -gt 1048576){{throw 'Embedded runtime expansion limit exceeded.'}}
    $fileMemory.Write($buffer,0,$read)
   }}
   $fileBytes=$fileMemory.ToArray()
  }}finally{{$entryStream.Dispose();$fileMemory.Dispose()}}
  if((Get-SRBytesHash $fileBytes) -ne $expected[$name]){{throw ('Embedded runtime hash differs: '+$name)}}
  $verified[$name]=$fileBytes
 }}
}}finally{{if($zip){{$zip.Dispose()}};$memory.Dispose()}}
# All five source files are now verified. Never overwrite an installed file.
[void][IO.Directory]::CreateDirectory($runtime)
foreach($name in $expected.Keys){{
 $dest=Join-Path $runtime $name
 if(Test-Path -LiteralPath $dest -PathType Leaf){{
  if((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected[$name]){{throw ('Refusing to overwrite differing runtime: '+$dest)}}
  continue
 }}
 $temp=Join-Path $runtime ('.'+$name+'.'+$token+'.tmp')
 try {{
  $stream=[IO.File]::Open($temp,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
  try{{$fileBytes=$verified[$name];$stream.Write($fileBytes,0,$fileBytes.Length);$stream.Flush($true)}}finally{{$stream.Dispose()}}
  if((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected[$name]){{throw ('Local staged hash differs: '+$name)}}
  try{{[IO.File]::Move($temp,$dest)}}catch{{
   if(!(Test-Path -LiteralPath $dest -PathType Leaf) -or (Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected[$name]){{throw}}
  }}
 }}finally{{if(Test-Path -LiteralPath $temp -PathType Leaf){{Remove-Item -LiteralPath $temp -Force -ErrorAction SilentlyContinue}}}}
}}
foreach($name in $expected.Keys){{
 $p=Join-Path $runtime $name
 if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected[$name]){{throw ('Installed runtime hash differs: '+$name)}}
}}
@{{status='READY';message='Embedded runtime prepared and verified.'}}|ConvertTo-Json -Compress
}}catch{{@{{status='ERROR';message=$_.Exception.Message}}|ConvertTo-Json -Compress}}
finally{{if($stage -and (Test-Path -LiteralPath $stage -PathType Container)){{Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue}}}}"""
# The original preflight is retained except for generating the staging ID.
text=SOURCE.read_text(encoding='utf-8-sig')
old=r"if($missing.Count -gt 0){@{status=\'NEED_RUNTIME\';message=(\'Missing: \'+($missing -join \', \'))}|ConvertTo-Json -Compress}"
new="""if($missing.Count -gt 0){
 $token=[Guid]::NewGuid().ToString('N')
 $stage=Join-Path (Join-Path $env:LOCALAPPDATA 'SR_Universal\\InstallStage') $token
 [void][IO.Directory]::CreateDirectory($stage)
 @{status='NEED_RUNTIME';stageToken=$token;message='Preparing bundled runtime automatically.'}|ConvertTo-Json -Compress
}"""
new_escaped=new.replace('\\','\\\\').replace("'", "\\'")
assert text.count(old)==1
text=text.replace(old,new_escaped)
# Replace only the NEED_RUNTIME block, retaining all input, bootstrap and recovery logic.
start=text.index("IF RuntimeStatus['status'] = $'''NEED_RUNTIME''' THEN")
end=text.index("IF RuntimeStatus['status'] <> $'''READY''' THEN",start)
install=["IF RuntimeStatus['status'] = $'''NEED_RUNTIME''' THEN\n",
         "    SET InstallToken TO RuntimeStatus['stageToken']\n"]
for idx,data in enumerate(chunks):
    install.append("    SET InstallResult TO $''''''\n")
    install.append(ps_action(chunk_script(idx,data),'InstallResult')+'\n')
    install.append(result_guard('InstallResult','InstallStatus'))
install.append("    SET RuntimeCheck TO $''''''\n")
install.append(ps_action(final_source,'RuntimeCheck')+'\n')
install.append(result_guard('RuntimeCheck','RuntimeStatus'))
install.append("END\n")
out=text[:start]+''.join(install)+text[end:]
OUT.write_bytes(out.replace('\n','\r\n').encode('ascii'))
# Additional transparency: keep a standalone archive and scripts in the development checkout,
# not required on user's machine.
(HERE/'embedded-runtime.zip').write_bytes(payload)
(HERE/'installer-final.ps1').write_text(final_source,encoding='utf-8')
for i,ch in enumerate(chunks):(HERE/f'chunk-{i:03d}.ps1').write_text(chunk_script(i,ch),encoding='utf-8')
manifest={'archiveBytes':len(payload),'archiveSha256':zipsha,'chunkCount':len(chunks),'chunkSizes':[len(ch) for ch in chunks],'runtimeSha256':expected,'pageBytes':OUT.stat().st_size,'maxChunkScriptChars':max(len(chunk_script(i,c)) for i,c in enumerate(chunks)),'nativePAD':'NOT_RUN'}
(HERE/'bundled-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
