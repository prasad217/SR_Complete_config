import base64,io,json,threading,http.client,unittest,zipfile
from xml.sax.saxutils import escape
from question_import import preview,NS
from catalog import Problem
from server import Server

def xlsx(sheets,hidden=()):
 out=io.BytesIO();ns=NS[1:-1]
 with zipfile.ZipFile(out,'w') as z:
  z.writestr('xl/workbook.xml','<workbook xmlns="'+ns+'" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join('<sheet name="'+name+'" sheetId="'+str(i)+'" r:id="rId'+str(i)+'"'+(' state="hidden"' if name in hidden else '')+'/>' for i,(name,_) in enumerate(sheets,1))+'</sheets></workbook>')
  z.writestr('xl/_rels/workbook.xml.rels','<Relationships>'+''.join('<Relationship Id="rId'+str(i)+'" Target="worksheets/sheet'+str(i)+'.xml"/>' for i in range(1,len(sheets)+1))+'</Relationships>')
  for i,(_,rows) in enumerate(sheets,1):
   content=[]
   for rn,row in enumerate(rows,1):
    cells=''.join('<c r="'+chr(65+j)+str(rn)+'" t="inlineStr"><is><t>'+escape(str(v))+'</t></is></c>' for j,v in enumerate(row))
    content.append('<row r="'+str(rn)+'">'+cells+'</row>')
   z.writestr('xl/worksheets/sheet'+str(i)+'.xml','<worksheet xmlns="'+ns+'"><sheetData>'+''.join(content)+'</sheetData></worksheet>')
 return out.getvalue()
def payload(raw,kind='screening',name='fixture.xlsx'):return {'name':name,'data':base64.b64encode(raw).decode(),'kind':kind}
HEAD=['Question Name','Question Text','Question Type','Values (if applicable)','Input Size','Diversity Question?','Question Category']
class QuestionImportTests(unittest.TestCase):
 def test_existing_screening_template_and_external_answers(self):
  rows=[HEAD,['SYNTHETIC_Choice','Choose a module','Dropdown Single Select','','','','Custom']]
  raw=xlsx([('Screening Questions',rows),('Answer Values',[['Question Name','Answer Value','Answer Order'],['SYNTHETIC_Choice','Onboarding',2],['SYNTHETIC_Choice','Recruiting',1]])])
  r=preview(payload(raw));self.assertEqual(r['valid'],1);self.assertEqual(r['rows'][0]['question']['answers'],['Recruiting','Onboarding']);self.assertFalse(r['vendorWrites']);self.assertFalse(r['creationEnabled'])
 def test_job_specific_scope_blank_diversity_and_size(self):
  r=preview(payload(xlsx([('Job-specific Questions',[HEAD,['SYNTHETIC_Text','Describe experience','Free Text Large','','','','Custom']])]),'job_specific'))
  self.assertEqual(r['valid'],1);self.assertEqual(r['rows'][0]['question']['inputSize'],'large');self.assertFalse(r['rows'][0]['question']['diversity'])
 def test_mixed_scope_and_standard_sections(self):
  raw=xlsx([('Screening Questions',[HEAD,['Preconfigured Questions'],['Standard Name','Standard question','Yes/No'],['Custom Application Screening Questions'],['Custom Name','Custom question','Yes/No']]),('Job Specific',[HEAD,['Job Name','Job question','Yes/No']])])
  r=preview(payload(raw));self.assertEqual(r['total'],2);self.assertEqual(r['valid'],1);self.assertEqual(r['skippedStandard'],1);self.assertEqual(r['excludedOtherScope'],1)
 def test_hidden_sheet_not_read(self):
  raw=xlsx([('Hidden',[HEAD,['Hidden','Hidden question','Yes/No','','','','Custom']]),('Screening Questions',[HEAD,['Visible','Visible question','Yes/No','','','','Custom']])],hidden=['Hidden'])
  self.assertEqual(preview(payload(raw))['total'],1)
 def test_invalid_and_duplicate_rows_preserved(self):
  r=preview(payload(xlsx([('Screening Questions',[HEAD,['Same','First question','Text','','','','Custom'],['Same','Second question','Yes/No','','','','Custom']])])))
  self.assertEqual(r['total'],2);self.assertEqual(r['needsReview'],2);self.assertTrue(all(any('Duplicate title' in x for x in row['errors']) for row in r['rows']))
 def test_answer_conflicts_flagged(self):
  raw=xlsx([('Screening Questions',[HEAD,['Choice','Choose one','Single Select','A|B','','','Custom']]),('Answers',[['Question Name','Answer Value'],['Choice','A'],['Choice','C']])])
  self.assertIn('Inline and external answers conflict.',preview(payload(raw))['rows'][0]['errors'])
 def test_bad_diversity_and_formula_not_used(self):
  r=preview(payload(xlsx([('Job Specific',[HEAD,['Test','Question','Yes/No','','','Yes','Custom'],['Other','[FORMULA: replace with a literal value]','Yes/No','','','maybe','Custom']])]),'job_specific'))
  self.assertEqual(r['needsReview'],2);self.assertTrue(any('Diversity' in x for x in r['rows'][0]['errors']))
 def test_unknown_template_and_corrupt_zip(self):
  for raw in [b'not a zip',xlsx([('Instructions',[['Notes'],['No questions']])])]:
   with self.assertRaises(Problem):preview(payload(raw))
 def test_ambiguous_headers(self):
  r=preview(payload(xlsx([('Screening Questions',[HEAD+['Question Title'],['Title','Question','Yes/No','','','','Custom','Other']])])))
  self.assertEqual(r['needsReview'],1)
 def test_full_batch_keeps_rows_and_source_coordinates(self):
  raw=xlsx([('Screening Questions',[HEAD]+[['SYNTHETIC_'+str(i),'Question '+str(i),'Yes/No','','','','Custom'] for i in range(350)])])
  r=preview(payload(raw));self.assertEqual(r['total'],350);self.assertEqual(r['valid'],350);self.assertEqual(r['rows'][-1]['row'],351)
 def test_invalid_payload_types_are_validation_errors(self):
  for p in [{'name':[],'data':'x'},{'name':'test.xlsx','data':[]}]:
   with self.assertRaises(Problem):preview(p)
 def test_http_preview_and_creation_block(self):
  s=Server(('127.0.0.1',0),preview=True,read_only=True);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
  def request(path,data=None,headers=None):
   c=http.client.HTTPConnection('127.0.0.1',s.server_port);c.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data),headers or {});r=c.getresponse();result=(r.status,dict(r.getheaders()),json.loads(r.read()));c.close();return result
  try:
   _,h,b=request('/api/session');headers={'Cookie':h['Set-Cookie'].split(';')[0],'X-SR-CSRF':b['csrf'],'Content-Type':'application/json'}
   data=payload(xlsx([('Screening Questions',[HEAD,['A','Question','Yes/No','','','','Custom']])]))
   code,_,r=request('/api/questions/preview',data,headers);self.assertEqual(code,200);self.assertEqual(r['valid'],1)
   self.assertEqual(request('/api/questions/create',{'rows':r['rows']},headers)[0],403)
   headers['X-SR-CSRF']='wrong';self.assertEqual(request('/api/questions/preview',data,headers)[0],403)
  finally:s.shutdown();s.server_close();t.join()
