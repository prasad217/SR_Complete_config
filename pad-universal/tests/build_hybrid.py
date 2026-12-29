"""Rebuild the exact five q10 classic PAD pages from q9 source and new direct public adapter.
All runtime assets are bundled; no external runtime downloads. Historical pages are not altered.
"""
from pathlib import Path
import hashlib,json,re,subprocess,sys,shutil
ROOT=Path(__file__).resolve().parents[1]
src=ROOT/'src'
runtime=ROOT/'runtime'; runtime.mkdir(exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def read(n):return (src/n).read_text()
def write(p,s):p.write_bytes(s.encode('utf-8'))
js,bridge,browser=read('universal.js'),read('runtime-bridge.js'),read('browser-adapter.js')
build_id=hashlib.sha256((js+bridge+browser).encode()).hexdigest()
codec="function decode(s){return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(s),c=>c.charCodeAt(0))));}function encode(v){return btoa(unescape(encodeURIComponent(JSON.stringify(v))));}"
guard="if(frame.settings.modules.some(m=>!['offer_templates','job_specific_sets'].includes(m)&&!(m==='access_groups'&&frame.settings.publicApi===true)))SRBrowser.guard(frame.settings.tenantId,frame.settings.target);"
engine='function ExecuteScript() {\nif(!window.SRUniversal||window.SRUniversal.VERSION!=="1.3.3"||!window.SRBridge||window.__SRBuild!=="'+build_id+'"){\n'+js+'\n'+bridge+'\nwindow.__SRBuild="'+build_id+'";\n}\n'+browser+'\n'+codec+"\nconst frame=decode('__SR_FRAME_PACKET__');try{"+guard+"return encode(SRBridge.tick(frame));}catch(e){return encode({kind:'ERROR',frame,error:{code:'BROWSER_GUARD',message:String(e.message||e)}});}\n}"
dispatch='function ExecuteScript() {\n'+browser+'\n'+codec+"\nconst f=decode('__SR_FRAME_PACKET__');const request=decode('__SR_REQUEST_PACKET__');if(request.transport==='public')throw Error('Public requests must be dispatched in the Windows runtime.');const response=SRBrowser.dispatch(request,f.runId,(f.objectKey||f.plan?.ops?.[f.cursor]?.key||'discovery')+':'+(f.trace?.[f.trace.length-1]?.nonce||f.workerId||'legacy'));return JSON.stringify({pending:response.status===102,responseB64:encode(response)});\n}"
write(runtime/'LibraryLookupEngine.js',engine)
write(runtime/'DispatchRequest.js',dispatch)
write(runtime/'windows.ps1',read('windows.ps1')+'\n'+read('public-api.ps1')+'\n'+read('public-bootstrap.ps1'))
for n in ['operation-selector.html','dashboard.html']:shutil.copyfile(src/n,runtime/n)
pins={n:sha(runtime/n) for n in ['LibraryLookupEngine.js','DispatchRequest.js','windows.ps1','operation-selector.html','dashboard.html']}
write(runtime/'SHA256SUMS.json',json.dumps(pins,indent=2)+'\n')
native=ROOT/'native-action-match'; bundled=native/'bundled-startup'; bounded=native/'bounded-transport'; pages=native/'pages'
# Builder input is the q9 native startup skeleton, with updated pin table and web-only bootstrap.
p=bundled/'source-WorkbookReader.txt';s=p.read_text()
if s.startswith('Display.SelectFileDialog.SelectFile'):
    s=s[s.index('SET RuntimeCheck TO'):];start=s.index('$InputPath=@');end=s.index('function Get-SRVerifiedFile',start);s=s[:start]+s[end:]
    start=s.index('function Invoke-SRSelectedBootstrap');end=s.index(' | ConvertTo-Json -Depth 10 -Compress',start)
    s=s[:start]+'Invoke-SRHybridBootstrap $script:SRSelectorPath'+s[end:]
for n,h in pins.items():s=re.sub(r"("+re.escape(n)+r"\\'=\\')[a-f0-9]{64}",lambda m:m[1]+h,s)
s=s.replace('v1.3.3-q9','v1.4.0-api1')
assert all(h in s for h in pins.values())
p.write_bytes(s.replace('\n','\r\n').encode('ascii'))
# Preserve established native action vocabulary and bounded transfer packaging.
for path in (bundled/'build_no_manual_runtime.py',bounded/'build_pages.py'):
    text=path.read_text().replace('v1.3.3-q9','v1.4.0-api1')
    path.write_text(text)
subprocess.run([sys.executable,str(bundled/'build_no_manual_runtime.py')],check=True)
subprocess.run([sys.executable,str(bounded/'build_pages.py')],check=True)
shutil.copyfile(bundled/'WorkbookReader.txt',pages/'WorkbookReader.txt')
for n in ['LibraryLookupEngine','DispatchRequest','ReportEngine']:shutil.copyfile(bounded/'pages'/f'{n}.txt',pages/f'{n}.txt')
main=(pages/'MAIN.txt').read_text()
old="WebAutomation.LaunchChrome.AttachToChromeByUrl TabUrl: $'''smartrecruiters.com''' AttachTimeout: 30 BrowserInstance=> Browser\nWebAutomation.GoToWebPage.GoToWebPage BrowserInstance: Browser Url: TargetURL WaitForPageToLoadTimeout: 60"
if old in main:
    main=main.replace(old,"IF Boot['apiOnly'] = True THEN\n    SET PlannerURL TO Boot['plannerUrl']\n    WebAutomation.LaunchChrome.AttachToChromeByUrl TabUrl: PlannerURL AttachTimeout: 30 BrowserInstance=> Browser\nELSE\n    "+old.replace('\n','\n    ')+"\nEND")
(pages/'MAIN.txt').write_bytes(main.replace('\n','\r\n').encode('ascii'))
print('q10 five pages', {p.name:p.stat().st_size for p in pages.glob('*.txt')})
