"""Independently check the delivery ZIP without executing its contents."""
from pathlib import Path
import hashlib,io,json,re,sys,zipfile,xml.etree.ElementTree as ET
p=Path(sys.argv[1]);prefix='SR_Universal_Configuration_Automation/'
with zipfile.ZipFile(p) as z:
 assert z.testzip() is None
 names=z.namelist();assert len(set(names))==len(names)
 assert all(n.startswith(prefix) and '..' not in Path(n).parts for n in names)
 assert not any('/archive/' in n or '/node_modules/' in n or n.endswith(('.har','.zip','.sqlite3','.pyc')) or '.raw.' in n for n in names)
 m=json.loads(z.read(prefix+'SHA256SUMS.json'));assert set(names)=={prefix+n for n in m}|{prefix+'SHA256SUMS.json'}
 for n,h in m.items():assert hashlib.sha256(z.read(prefix+n)).hexdigest()==h,n
 s=json.loads(z.read(prefix+'results/validation-summary.json'));assert s['version']=='1.2.0' and len(s['modules'])==6 and len(s['writeEnabledModules'])==3
 assert s['javascriptAndDom']['fail']==0 and s['powershell']['failed']==0
 assert s['nativePADPasteAndExecution']==s['nativeWindowsPowerShell51']==s['liveSmartRecruiters']=='NOT_RUN'
 assert len([n for n in names if n.endswith('.xlsx')])==13
 assert len([n for n in names if '/pad/' in n and n.endswith('.txt')])==5
 for n,h in json.loads(z.read(prefix+'results/final-source-hashes.json')).items():assert hashlib.sha256(z.read(prefix+n)).hexdigest()==h
 for n,h in json.loads(z.read(prefix+'results/benchmarks.json'))['sourceHashes'].items():assert hashlib.sha256(z.read(prefix+'src/'+n)).hexdigest()==h
 for n in names:
  if n.endswith('.xlsx'):
   with zipfile.ZipFile(io.BytesIO(z.read(n))) as b:
    assert b.testzip() is None
    if n.endswith('Stress_10000.xlsx'):
     count=sum(sum(int(row.attrib['r'])>=6 for row in ET.fromstring(b.read(part)).findall('.//{*}sheetData/{*}row')) for part in b.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$',part));assert count==10000
 result={'package':p.name,'files':len(names),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'zipCrc':'PASS','allFileHashes':'PASS','runtimeBenchmarkHashes':'PASS','workbooks':13,'stressWorkbookRows':10000,'nativePAD':'NOT_RUN','liveTenant':'NOT_RUN'}
print(json.dumps(result,indent=2))
