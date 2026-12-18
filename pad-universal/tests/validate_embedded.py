"""Decode generated PAD literals and syntax-check exactly what is embedded."""
from pathlib import Path
import re,json,subprocess,sys
from pad_text import literals
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
ps_exe=sys.argv[2]
entries=[]
source=lambda name:(root/'src'/name).read_text()
for file in (root/'pad').glob('*.txt'):
    text=file.read_text(encoding='utf-8-sig')
    scripts=[]
    for start,end,decoded in literals(text):
        prefix=text[:start].split('\n')[-1].strip()
        if prefix in ['Scripting.RunPowershellScript Script:','WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript:']:scripts.append((prefix.strip(),decoded))
    for i,(action,code) in enumerate(scripts):
        for name in ['FrameB64','TickB64','RequestB64','ResponseB64']: code=code.replace('%'+name+'%','e30=')
        if action.startswith('Scripting'):assert code.startswith(source('windows.ps1')+'\n'),file
        elif file.stem=='LibraryLookupEngine':
            for name in ['universal.js','runtime-bridge.js','browser-adapter.js']:assert source(name) in code,(file,name)
        else:assert source('browser-adapter.js') in code,file
        if file.stem=='ReportEngine':assert __import__('base64').b64encode(source('dashboard.html').encode()).decode() in code
        extension='ps1' if action.startswith('Scripting') else 'js'
        target=out/(file.stem+'-'+str(i)+'.'+extension);target.write_text(code)
        if extension=='js':cmd=['node','--check',str(target)]
        else:
            # Parameterized script path avoids shell quoting of user paths.
            checker=out/'parse.ps1';checker.write_text("param([string]$File)\n$e=$null;$t=$null;[void][Management.Automation.Language.Parser]::ParseFile($File,[ref]$t,[ref]$e);if($e.Count){$e|Format-List;exit 1}")
            cmd=[ps_exe,'-NoLogo','-NoProfile','-File',str(checker),str(target)]
        result=subprocess.run(cmd,capture_output=True,text=True)
        entries.append(dict(subflow=file.stem,kind=extension,status='PASS' if result.returncode==0 else 'FAIL',diagnostic=(result.stdout+result.stderr).strip()))
        if result.returncode:raise RuntimeError(entries[-1])
(root/'results/embedded-syntax.json').write_text(json.dumps({'scripts':entries,'sourceEquivalence':'PASS','nativePADPaste':'NOT_RUN'},indent=2))
print(json.dumps(entries))
