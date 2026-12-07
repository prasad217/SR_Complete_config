"""Offline Excel question reader. Never calls SmartRecruiters or executes formulas."""
import base64,binascii,csv,hashlib,io,json,posixpath,re,zipfile
from collections import Counter
from xml.etree import ElementTree as ET
from catalog import Problem
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
MAX_BYTES=5*1024*1024
ALIASES={
 'title':['Question Name','Screening Question Name','title','question title','question_title','library title','name'],
 'question':['Screening Question','Screening Question Text','question','question text','question_text','question body','text'],
 'type':['Field Type','type','question type','question_type'],
 'inputSize':['input size','input_size','size'],
 'selectionType':['selection type','selection_type','selection'],
 'answers':['Values','Values (if applicable)','answers','options','choices','answer options'],
 'diversity':['Diversity Question?','diversity','diversity question','is diversity'],
 'required':['required','mandatory'],
 'currency':['currency','currency code'],
 'scope':['scope','question scope'],
 'category':['Question Category'],
 'answer':['Answer Value','Dropdown Value'],
 'answerOrder':['Answer Order'],
 'set':['Screening Question Set Name','question set','question_set','set name','set'],
}
def norm(x):return re.sub(r'[^a-z0-9]','',str(x).lower())
LOOKUP={norm(alias):key for key,aliases in ALIASES.items() for alias in aliases}
def xml(raw):
 if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():raise Problem('XML entities are not allowed.')
 return ET.fromstring(raw)
def workbook(raw):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  infos=z.infolist()
  if len({i.filename for i in infos})!=len(infos):raise Problem('Workbook contains ambiguous repeated ZIP entries.')
  if len(infos)>1000 or sum(i.file_size for i in infos)>25*1024*1024:raise Problem('Workbook expands beyond the supported limit.',413)
  if any(i.flag_bits&1 for i in infos):raise Problem('Password-protected workbooks are not supported.')
  if any(i.filename.lower().endswith('vbaproject.bin') for i in infos):raise Problem('Macros are not supported.')
  strings=[]
  if 'xl/sharedStrings.xml' in z.namelist():strings=[''.join(n.itertext()) for n in xml(z.read('xl/sharedStrings.xml')).findall(NS+'si')]
  rels={r.attrib['Id']:r.attrib.get('Target','') for r in xml(z.read('xl/_rels/workbook.xml.rels')) if r.attrib.get('TargetMode')!='External'}
  sheets=[]
  for s in xml(z.read('xl/workbook.xml')).findall(NS+'sheets/'+NS+'sheet'):
   if s.attrib.get('state') in ('hidden','veryHidden'):continue
   target=rels.get(s.attrib.get(REL),'');path=posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/'+target)
   if not path.startswith('xl/worksheets/') or path not in z.namelist():continue
   rows=[]
   for row in xml(z.read(path)).findall(NS+'sheetData/'+NS+'row'):
    if len(rows)>5000:raise Problem('More than 5,000 worksheet rows.',413)
    cells={}
    for c in row.findall(NS+'c'):
     ref=c.attrib.get('r','');m=re.match(r'([A-Z]+)',ref)
     if not m:continue
     index=0
     for a in m[1]:index=index*26+ord(a)-64
     if index>100:raise Problem('Question worksheets support up to 100 columns.')
     if c.find(NS+'f') is not None:value='[FORMULA: replace with a literal value]'
     elif c.attrib.get('t')=='inlineStr':value=''.join(t.text or '' for t in c.findall('.//'+NS+'t'))
     else:
      value=c.findtext(NS+'v','')
      if c.attrib.get('t')=='e':value='[FORMULA: replace Excel error with a literal value]'
      if c.attrib.get('t')=='s':value=strings[int(value)]
      elif c.attrib.get('t')=='b':value='Yes' if value=='1' else 'No'
     cells[index-1]=value
    if cells:rows.append((int(row.attrib.get('r',len(rows)+1)),[cells.get(i,'') for i in range(max(cells)+1)]))
   sheets.append((s.attrib['name'],rows))
  return sheets

def flag(value,field,errors):
 v=norm(value)
 if v not in ('','yes','no','true','false','1','0'):errors.append(field+' must be Yes or No.')
 return v in ('yes','true','1')
def normalize(data,scope):
 errors=[];title=data.get('title','').strip();question=data.get('question','').strip();t=norm(data.get('type',''))
 # Same canonical field names as the PAD engines; do not infer titles from prose.
 if not title:errors.append('Question title is required.')
 if len(title)>100 or '\n' in title:errors.append('Title must be one line, at most 100 characters.')
 if not question or len(question)>1440 or any(c in question for c in '<>;'):errors.append('Question text is required, at most 1440 characters, without < > or ;.')
 types={'text':'text','freetext':'text','textbox':'text','textsmall':'text','textlarge':'text','freetextsmall':'text','freetextlarge':'text','yesno':'radio','radio':'radio','radiobuttonyesno':'radio','info':'info','informationtext':'info','infotext':'info','checkbox':'checkbox','currency':'currency','select':'select','dropdown':'select','singleselect':'select','multiselect':'select','multipleselect':'select','dropdownsingleselect':'select','dropdownmultiselect':'select','dropdownmultipleselect':'select'}
 typ=types.get(t,'')
 if not typ:errors.append('Unsupported or missing question type.')
 size=norm(data.get('inputSize',''));implied='small' if t.endswith('small') else 'large' if t.endswith('large') else ''
 if implied and size and size!=implied:errors.append('Conflicting input size.')
 size=implied or size
 if typ=='text' and size not in ('small','large'):errors.append('Text questions need input size Small or Large.')
 selection=norm(data.get('selectionType',''));selection={'multiselect':'multiple','multipleselect':'multiple','singleselect':'single'}.get(selection,selection)
 implied='single' if 'single' in t else 'multiple' if 'multi' in t else ''
 if implied and selection and selection!=implied:errors.append('Conflicting selection type.')
 selection=implied or selection
 if typ=='select' and selection not in ('single','multiple'):errors.append('Select questions need Single or Multiple selection.')
 a=data.get('answers','').strip();answers=[x.strip() for x in re.split(r'\||\r?\n',a) if x.strip()]
 if a.startswith('['):
  try:
   parsed=json.loads(a)
   if not isinstance(parsed,list) or any(not isinstance(x,str) for x in parsed):raise ValueError()
   answers=[x.strip() for x in parsed]
  except (ValueError,TypeError):errors.append('Answers must be text separated by |, newlines, or a JSON string array.')
 if typ=='select':
  if len(answers)<2:errors.append('Select questions need at least two answer options.')
  if any(not x or len(x)>300 or '\n' in x for x in answers):errors.append('Each answer must be one line, at most 300 characters.')
  if len({norm(x) for x in answers})!=len(answers):errors.append('Duplicate answer options.')
 elif typ=='radio':
  if answers and {norm(x) for x in answers}!={'yes','no'}:errors.append('Yes/No questions cannot have other answers.')
  answers=[]
 elif answers:errors.append('Answer options apply only to select or Yes/No questions.')
 diversity=flag(data.get('diversity',''),'Diversity',errors);required=flag(data.get('required',''),'Required',errors)
 if scope=='job_specific' and diversity:errors.append('Diversity is unavailable for job-specific questions.')
 currency=data.get('currency','').strip().upper()
 if typ=='currency' and not re.fullmatch('[A-Z]{3}',currency):errors.append('Currency questions need a three-letter currency code.')
 if typ!='currency' and currency:errors.append('Currency is only valid on currency questions.')
 if any('[FORMULA:' in str(v) for v in data.values()):errors.append('Replace formula cells with literal values; formulas are never evaluated.')
 return {'title':title,'question':question,'type':typ,'inputSize':size if typ=='text' else '', 'selectionType':selection if typ=='select' else '', 'answers':answers,'diversity':diversity,'required':required,'currency':currency if typ=='currency' else '', 'scope':scope,'category':data.get('category',''),'questionSet':data.get('set','')},errors

def preview(payload):
 name=payload.get('name','');kind=payload.get('kind','screening')
 if not isinstance(name,str) or not isinstance(payload.get('data'),str):raise Problem('Upload a filename and base64 file content.')
 if kind not in ('screening','job_specific'):raise Problem('Select screening or job-specific questions.')
 try:raw=base64.b64decode(payload.get('data',''),validate=True)
 except (ValueError,binascii.Error):raise Problem('Invalid upload encoding.') from None
 if not raw or len(raw)>MAX_BYTES:raise Problem('Upload a nonempty workbook up to 5 MB.',413)
 try:
  if name.lower().endswith('.xlsx'):sheets=workbook(raw)
  elif name.lower().endswith('.csv'):sheets=[('CSV',list(enumerate(csv.reader(io.StringIO(raw.decode('utf-8-sig'))),1)))]
  else:raise Problem('Use .xlsx or UTF-8 .csv. Old .xls and macro workbooks are not supported.')
 except (zipfile.BadZipFile,ET.ParseError,KeyError,ValueError,UnicodeDecodeError,RuntimeError,IndexError):raise Problem('Workbook is damaged or uses an unsupported Excel layout.') from None
 if len(sheets)>50:raise Problem('At most 50 sheets are supported.')
 records=[];skipped=[];mappings=[];question_rows=[];answer_rows=[];excluded=0;other_tables=[]
 for sheet,rows in sheets:
  columns=None;table_kind=None;category='';seen_table=False
  sheet_scope='job_specific' if 'jobspecific' in norm(sheet) else 'screening' if 'screeningquestion' in norm(sheet) else None
  for rownum,cells in rows:
   candidate=[LOOKUP.get(norm(x),'') for x in cells]
   keys=set(candidate)
   detected='questions' if {'title','question','type'}<=keys else 'answers' if {'title','answer'}<=keys else None
   # Existing set, assignment and filter tables must never become question rows.
   if 'set' in keys and not {'question','type'}<=keys:columns=None;table_kind='other';seen_table=True;other_tables.append(sheet);continue
   if detected:
    columns=candidate;table_kind=detected;seen_table=True
    duplicated=[x for x,n in Counter(c for c in columns if c).items() if n>1]
    mappings.append({'sheet':sheet,'headerRow':rownum,'kind':detected,'duplicateColumns':duplicated,'columns':[{'source':x,'field':y or 'unmapped'} for x,y in zip(cells,columns)]});continue
   if columns is None:continue
   if not any(str(x).strip() for x in cells):continue
   section=norm(' '.join(str(x) for x in cells))
   if sum(bool(str(x).strip()) for x in cells)<=3:
    if 'preconfiguredquestions' in section:category='Standard';continue
    if 'customapplicationscreeningquestions' in section:category='Custom';continue
   data={key:str(cells[i]).strip() for i,key in enumerate(columns) if key and i<len(cells)}
   if table_kind=='answers':
    if data.get('title') or data.get('answer'):answer_rows.append((sheet,rownum,data))
    continue
   if not any(data.get(k) for k in ('title','question','type')):continue
   declared=data.get('scope','');scope={'screening':'screening','library':'screening','jobspecific':'job_specific'}.get(norm(declared),sheet_scope or kind)
   if scope!=kind:excluded+=1;continue
   data['category']=data.get('category') or category or ('Custom' if scope=='job_specific' else '')
   question_rows.append((sheet,rownum,scope,data,duplicated))
  if not seen_table:skipped.append(sheet)
 if len(answer_rows)>10000:raise Problem('At most 10,000 external answer rows are supported.',413)
 if not mappings:raise Problem('No question table recognised. Expected Question Name/Question Title, Question Text and Question Type headers from the existing automation workbook.',422,'UNRECOGNISED_TEMPLATE')
 if len(question_rows)>5000:raise Problem('At most 5,000 question rows are supported per scope.',413)
 answer_map={}
 for sheet,rownum,data in answer_rows:answer_map.setdefault(data.get('title',''),[]).append((sheet,rownum,data))
 for sheet,rownum,scope,data,duplicated in question_rows:
  merge_errors=[];external=answer_map.get(data.get('title',''),[]) if scope=='screening' else []
  if external:
   orders=[a[2].get('answerOrder','') for a in external]
   if any(orders):
    if any(not re.fullmatch('[0-9]+',o) for o in orders):merge_errors.append('Invalid or incomplete external answer order.')
    else:
     if len(set(orders))!=len(orders):merge_errors.append('Duplicate external answer order.')
     external=sorted(external,key=lambda a:int(a[2]['answerOrder']))
   answers=[a[2].get('answer','').strip() for a in external]
   inline=[a.strip() for a in re.split(r'\||\r?\n',data.get('answers','')) if a.strip()]
   if inline and inline!=answers:merge_errors.append('Inline and external answers conflict.')
   if not inline:data['answers']='\n'.join(answers)
  q,errors=normalize(data,scope);errors+=merge_errors
  declared=data.get('scope','')
  if declared and norm(declared) not in ('screening','library','jobspecific'):errors.append('Unknown question scope.')
  if duplicated:errors.append('Ambiguous repeated columns: '+', '.join(duplicated))
  category=norm(q['category'])
  if category not in ('standard','custom'):errors.append('Question Category is missing or unknown; classify as Standard or Custom.')
  status='SKIPPED_STANDARD' if category=='standard' else 'NEEDS_REVIEW' if errors else 'VALIDATED'
  records.append({'index':len(records),'sheet':sheet,'row':rownum,'question':q,'errors':errors,'status':status,'sourceValues':data})
 groups={}
 for r in records:
  key=norm(r['question']['title'])
  if key and r['status']!='SKIPPED_STANDARD':groups.setdefault(key,[]).append(r)
 for group in groups.values():
  if len(group)>1:
   for r in group:r['errors'].append('Duplicate title in this workbook; resolve before creation.');r['status']='NEEDS_REVIEW'
 return {'filename':name.rsplit('/',1)[-1].rsplit('\\',1)[-1],'sha256':hashlib.sha256(raw).hexdigest(),'kind':kind,'total':len(records),'valid':sum(r['status']=='VALIDATED' for r in records),'needsReview':sum(r['status']=='NEEDS_REVIEW' for r in records),'skippedStandard':sum(r['status']=='SKIPPED_STANDARD' for r in records),'excludedOtherScope':excluded,'otherTables':sorted(set(other_tables)),'skippedSheets':skipped,'mappings':mappings,'rows':records,'vendorWrites':False,'creationEnabled':False,'duplicateCheck':'Workbook only; existing SR questions have not been checked.','executionAuthorized':False,'message':'Preview only. No questions were created. Live creation requires a verified creation adapter and separate authorization.'}
