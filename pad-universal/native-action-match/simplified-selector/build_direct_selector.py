"""Build direct-selector WorkbookReader from the pre-existing bundled startup candidate.
No changes to runtime file pins, other pages, or SmartRecruiters save logic."""
from pathlib import Path
import json, hashlib, re, subprocess, sys
HERE=Path(__file__).resolve().parent
BUNDLE=HERE.parent/'bundled-startup'
if not BUNDLE.is_dir(): BUNDLE=HERE.parent/'no-manual-runtime'
# Generate exact original bundled startup, independently from the current page.
subprocess.run([sys.executable,str(BUNDLE/'build_no_manual_runtime.py')],check=True,capture_output=True)
base=(BUNDLE/'WorkbookReader.txt').read_bytes()
subprocess.run([sys.executable,str(HERE/'build_selector_assets.py')],check=True,capture_output=True)
helper=(HERE/'direct-selector.ps1').read_text(encoding='ascii')
def encode(s): return s.replace('\\','\\\\').replace("'", "\\'").replace('"','\\"').replace('%','%%')
def decode(s):return re.sub(r"\\([\\'\"])",r"\1",s).replace('%%','%')
page=base.decode('ascii').replace('\r\n','\n')
anchor="function Invoke-SRSelectedBootstrap([string]$InputPath) {"
assert page.count(anchor)==1
page=page.replace(anchor,encode(helper).replace('%%DetectedBanner%%','%DetectedBanner%')+'\n'+anchor)
old='$settings=Show-SRSettings $book;'
assert page.count(old)==1
page=page.replace(old,'$settings=Show-SRDirectSettings $book;')
probe="WebAutomation.LaunchChrome.AttachToChromeByUrl TabUrl: $"+("'"*3)+"smartrecruiters.com"+("'"*3)+" AttachTimeout: 30 BrowserInstance=> Browser\nWebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript: $"+("'"*3)+encode((HERE/'detect.js').read_text().strip())+("'"*3)+" Result=> DetectedBanner\n"
page=page.replace('SET BootJson TO',probe+'SET BootJson TO',1)
page=page.replace('        Reset-SRResumeTrace',encode("        if($frame.settings.modules -contains 'access_groups' -and !$frame.settings.tenantId){throw 'Restart with tenant ID.'}\n")+'        Reset-SRResumeTrace')
out=page.replace('\n','\r\n').encode('ascii')
(HERE/'WorkbookReader.txt').write_bytes(out)
boot=re.search(r"^Scripting\.RunPowershellScript\.RunScript Script: \$'''([\s\S]*?)''' ScriptOutput=> BootJson$",page,re.M)
# Regex starts at first PowerShell action, so take the last action header.
script=boot[1].rsplit("Scripting.RunPowershellScript.RunScript Script: $'''",1)[-1]
manifest={'baselineSha256':hashlib.sha256(base).hexdigest(),'pageSha256':hashlib.sha256(out).hexdigest(),'pageBytes':len(out),'decodedBootstrapChars':len(decode(script)),'nativePAD':'PRIOR_DIRECT_PAGE_OPEN_OBSERVED_SIMPLIFIED_SUBMIT_NOT_RUN'}
(HERE/'direct-selector-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
