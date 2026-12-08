"""Offline Excel question reader. Never calls SmartRecruiters or executes formulas."""
import base64,binascii,csv,hashlib,io,json,posixpath,re,unicodedata,zipfile
from collections import Counter, defaultdict
from itertools import islice
from xml.etree import ElementTree as ET
from catalog import Problem
NS='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
REL='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
MAX_BYTES=5*1024*1024
MAX_WORKSHEET_ROWS=12000
MAX_CELL_SPAN=1_000_000
ALIASES={
 'id':['Question ID','Screening Question ID','Canonical Question ID','question_id'],
 'title':['Job-specific Question Name','Question Name','Screening Question Name','title','question title','question_title','library title','name'],
 'question':['Job-specific Question Text','Screening Question','Screening Question Text','question','question text','question_text','question body','text'],
 'type':['Field Type','type','question type','question_type'],
 'inputSize':['input size','input_size','size'],
 'selectionType':['selection type','selection_type','selection'],
 'answers':['Values (comma separated)','Comma separated values','Values','Values (if applicable)','answers','options','choices','answer options'],
 'diversity':['Diversity Question?','diversity','diversity question','is diversity'],
 'required':['required','mandatory'],
 'currency':['currency','currency code'],
 'scope':['scope','question scope'],
 'category':['Question Category'],
 'answer':['Answer Value','Dropdown Value','Answer Option','Option Label','Choice Value'],
 'answerOrder':['Answer Order','Option Order','Display Order','Sort Order'],
 'decision':['Decision','Knockout','Decision Question','Decision Rule'],
 'set':['Screening Question Set Name','question set','question_set','set name','set'],
}
def norm(x):return re.sub(r'[^a-z0-9]','',str(x).lower())
LOOKUP={norm(alias):key for key,aliases in ALIASES.items() for alias in aliases}
def xml(raw):
 if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():raise Problem('XML entities are not allowed.')
 return ET.fromstring(raw)
def string_parts(node):
 return ''.join(t.text or '' for t in (*node.findall(NS+'t'),*node.findall(NS+'r/'+NS+'t')))

def workbook(raw, hidden=None):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  infos=z.infolist()
  if len({i.filename for i in infos})!=len(infos):raise Problem('Workbook contains ambiguous repeated ZIP entries.')
  if len(infos)>1000 or sum(i.file_size for i in infos)>25*1024*1024:raise Problem('Workbook expands beyond the supported limit.',413)
  if any(i.flag_bits&1 for i in infos):raise Problem('Password-protected workbooks are not supported.')
  strings=[]
  if 'xl/sharedStrings.xml' in z.namelist():strings=[string_parts(n) for n in xml(z.read('xl/sharedStrings.xml')).findall(NS+'si')]
  rels={r.attrib['Id']:r.attrib.get('Target','') for r in xml(z.read('xl/_rels/workbook.xml.rels')) if r.attrib.get('TargetMode')!='External'}
  sheets=[]
  cell_span=0
  for s in xml(z.read('xl/workbook.xml')).findall(NS+'sheets/'+NS+'sheet'):
   if s.attrib.get('state') in ('hidden','veryHidden'):
    if hidden is not None:hidden.append(s.attrib['name'])
    continue
   target=rels.get(s.attrib.get(REL),'');path=posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/'+target)
   if not path.startswith('xl/worksheets/') or path not in z.namelist():continue
   rows=[]
   sheet_xml=xml(z.read(path))
   for num,row in enumerate(sheet_xml.iterfind(NS+'sheetData/'+NS+'row'),1):
    if num>MAX_WORKSHEET_ROWS:raise Problem('More than 12,000 worksheet rows.',413)
    cells={}
    for c in row.findall(NS+'c'):
     ref=c.attrib.get('r','');m=re.match(r'([A-Z]+)',ref)
     if not m:continue
     index=column_number(m[1])
     if not 0<=index<16384:raise Problem('Invalid Excel column reference.')
     if c.find(NS+'f') is not None:value='[FORMULA: replace with a literal value]'
     elif c.attrib.get('t')=='inlineStr':
      inline=c.find(NS+'is')
      value=string_parts(inline) if inline is not None else ''
     else:
      value=c.findtext(NS+'v','')
      if c.attrib.get('t')=='e':value='[FORMULA: replace Excel error with a literal value]'
      if c.attrib.get('t')=='s':value=strings[int(value)]
      elif c.attrib.get('t')=='b':value='Yes' if value=='1' else 'No'
     if value:cells[index]=value
    if cells:
     width=max(cells)+1
     cell_span+=width
     if cell_span>MAX_CELL_SPAN:raise Problem('Workbook cell span exceeds the supported memory limit.',413)
     rows.append((int(row.attrib.get('r',num)),[cells.get(i,'') for i in range(width)]))
   # A vertically merged key is an explicit source relationship. Horizontal merges
   # keep their original anchor to avoid duplicating a spanning section heading.
   by_row=dict(rows)
   for merge in sheet_xml.findall(NS+'mergeCells/'+NS+'mergeCell'):
    match=re.fullmatch(r'([A-Z]+)([0-9]+):\1([0-9]+)',merge.get('ref',''))
    if not match:continue
    column=column_number(match[1]);start,end=map(int,match.groups()[1:])
    anchor=by_row.get(start,[])
    if column>=len(anchor) or not anchor[column] or not 0<=end-start<=MAX_WORKSHEET_ROWS:continue
    for number in range(start+1,end+1):
     cells=by_row.get(number)
     if not cells:continue
     extension=max(0,column+1-len(cells))
     cell_span+=extension
     if cell_span>MAX_CELL_SPAN:raise Problem('Workbook cell span exceeds the supported memory limit.',413)
     cells.extend(['']*extension)
     if not cells[column]:cells[column]=anchor[column]
   sheets.append((s.attrib['name'],rows))
  return sheets

def column_number(letters):
 index=0
 for letter in letters:index=index*26+ord(letter)-64
 return index-1

def cell_address(index, row):
 letters=''
 index+=1
 while index:
  index,remainder=divmod(index-1,26)
  letters=chr(65+remainder)+letters
 return letters+str(row)

def title_key(value):
 return ' '.join(unicodedata.normalize('NFC',value).casefold().split())

def fingerprint(value):
 return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

SCOPES={'screening':'library','screeningquestions':'library','screeningquestionlibrary':'library','library':'library','jobspecific':'job_specific','jobspecificquestions':'job_specific','jobspecificquestionlibrary':'job_specific'}
TYPES={
 'text':('text',''), 'freetext':('text',''), 'textbox':('text',''),
 'textsmall':('text','small'), 'smalltext':('text','small'), 'freetextsmall':('text','small'),
 'textlarge':('text','large'), 'largetext':('text','large'), 'freetextlarge':('text','large'),
 'yesno':('radio',''), 'radio':('radio',''), 'radiobuttonyesno':('radio',''),
 'info':('info',''), 'information':('info',''), 'informationtext':('info',''), 'infotext':('info',''),
 'checkbox':('checkbox',''), 'currency':('currency',''),
 'select':('select',''), 'dropdown':('select',''), 'singleselect':('select','single'),
 'multiselect':('select','multiple'), 'multipleselect':('select','multiple'),
 'dropdownsingleselect':('select','single'), 'dropdownmultiselect':('select','multiple'),
 'dropdownmultipleselect':('select','multiple'), 'singlechoice':('select','single'), 'multiplechoice':('select','multiple'),
}
ISO_CURRENCY=frozenset(('AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BOV BRL BSD BTN BWP BYN BZD CAD CDF CHE CHF CHW CLF CLP CNY COP COU CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MXV MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD USN UYI UYU UYW UZS VED VES VND VUV WST XAF XCD XCG XOF XPF YER ZAR ZMW ZWG').split())

def literal(value):
 return value.replace('\r\n','\n').replace('\r','\n').strip()

def answer_list(value, comma_convention=False):
 value=literal(value)
 if not value:return [],'none'
 if value.startswith('['):
  parsed=json.loads(value)
  if not isinstance(parsed,list) or not all(isinstance(v,str) for v in parsed):
   raise ValueError('Answers must be a JSON array of strings.')
  return [literal(v) for v in parsed],'json'
 lines=value.splitlines()
 if len(lines)>1 and all(re.match(r'^\s*(?:[-*•]|\d+[.)])\s+',line) for line in lines):
  return [re.sub(r'^\s*(?:[-*•]|\d+[.)])\s+','',line).strip() for line in lines],'list'
 if len(lines)>1:return [line.strip() for line in lines if line.strip()],'newline'
 for delimiter,name in (('|','pipe'),(';','semicolon')):
  if delimiter in value:
   return [v.strip() for v in next(csv.reader([value],delimiter=delimiter,skipinitialspace=True,strict=True))],name
 if ',' in value:
  if re.fullmatch(r'(?:yes\s*,\s*no|no\s*,\s*yes)',value,re.I):
   return [v.strip() for v in value.split(',')],'binary_csv'
  if re.fullmatch(r'[^,]+,\s*(?:[A-Z]\.){2,4}', value):
   return [value],'place_label'
  parts=[v.strip() for v in next(csv.reader([value],skipinitialspace=True,strict=True))]
  if '"' in value or comma_convention:return parts,'csv'
  if len(parts)>=3 and all(re.fullmatch(r'[^\W\d_]\w*',v) for v in parts) and any(re.fullmatch('[A-Z]{3,8}',v) for v in parts):
   return parts,'structured_csv_tokens'
  raise ValueError('Ambiguous commas in answers. Use separate lines, a pipe, or quote CSV labels.')
 return [value],'single'

def flag(data, field, issues):
 value=norm(data.get(field,''))
 if value not in ('','yes','no','true','false','1','0'):
  issues.append((field.upper()+'_INVALID',field.title()+' must be Yes or No.'))
 return value in ('yes','true','1')

def normalized(data,scope,answers):
 issues=[]
 title=literal(data.get('title',''))
 question=literal(data.get('question',''))
 typ,implied=TYPES.get(norm(data.get('type','')),('',''))
 if not title:issues.append(('TITLE_REQUIRED','Question title is required.'))
 if len(title)>100 or '\n' in title:issues.append(('TITLE_INVALID','Title must be one line, at most 100 characters.'))
 if not question or len(question)>1440:issues.append(('QUESTION_TEXT_INVALID','Question text is required and must be at most 1440 characters.'))
 if not typ:issues.append(('TYPE_UNSUPPORTED','Unsupported or missing question type.'))
 size=norm(data.get('inputSize',''))
 size={'short':'small','long':'large'}.get(size,size)
 selection=norm(data.get('selectionType',''))
 selection={'multiselect':'multiple','multiplechoice':'multiple','multipleselect':'multiple','multi':'multiple','singleselect':'single','singlechoice':'single'}.get(selection,selection)
 if typ=='text':
  if implied and size and size!=implied:issues.append(('INPUT_SIZE_CONFLICT','Conflicting input size.'))
  size=implied or size
  if size not in ('small','large'):issues.append(('INPUT_SIZE_REQUIRED','Text questions need input size Small or Large.'))
 if typ=='select':
  if implied and selection and selection!=implied:issues.append(('SELECTION_CONFLICT','Conflicting selection type.'))
  selection=implied or selection
  if selection not in ('single','multiple'):issues.append(('SELECTION_REQUIRED','Select questions need Single or Multiple selection.'))
  if len(answers)<2:issues.append(('OPTIONS_REQUIRED','Select questions need at least two answer options.'))
  if any(not x or len(x)>300 or '\n' in x for x in answers):issues.append(('OPTION_INVALID','Each answer must be one line, at most 300 characters.'))
  if len({title_key(x) for x in answers})!=len(answers):issues.append(('DUPLICATE_OPTION','Duplicate answer options.'))
 if typ=='radio' and answers and ({title_key(x) for x in answers}!={'yes','no'} or len(answers)!=2):
  issues.append(('RADIO_OPTIONS_INVALID','Yes/No questions use the built-in Yes and No answers.'))
 diversity=flag(data,'diversity',issues)
 required=flag(data,'required',issues)
 if scope=='job_specific' and diversity:issues.append(('DIVERSITY_UNSUPPORTED','Diversity is unavailable for job-specific questions.'))
 currency=literal(data.get('currency','')).upper()
 if typ=='currency' and currency not in ISO_CURRENCY:issues.append(('CURRENCY_INVALID','Currency questions need a supported ISO currency code.'))
 if any('[FORMULA:' in str(v) for v in data.values()):issues.append(('FORMULA_VALUE','Replace formula cells with literal values; formulas are never evaluated.'))
 return {'title':title,'question':question,'type':typ,'inputSize':size if typ=='text' else '',
         'selectionType':selection if typ=='select' else '', 'answers':answers if typ=='select' else [],
         'diversity':diversity,'required':required,'currency':currency if typ=='currency' else '',
         'scope':scope,'category':data.get('category',''),'questionSet':data.get('set','')}, issues

def normalize(data,scope):
 """Compatibility wrapper for the original normalization helper."""
 try:answers,_=answer_list(data.get('answers',''))
 except (ValueError,csv.Error) as error:return normalized(data,scope,[])[0],[str(error)]
 question,issues=normalized(data,scope,answers)
 return question,[detail for _,detail in issues]

def infer_scope(sheet):
 name=norm(sheet)
 if 'jobspecific' in name:return 'job_specific'
 if 'screeningquestion' in name or 'questionlibrary' in name:return 'library'
 return None

def source_row(sheet,row,cells,columns,section,scope,duplicate,comma):
 raw={cell_address(i,row):str(value) for i,value in enumerate(cells)}
 fields={key:str(cells[i]) for i,key in enumerate(columns) if key and i<len(cells)}
 coordinates={key:cell_address(i,row) for i,key in enumerate(columns) if key and i<len(cells)}
 declared=literal(fields.get('scope',''))
 return {'sheet':sheet,'row':row,'rawCells':raw,'sourceValues':fields,'cells':coordinates,
         'section':section,'scope':SCOPES.get(norm(declared),scope),'declaredScope':declared,
         'duplicateColumns':duplicate,'commaConvention':comma}

def scan(sheets,default_scope):
 questions=[];answers=[];mappings=[];skipped=[];planning=[]
 for sheet,rows in sheets:
  columns=None;table_kind=None;section='';seen_table=False;previous_answer=None
  workbook_comma=any(re.search(r'(?:comma[- ]separated (?:values|answers|options)|(?:answers|options)\s+(?:are |can be )?separated by commas)',str(cell),re.I)
                     for _,cells in rows for cell in cells if len(str(cell))<200)
  implicit_scope=infer_scope(sheet)
  for rownum,cells in rows:
   candidate=[LOOKUP.get(norm(value),'') for value in cells]
   keys=set(candidate)
   detected=None
   if {'title','question','type'}<=keys:
    detected='questions'
    candidate=['answers' if key=='answer' else key for key in candidate]
   elif {'answer','answers'}&keys and {'title','id'}&keys and not {'question','type'}&keys:
    detected='answers'
    candidate=['answer' if key=='answers' else key for key in candidate]
   if not detected and ('set' in keys or any(part in norm(sheet) for part in ('assignment','filter','conditionallogic','questionsets','setquestions'))):
    if not seen_table or table_kind!='planning':planning.append({'sheet':sheet,'headerRow':rownum,'kind':'planning'})
    columns=None;table_kind='planning';seen_table=True;continue
   if detected:
    columns=candidate;table_kind=detected;seen_table=True;section='';previous_answer=None
    duplicates=[key for key,n in Counter(c for c in columns if c).items() if n>1]
    comma=workbook_comma or any(norm(value) in ('valuescommaseparated','commaseparatedvalues') or
              key=='answers' and 'comma' in value.casefold() for value,key in zip(cells,columns))
    mappings.append({'sheet':sheet,'headerRow':rownum,'kind':detected,'duplicateColumns':duplicates,
                     'columns':[{'source':x,'field':y or 'unmapped','cell':cell_address(i,rownum)}
                                for i,(x,y) in enumerate(zip(cells,columns))]})
    continue
   if columns is None:continue
   present=[str(value).strip() for value in cells if str(value).strip()]
   if not present:previous_answer=None;continue
   if previous_answer and rownum!=previous_answer['row']+1:previous_answer=None
   marker=norm(' '.join(present))
   if len(present)<=3 and marker in ('preconfiguredquestions','standardquestions','preconfiguredscreeningquestions'):
    section='Standard';previous_answer=None;continue
   if len(present)<=3 and marker in ('customapplicationscreeningquestions','customquestions','customscreeningquestions'):
    section='Custom';previous_answer=None;continue
   if len(present)==1 and any(word in marker for word in ('questionsets','questionassignments','questionfilters')):
    columns=None;table_kind='planning';planning.append({'sheet':sheet,'headerRow':rownum,'kind':'planning'});continue
   row=source_row(sheet,rownum,cells,columns,section,implicit_scope,duplicates,comma)
   source=row['sourceValues']
   if table_kind=='answers':
    if not any(literal(source.get(k,'')) for k in ('id','title','answer')):previous_answer=None;continue
    key={k:literal(source.get(k,'')) for k in ('id','title')}
    if not any(key.values()) and previous_answer is not None and (not row['scope'] or row['scope']==previous_answer['scope']):
     key=previous_answer['lookup'].copy()
     row['scope']=row['scope'] or previous_answer['scope']
     row['inheritedFrom']=previous_answer.get('inheritedFrom',previous_answer['row'])
    row['lookup']=key
    answers.append(row)
    previous_answer=row if any(key.values()) and literal(source.get('answer','')) else None
   elif any(literal(source.get(k,'')) for k in ('title','question','type')):
    row['scope']=row['scope'] or default_scope
    row['sourceIndex']=len(questions)
    questions.append(row)
  if not seen_table:skipped.append(sheet)
 return questions,answers,mappings,skipped,planning

def external_matches(questions,answers):
 by_id=defaultdict(list);by_title=defaultdict(list);matches=defaultdict(list);problems=defaultdict(list);diagnostics=[]
 for row in questions:
  source=row['sourceValues']
  if source.get('id','').strip():by_id[source['id'].strip()].append(row)
  if source.get('title','').strip():by_title[title_key(source['title'])].append(row)
 for row in answers:
  lookup=row['lookup']
  candidates=by_id[lookup['id']] if lookup['id'] else by_title[title_key(lookup['title'])]
  if row['scope']:candidates=[q for q in candidates if q['scope']==row['scope']]
  if len(candidates)==1 and not row['duplicateColumns'] and (not row['declaredScope'] or norm(row['declaredScope']) in SCOPES):
   matches[candidates[0]['sourceIndex']].append(row)
   continue
  code='EXTERNAL_AMBIGUOUS' if candidates else 'EXTERNAL_ORPHAN'
  detail='External answer does not identify one question in its scope.'
  diagnostics.append({'sheet':row['sheet'],'row':row['row'],'cell':row['cells'].get('answer'),'code':code,'detail':detail})
  for candidate in candidates:problems[candidate['sourceIndex']].append((code,detail))
 return matches,problems,diagnostics

def answer_resolution(row,external,issues):
 source=row['sourceValues']
 inline=[]
 inline_format='none'
 typ,_=TYPES.get(norm(source.get('type','')),('',''))
 raw=source.get('answers','')
 try:
  if typ in ('select','radio'):
   inline,inline_format=answer_list(raw,row['commaConvention'])
  elif raw:
   inline_format='contextual' if typ in ('currency','text') else 'not_applicable'
 except (ValueError,csv.Error) as error:
  detail=str(error) if str(error).startswith('Ambiguous') else 'Invalid answer list. Check quoting or the JSON array.'
  issues.append(('AMBIGUOUS_ANSWERS' if detail.startswith('Ambiguous') else 'ANSWER_LIST_INVALID',detail))
 ordered=external
 orders=[literal(a['sourceValues'].get('answerOrder','')) for a in external]
 if any(orders):
  if any(not re.fullmatch(r'[0-9]{1,9}',order) for order in orders):
   issues.append(('EXTERNAL_ORDER_INVALID','Invalid or incomplete external answer order.'))
  elif len({int(order) for order in orders})!=len(orders):
   issues.append(('EXTERNAL_ORDER_DUPLICATE','Duplicate external answer order.'))
  else:ordered=[a for _,a in sorted(zip(map(int,orders),external),key=lambda pair:pair[0])]
 values=[literal(a['sourceValues'].get('answer','')) for a in ordered]
 evidence=[{'sheet':a['sheet'],'row':a['row'],'cell':a['cells'].get('answer'),'raw':a['sourceValues'].get('answer',''),
            'order':a['sourceValues'].get('answerOrder',''),'matchedBy':'id' if a['lookup']['id'] else 'title',
            'inheritedFrom':a.get('inheritedFrom')} for a in ordered]
 if any(not value or '[FORMULA:' in value for value in values):
  issues.append(('EXTERNAL_ANSWER_INVALID','External answer cells must contain literal, nonempty values.'))
 if inline and external and inline!=values:issues.append(('ANSWER_SOURCE_CONFLICT','Inline and external answers conflict.'))
 status='hybrid' if inline and external else 'inline' if inline or inline_format=='contextual' else 'external' if external else 'none'
 resolution=('CONFLICT' if any(code=='ANSWER_SOURCE_CONFLICT' for code,_ in issues) else
             'AMBIGUOUS' if any(code in ('AMBIGUOUS_ANSWERS','EXTERNAL_AMBIGUOUS','EXTERNAL_ORDER_INVALID','EXTERNAL_ORDER_DUPLICATE') for code,_ in issues) else
             'RESOLVED_CONTEXTUAL' if inline_format=='contextual' else
             {'hybrid':'RESOLVED_BOTH_MATCH','inline':'RESOLVED_INLINE','external':'RESOLVED_EXTERNAL','none':'MISSING' if typ=='select' else 'NOT_APPLICABLE'}[status])
 return inline or values,{'source':status,'status':resolution,'inlineFormat':inline_format,'inlineCell':row['cells'].get('answers'),
                         'raw':raw,'external':evidence,'inlineAnswers':inline,'externalAnswers':values}

def resolve(row,external,extra_issues=(),correction=None):
 data={key:literal(value) for key,value in row['sourceValues'].items()}
 data['category']=data.get('category') or row['section'] or ('Custom' if row['scope']=='job_specific' else '')
 issues=list(extra_issues)
 if correction:data.update(correction)
 typ,_=TYPES.get(norm(data.get('type','')),('',''))
 contextual=data.get('answers','')
 if typ=='currency' and re.fullmatch('[A-Za-z]{3}',contextual):
  if data.get('currency') and data['currency'].upper()!=contextual.upper():
   issues.append(('CURRENCY_CONFLICT','Currency differs between the Currency and Values cells.'))
  data.setdefault('currency',contextual)
  data['currency']=data['currency'] or contextual
 if typ=='text' and norm(contextual) in ('small','large'):
  if data.get('inputSize') and norm(data['inputSize'])!=norm(contextual):
   issues.append(('INPUT_SIZE_CONFLICT','Input size differs between the Input Size and Values cells.'))
  data['inputSize']=data.get('inputSize') or contextual
 # A reviewed correction to the answer list explicitly resolves source conflicts.
 resolution_row={**row,'sourceValues':data}
 options,evidence=answer_resolution(resolution_row,[] if correction and 'answers' in correction else external,issues)
 question,validation=normalized(data,row['scope'],options)
 issues+=validation
 if row['declaredScope'] and norm(row['declaredScope']) not in SCOPES:issues.append(('SCOPE_UNKNOWN','Unknown question scope.'))
 if row['duplicateColumns']:issues.append(('HEADER_AMBIGUOUS','Ambiguous repeated columns: '+', '.join(row['duplicateColumns'])))
 category=norm(question['category'])
 if category not in ('standard','custom'):issues.append(('CATEGORY_UNKNOWN','Question Category must be Standard or Custom.'))
 status='SKIPPED_STANDARD' if category=='standard' else 'NEEDS_REVIEW' if issues else 'VALIDATED'
 return {**row,'question':question,'errors':[detail for _,detail in issues],
         'diagnostics':[{'code':code,'detail':detail} for code,detail in issues],
         'status':status,'resolution':{'status':status,'confidence':'high' if status!='NEEDS_REVIEW' else 'review',
                                      'reason':issues[0][0] if issues else 'NORMALIZED'},
         'answerProvenance':evidence,'fingerprint':fingerprint(question),'decision':data.get('decision',''),
         'corrections':correction or {}}

def recount(records):
 groups=defaultdict(list)
 for row in records:
  key=title_key(row['question']['title'])
  if key and row['status']!='SKIPPED_STANDARD':groups[row['scope'],key].append(row)
 for group in groups.values():
  if len(group)>1:
   for row in group:
    detail='Duplicate title in this workbook; resolve before creation.'
    row['errors'].append(detail)
    row['diagnostics'].append({'code':'DUPLICATE_WORKBOOK_TITLE','detail':detail})
    row.update(status='NEEDS_REVIEW',resolution={'status':'NEEDS_REVIEW','confidence':'review','reason':'DUPLICATE_WORKBOOK_TITLE'})
 totals=Counter(row['status'] for row in records)
 return {'total':len(records),'valid':totals['VALIDATED'],'needsReview':totals['NEEDS_REVIEW'],'skippedStandard':totals['SKIPPED_STANDARD']}

def read_source(payload):
 name=payload.get('name','')
 if not isinstance(name,str) or not isinstance(payload.get('data'),str):raise Problem('Upload a filename and base64 file content.')
 try:raw=base64.b64decode(payload['data'],validate=True)
 except (ValueError,binascii.Error):raise Problem('Invalid upload encoding.') from None
 if not raw or len(raw)>MAX_BYTES:raise Problem('Upload a nonempty workbook up to 5 MB.',413)
 hidden=[]
 try:
  if name.lower().endswith(('.xlsx','.xlsm')):sheets=workbook(raw,hidden)
  elif name.lower().endswith('.csv'):
   csv_reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
   csv_rows=list(enumerate(islice(csv_reader,MAX_WORKSHEET_ROWS+1),1))
   if len(csv_rows)>MAX_WORKSHEET_ROWS or sum(len(row) for _,row in csv_rows)>MAX_CELL_SPAN:
    raise Problem('CSV row or cell span exceeds the supported memory limit.',413)
   sheets=[('CSV',csv_rows)]
  else:raise Problem('Use .xlsx, .xlsm or UTF-8 .csv.')
 except (zipfile.BadZipFile,ET.ParseError,KeyError,ValueError,UnicodeDecodeError,RuntimeError,IndexError,csv.Error):raise Problem('Workbook is damaged or uses an unsupported Excel layout.') from None
 if len(sheets)+len(hidden)>50:raise Problem('At most 50 sheets are supported.')
 return raw,sheets,hidden

def preview(payload, *, source=None):
 name=payload.get('name','')
 kind=payload.get('kind','screening')
 if kind not in ('screening','library','job_specific','both'):raise Problem('Select screening, job-specific, or both scopes.')
 raw,sheets,hidden=source if source is not None else read_source(payload)
 selected=SCOPES.get(norm(kind))
 questions,answers,mappings,skipped,planning=scan(sheets,selected or 'library')
 if len(answers)>10000:raise Problem('At most 10,000 external answer rows are supported.',413)
 if not any(mapping['kind']=='questions' for mapping in mappings):
  raise Problem('No question table recognised. Expected Question Name/Question Title, Question Text and Question Type headers.',422,'UNRECOGNISED_TEMPLATE')
 if any(count>5000 for count in Counter(row['scope'] for row in questions).values()):
  raise Problem('At most 5,000 question rows are supported per scope.',413)
 external,link_problems,diagnostics=external_matches(questions,answers)
 rows=[]
 for row in questions:
  if kind!='both' and row['scope']!=selected:continue
  index=row['sourceIndex']
  issues=link_problems[index]
  if kind=='both' and not row['declaredScope'] and not infer_scope(row['sheet']):
   issues=[*issues,('SCOPE_UNRESOLVED','Choose a scope for questions on a sheet without an explicit scope.')]
  rows.append({**resolve(row,external[index],issues),'index':index})
 totals=recount(rows)
 sources=Counter(row['answerProvenance']['source'] for row in rows)
 layout='Hybrid' if sources['hybrid'] or sources['inline'] and sources['external'] else 'External values' if sources['external'] else 'Inline values' if sources['inline'] else 'Question definitions'
 return {'format':layout,'answerSources':dict(sources),'filename':name.rsplit('/',1)[-1].rsplit('\\',1)[-1],'sha256':hashlib.sha256(raw).hexdigest(),
         'kind':kind,**totals,'excludedOtherScope':len(questions)-len(rows),'hiddenSheets':hidden,
         'otherTables':sorted({table['sheet'] for table in planning}),'planningTables':planning,'skippedSheets':skipped,
         'mappings':mappings,'rows':rows,'diagnostics':diagnostics,'vendorWrites':False,'creationEnabled':False,
         'duplicateCheck':'Workbook only; existing SR questions have not been checked.','executionAuthorized':False,
         'message':'Preview only. No questions were created.'}

def revise(review,edits):
 rows=[]
 valid_indices={row['index'] for row in review['rows']}
 if not isinstance(edits,dict) or any(not key.isdecimal() or int(key) not in valid_indices or not isinstance(value,dict)
                                     for key,value in edits.items()):
  raise Problem('Corrections must identify a workbook row.')
 for old in review['rows']:
  correction={**old.get('corrections',{}),**edits.get(str(old['index']),{})}
  if any(key not in {'title','question','type','inputSize','selectionType','answers','diversity','currency','scope','category'}
         or not isinstance(value,str) or len(value)>20000 for key,value in correction.items()):
   raise Problem('Invalid question correction.')
  scope=old['scope']
  declared=old['declaredScope']
  if 'scope' in correction:
   scope=SCOPES.get(norm(correction['scope']))
   if not scope:raise Problem('Choose Library or Job-specific scope.')
   declared=correction['scope']
  provenance=old.get('originalAnswerProvenance',old['answerProvenance'])
  external=[{'sheet':entry['sheet'],'row':entry['row'],'cells':{'answer':entry['cell']},
             'sourceValues':{'answer':entry['raw'],'answerOrder':entry['order']},
             'lookup':{'id':entry['matchedBy']=='id'},'inheritedFrom':entry['inheritedFrom']}
            for entry in provenance['external']]
  existing=[(issue['code'],issue['detail']) for issue in old['diagnostics']
            if issue['code']=='EXTERNAL_AMBIGUOUS' and 'answers' not in correction
            or issue['code']=='SCOPE_UNRESOLVED' and 'scope' not in correction]
  resolved=resolve({**old,'scope':scope,'declaredScope':declared},external,existing,correction)
  rows.append({**resolved,'originalAnswerProvenance':provenance})
 return {**review,**recount(rows),'rows':rows,'answerSources':dict(Counter(row['answerProvenance']['source'] for row in rows))}
