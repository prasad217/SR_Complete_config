"""Build the v1.3.3 correction candidate. Fail closed on current evidence; historical evidence is explicit."""
from pathlib import Path
import hashlib,json,re,sys,zipfile
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else root.parent/'outputs';out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((root/p).read_text(encoding='utf-8-sig'))
tap=(root/'results/all-node-tests-v133.tap').read_text()
counts={k:int(re.search(r'^# '+k+r' (\d+)$',tap,re.M).group(1)) for k in ['tests','pass','fail','skipped']}
assert counts['tests']==counts['pass'] and not counts['fail'] and not counts['skipped']
new=len(re.findall(r'^ok \d+ - DEF-009:',tap,re.M));assert new>=24
clipboard=(root/'results/clipboard-checks.txt').read_text()
checks=int(re.search(r'^Ran (\d+) tests',clipboard,re.M).group(1));assert checks==14 and re.search(r'^OK$',clipboard,re.M)
compact=read('results/compact-page-build.json')
assert max(compact['compactPageBytes'].values())<4096
for n,h in compact['runtimeHashes'].items():assert sha(root/'runtime'/n)==h
summary={'version':'1.3.3','baseCommit':'9104409dc84c212258647e9562d683688ceabda5','previousCandidate':'1.3.2','status':'EXTENSION_CANDIDATE','javascriptAndDom':counts,'orgCodeRegressionTests':new,'mixedLifecycle':read('results/sprint-mixed-reports.json'),'groupPlanningScale':read('results/sprint-planning-benchmarks.json'),'accessGroupCreateTests':len(re.findall(r'^ok \d+ - DEF-012:',tap,re.M)),'accessGroupUpdateTests':len(re.findall(r'^ok \d+ - DEF-013:',tap,re.M)),'communicationCreateTests':len(re.findall(r'^ok \d+ - DEF-014:',tap,re.M)),'targetedOrganizationSearchTests':len(re.findall(r'^ok \d+ - DEF-011:',tap,re.M)),'clipboardStaticTests':{'passed':checks,'nativeAcceptance':'NOT_RUN'},'excludedCurrentTests':{'worker-lock.test.cjs':'PowerShell executable unavailable on Linux; not counted as passing'},'powershell':'NOT_RUN (pwsh unavailable)','nativeWindowsPowerShell51':'NOT_RUN','nativePADPasteAndExecution':'NOT_RUN','liveSmartRecruiters':'NOT_RUN','compactPageBytes':compact['compactPageBytes'],'embeddedPageBytes':compact['embeddedPageBytes'],'embeddedStatic':read('results/pad-static-check.json'),'sampleWorkbook':read('results/sample-workbook-validation.json'),'modules':['screening_questions','job_specific_questions','question_sets','job_specific_sets','access_groups','offer_templates','application_fields','communication_templates'],'writeEnabledModules':['screening_questions','job_specific_questions','question_sets','access_groups','communication_templates'],'independentReadbackModules':['screening_questions','job_specific_questions','question_sets','access_groups','communication_templates'],'gatedModules':['job_specific_sets','offer_templates','application_fields'],'gatedOperations':['unrestricted Access Group writes','Communication Template update','non-generic and multilingual Communication Template creates'],'targetIdentity':'Confirmed exact full visible banner plus ID for non-test; legacy test fallback preserved','operationSelector':'Local HTML with validated settings JSON import in compact runtime','captureEvidence':'New Access Group POST, independent detail GET and restricted update PUT captured. Communication Template generic email POST 201 and independent list full content, locale and criteria observed.','limitations':'docs/V1_3_3_GROUP_AND_EMAIL.md'}
(root/'results/validation-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
selected=[root/n for n in ['README.md','package.json','Copy-PAD-Page.ps1','Install-LocalRuntime.ps1','00_PowerShellSmoke.txt']]
for folder in ['src','pad','pad-compact','runtime','native-editor','docs','tests','templates','historical-evidence']:
 selected.extend(p for p in (root/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith(('.pyc','.inspect.ndjson','.png')))
for name in ['all-node-tests-v133.tap','clipboard-checks.txt','compact-page-build.json','pad-static-check.json','sample-workbook-validation.json','sprint-mixed-reports.json','sprint-planning-benchmarks.json','validation-summary.json']:
 selected.append(root/'results'/name)
selected=sorted(set(selected));assert all(p.exists() for p in selected)
for p in selected:
 assert p.suffix.lower() not in ['.har','.zip','.sqlite3','.pyc'] and '.raw.' not in p.name,p
 if p.suffix.lower() in ['.js','.ps1','.txt','.html','.md','.json','.cjs','.mjs','.py','.tap']:
  text=p.read_text(encoding='utf-8-sig')
  assert not re.search(r'/Users/[A-Za-z0-9_. -]+/',text),p
  assert not re.search(r'(?i)(?:sk-[a-z0-9]{30,}|Bearer\s+[a-z0-9_\-.]{24,}|eyJ[a-zA-Z0-9_-]{20,}\.eyJ)',text),p
manifest={str(p.relative_to(root)):sha(p) for p in selected}
(root/'SHA256SUMS.json').write_text(json.dumps(manifest,indent=2)+'\n')
selected.append(root/'SHA256SUMS.json')
target=out/'SR_Universal_Configuration_Automation_v1.3.3_Candidate.zip'
prefix='SR_Universal_Configuration_Automation/'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in selected:z.write(p,prefix+str(p.relative_to(root)))
with zipfile.ZipFile(target) as z:
 assert z.testzip() is None
 assert all(hashlib.sha256(z.read(prefix+p)).hexdigest()==h for p,h in manifest.items())
print(json.dumps({'file':str(target),'sha256':sha(target),'bytes':target.stat().st_size,'files':len(selected),'version':summary['version'],'currentTests':counts,'orgCodeRegressions':new,'clipboardChecks':checks,'nativeAcceptance':'NOT_RUN'},indent=2))
