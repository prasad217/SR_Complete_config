"""Read final XLSX source cells independently, and run the real JS parser. No Excel/PAD execution."""
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as E
import json,subprocess,sys,re
root=Path(__file__).resolve().parents[1]; file=root/'templates/SR_Universal_Sample_Workbook.xlsx'
ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
with ZipFile(file) as z:
    assert z.testzip() is None
    wb=E.fromstring(z.read('xl/workbook.xml'));rels=E.fromstring(z.read('xl/_rels/workbook.xml.rels'))
    targets={x.attrib['Id']:x.attrib['Target'] for x in rels}
    shared=[]
    if 'xl/sharedStrings.xml' in z.namelist():shared=[''.join(t.text or '' for t in si.findall('.//m:t',ns)) for si in E.fromstring(z.read('xl/sharedStrings.xml')).findall('m:si',ns)]
    sheets=[]
    for s in wb.findall('m:sheets/m:sheet',ns):
        target=targets[s.attrib['{'+ns['r']+'}id']];p=target.lstrip('/') if target.startswith('/') else 'xl/'+target
        x=E.fromstring(z.read(p));rows=[]
        for row in x.findall('m:sheetData/m:row',ns):
            cells={}
            for c in row.findall('m:c',ns):
                v=c.find('m:v',ns);t=c.attrib.get('t');assert c.find('m:f',ns) is None
                if t=='inlineStr': val=''.join(n.text or '' for n in c.findall('.//m:t',ns))
                elif v is not None and v.text is not None:val=shared[int(v.text)] if t=='s' else v.text
                else:continue
                if val!='':cells[re.match('[A-Z]+',c.attrib['r']).group()]={'value':val,'raw':val,'type':t}
            if cells:rows.append({'r':int(row.attrib['r']),'cells':cells})
        sheets.append({'name':s.attrib['name'],'state':s.attrib.get('state','visible'),'rows':rows})
    assert [s['name'] for s in sheets]==['Instructions','Application Fields','Communication Templates','Access Groups']
check="""const U=require('./src/universal.js'),fs=require('fs'),a=require('node:assert/strict');const m=U.parseWorkbook(JSON.parse(fs.readFileSync(0,'utf8')));a.equal(m.objects.length,10);a.equal(m.issues.length,0);a(m.objects.every(o=>!o.invalid));const group=m.objects.filter(o=>o.module==='access_groups');a.equal(group[0].data['org:Company [Code]'],'0001');a.equal(group[1].data['org:Company [Code]'],'0002');a.equal(m.objects.filter(o=>o.module==='communication_templates')[0].normalized.variants.length,2);console.log(JSON.stringify({sourceValidation:'PASS',configurationObjects:m.objects.length,modules:Object.fromEntries([...new Set(m.objects.map(o=>o.module))].map(k=>[k,m.objects.filter(o=>o.module===k).length])),leadingZeroPreservation:'PASS',actualExcelPadReader:'NOT_RUN'}));"""
r=subprocess.run(['node','-e',check],cwd=root,input=json.dumps({'path':file.name,'sheets':sheets}),text=True,capture_output=True,check=True);print(r.stdout.strip())
