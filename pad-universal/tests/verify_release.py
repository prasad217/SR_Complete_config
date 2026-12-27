"""Read-only verification of actual delivered candidate ZIP, not tenant/PAD execution."""
from pathlib import Path
import hashlib,io,json,re,sys,zipfile
p=Path(sys.argv[1]);prefix='SR_Universal_Configuration_Automation/'
with zipfile.ZipFile(p) as z:
 assert z.testzip() is None
 names=z.namelist();assert len(names)==len(set(names))
 assert all(n.startswith(prefix) and '..' not in Path(n).parts for n in names)
 assert not any('/clipboard-compat/' in n or '/node_modules/' in n or n.endswith(('.har','.zip','.sqlite3','.pyc')) for n in names)
 m=json.loads(z.read(prefix+'SHA256SUMS.json'));assert set(names)=={prefix+n for n in m}|{prefix+'SHA256SUMS.json'}
 for n,h in m.items():assert hashlib.sha256(z.read(prefix+n)).hexdigest()==h,n
 s=json.loads(z.read(prefix+'results/validation-summary.json'));assert s['version']=='1.3.3' and len(s['modules'])==8 and len(s['writeEnabledModules'])==5
 assert s['javascriptAndDom']['tests']==s['javascriptAndDom']['pass'] and s['javascriptAndDom']['fail']==0
 assert s['nativePADPasteAndExecution']==s['nativeWindowsPowerShell51']==s['liveSmartRecruiters']=='NOT_RUN'
 assert len([n for n in names if n.endswith('.xlsx')])==14
 for folder in ['pad','pad-compact']:
  pages=[n for n in names if '/'+folder+'/' in n and n.endswith('.txt')];assert len(pages)==5
  if folder=='pad-compact':assert max(len(z.read(n)) for n in pages)<4096
 for n,h in json.loads(z.read(prefix+'runtime/SHA256SUMS.json')).items():assert hashlib.sha256(z.read(prefix+'runtime/'+n)).hexdigest()==h
 for n in names:
  if n.endswith('.xlsx'):
   with zipfile.ZipFile(io.BytesIO(z.read(n))) as b:assert b.testzip() is None
print(json.dumps({'package':p.name,'files':len(names),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'zipCRC':'PASS','allFileHashes':'PASS','runtimeHashes':'PASS','workbooks':14,'nativePAD':'NOT_RUN','liveTenant':'NOT_RUN'},indent=2))
