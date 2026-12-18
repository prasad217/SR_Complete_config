"""Package the final sprint from an explicit privacy allowlist; dev tool only."""
from pathlib import Path
import hashlib,json,re,sys,zipfile,shutil
root=Path(__file__).resolve().parents[1];out=Path(sys.argv[1]) if len(sys.argv)>1 else root.parent/'outputs';out.mkdir(parents=True,exist_ok=True)
def read(p):return json.loads((root/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
tap=(root/'results/all-node-tests.tap').read_text();counts={k:int(re.search(r'^# '+k+r' (\d+)$',tap,re.M).group(1)) for k in ['tests','pass','fail','skipped']};assert counts['tests']==counts['pass'] and counts['fail']==counts['skipped']==0
ps=read('results/powershell-tests.json');docs=read('results/sprint-document-tests.json');assert read('results/usability-powershell.json')['failed']==0;report=read('results/functional-report-tests.json');assert all(x['failed']==0 for x in [ps,docs,report])
embedded=read('results/embedded-syntax.json');assert embedded['sourceEquivalence']=='PASS' and len(embedded['scripts'])==6 and all(x['status']=='PASS' for x in embedded['scripts'])
proofUsability=read('results/usability-before-after.json');assert proofUsability['before']['fail']==8 and proofUsability['after']['pass']==8 and proofUsability['after']['fail']==0;assert proofUsability['currentCoreSha256']==sha(root/'src/universal.js');
static=read('results/pad-static-check.json');assert len(static['subflows'])==5
bench=read('results/benchmarks.json');assert bench['version']=='1.2.1' and len(bench['measurements'])==4
for n,h in bench['sourceHashes'].items():assert sha(root/'src'/n)==h,('Source changed after benchmark',n)
assert sorted(x['configurationAndAssignmentRows'] for x in bench['measurements'])==[300,1000,3000,10000]
assert all(x['objects']==x['independentlyVerified']==x['writeRequests'] for x in bench['measurements'])
proof={f'DEF-{i:03d}':re.findall(r'^ok \d+ - (DEF-'+f'{i:03d}'+r'.*)$',tap,re.M) for i in range(1,8)};assert all(proof.values())
assert all(x['status']=='PASS' for x in read('results/workbook-lifecycle.json')['results'])
summary={'version':'1.2.1','modules':['screening_questions','job_specific_questions','question_sets','job_specific_sets','access_groups','offer_templates'],'writeEnabledModules':['screening_questions','job_specific_questions','question_sets'],'gatedModules':['job_specific_sets','access_groups','offer_templates'],'javascriptAndDom':counts,'powershell':{'passed':ps['passed'],'failed':0,'runtime':ps['runtime']},'usabilityPowerShell':{'passed':read('results/usability-powershell.json')['passed'],'failed':0},'usabilityBeforeAfter':proofUsability,'clipboardLiteralChecks':{'passed':7,'failed':0,'nativeAcceptance':'NOT_RUN'},'documentAndNewModulePowerShell':{'passed':docs['passed'],'failed':0},'functionalReportPowerShell':{'passed':report['passed'],'failed':0},'defectRegressions':proof,'embeddedScriptSyntaxChecks':6,'embeddedSourceEquivalence':'PASS','padStatic':static,'workbookTemplates':13,'newSavedWorkbookChecks':9,'previousSavedWorkbookChecks':30,'workbookLifecycleFixtures':6,'workbenchLocalCheckout':read('results/workbench-tests.json'),'nativeWindowsPowerShell51':'NOT_RUN','nativePADPasteAndExecution':'NOT_RUN','liveSmartRecruiters':'NOT_RUN','limitations':'docs/CAPABILITIES.md','benchmarks':'Persistent synthetic HTTP write execution only. No vendor/native PAD throughput claim.'}
(root/'results/validation-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
runtime=[root/'src'/n for n in ['universal.js','browser-adapter.js','runtime-bridge.js','windows.ps1','dashboard.html','read-only-diagnostics.js']]+list((root/'pad').glob('*.txt'))
(root/'results/final-source-hashes.json').write_text(json.dumps({str(p.relative_to(root)):sha(p) for p in runtime},indent=2)+'\n')
selected=[root/'README.md',root/'package.json',root/'Copy-PAD-Page.ps1']
for folder in ['src','pad','docs','tests','templates']:
 selected.extend(p for p in (root/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith(('.inspect.ndjson','.png')))
for name in ['all-node-tests.tap','powershell-tests.json','powershell-workbooks.json','workbook-checks.json','workbook-lifecycle.json','verification-corrections-proof.json','functional-report-tests.json','independent-review-matrix.json','embedded-syntax.json','pad-static-check.json','validation-summary.json','final-source-hashes.json','benchmarks.json','sprint-planning-benchmarks.json','sprint-document-tests.json','workbench-tests.json','command-resolution.json','sprint-workbook-checks.json','sprint-mixed-reports.json','usability-powershell.json','pad-literal-tests.json','usability-before-after.json']:
 selected.append(root/'results'/name)
selected.extend(p for p in (root/'example-run').glob('*') if p.is_file())
selected=sorted(set(selected));assert all(p.exists() for p in selected)
for p in selected:
 assert p.suffix.lower() not in ['.har','.zip','.sqlite3','.pyc'] and '.raw.' not in p.name and 'credential' not in p.name.lower(),p
 if p.suffix.lower() in ['.js','.ps1','.txt','.html','.md','.json','.cjs','.mjs','.py']:
  text=p.read_text(encoding='utf-8-sig');assert not re.search(r'/Users/[A-Za-z0-9_. -]+/',text),p
  assert not re.search(r'(?i)(?:sk-[a-z0-9]{30,}|Bearer\s+[a-z0-9_\-.]{24,}|eyJ[a-zA-Z0-9_-]{20,}\.eyJ)',text),p
manifest={str(p.relative_to(root)):sha(p) for p in selected};(root/'SHA256SUMS.json').write_text(json.dumps(manifest,indent=2)+'\n');selected.append(root/'SHA256SUMS.json')
target=out/'SR_Universal_Configuration_Automation_v1.2.1.zip'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for p in selected:z.write(p,'SR_Universal_Configuration_Automation/'+str(p.relative_to(root)))
with zipfile.ZipFile(target) as z:
 assert z.testzip() is None
 for p,h in manifest.items():assert hashlib.sha256(z.read('SR_Universal_Configuration_Automation/'+p)).hexdigest()==h
result={'package':target.name,'sha256':sha(target),'files':len(selected),'bytes':target.stat().st_size,'zipCrc':'PASS','manifestVerification':'PASS','validation':summary}
(out/(target.name+'.sha256')).write_text(result['sha256']+'  '+target.name+'\n');(out/'DELIVERY_STATUS_v1.2.1.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='validation'},indent=2))
