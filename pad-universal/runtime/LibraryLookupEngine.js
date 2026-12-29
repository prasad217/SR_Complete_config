function ExecuteScript() {
if(!window.SRUniversal||window.SRUniversal.VERSION!=="1.3.3"||!window.SRBridge||window.__SRBuild!=="10f7e4c07ec6054233d8cacfaae2ce348bd6a7525896beb090e6d61209045ea0"){
/* SR Universal runtime. No external runtime dependencies. Also loaded by the offline harness. */
(function (root) {
'use strict';
const VERSION='1.3.3';
const MODULES=['screening_questions','job_specific_questions','question_sets','job_specific_sets','access_groups','offer_templates','application_fields','communication_templates'];
const GATED=['job_specific_sets','offer_templates','application_fields'];
class Review extends Error { constructor(code,message,details={}){super(message);this.code=code;Object.assign(this,details);} }
const check=(ok,code,message,details)=>{if(!ok)throw new Review(code,message,details);};
const raw=v=>v==null?'':String(v);
const token=v=>raw(v).normalize('NFKC').toLowerCase().replace(/[\s\u00a0\u200b_\p{P}\p{S}]+/gu,'');
const key=v=>raw(v).normalize('NFKC').replace(/[\s\u00a0]+/gu,' ').trim().toLowerCase();
const clone=v=>JSON.parse(JSON.stringify(v));
const stable=v=>JSON.stringify(sort(v));
function sort(v){if(Array.isArray(v))return v.map(sort);if(v&&typeof v==='object')return Object.fromEntries(Object.keys(v).sort().map(k=>[k,sort(v[k])]));return v;}
function hash(v){let a=2166136261,b=5381;for(const c of stable(v)){a=Math.imul(a^c.charCodeAt(0),16777619);b=Math.imul(b,33)^c.charCodeAt(0);}return (a>>>0).toString(16).padStart(8,'0')+(b>>>0).toString(16).padStart(8,'0');}
const TYPES={
 info:['info','information text','info text','informational text','information statement'],
 'text:small':['free text small','small text','text small'],
 'text:large':['free text large','large text','text large'],
 radio:['radio','radio button yes/no','yes/no','radio button'],
 'select:single':['single select','single selection','dropdown single select','drop down single selection'],
 'select:multiple':['multi select','multiple select','multiple selection','dropdown multi select','dropdown multiple select','drop down multiple selection'],
 checkbox:['checkbox','check box'],currency:['currency']
};
const TYPE_ALIASES=Object.fromEntries(Object.entries(TYPES).flatMap(([k,vs])=>vs.map(v=>[token(v),k])));
const CURRENCIES={inr:'INR',indianrupee:'INR',indianrupees:'INR','₹':'INR',usd:'USD',usdollar:'USD',usdollars:'USD',eur:'EUR',euro:'EUR','€':'EUR',gbp:'GBP',britishpound:'GBP','£':'GBP'};
function currency(v,supported){
 const text=raw(v).trim();let c=CURRENCIES[text]||CURRENCIES[token(text)];
 if(!c&&/^[a-z]{3}$/i.test(text))c=text.toUpperCase();
 check(c,'CURRENCY_REVIEW','Specify an unambiguous currency code; "$" and blank values are not resolved.');
 if(supported)check(supported.includes(c),'CURRENCY_UNSUPPORTED','Currency '+c+' is not in the current tenant dictionary.');return c;
}
function boolean(v,field='boolean',optional=false){if(v===true||v===false)return v;const t=token(v),positive=['yes','true'],negative=['no','false'];if(field==='required'){positive.push('required','mandatory');negative.push('optional');}if(field==='active'){positive.push('active');negative.push('inactive');}if(positive.includes(t))return true;if(negative.includes(t))return false;if(optional&&!t)return null;throw new Review('BOOLEAN_REVIEW','Invalid '+field+' value '+JSON.stringify(v)+'. Use Yes/No or True/False'+(field==='active'?' (Active/Inactive also supported).':field==='required'?' (Required/Mandatory/Optional also supported).':'.'));}
function questionType(v,size,selection){
 const text=raw(v).trim(),t=token(text);let c=TYPE_ALIASES[t],cur=null;
 const m=text.match(/^currency\s*\(([^)]+)\)$/i);
 if(m){c='currency';cur=currency(m[1]);}
 if(!c&&(CURRENCIES[text]||CURRENCIES[t])){cur=currency(text);c='currency';}
 if(['text','freetext','textbox'].includes(t)){check(['small','large'].includes(token(size)),'INPUT_SIZE_REVIEW','Free Text requires Small or Large.');c='text:'+token(size);}
 if(['dropdown','select'].includes(t)){const s=token(selection);check(['single','singlechoice','multiple','multi','multiplechoice'].includes(s),'SELECTION_REVIEW','Dropdown requires Single or Multiple selection.');c='select:'+(['single','singlechoice'].includes(s)?'single':'multiple');}
 check(c,'QUESTION_TYPE_REVIEW','Unknown question type '+JSON.stringify(v));const [type,variant]=c.split(':');
 if(type==='text'&&raw(size).trim())check(token(size)===variant,'CONFLICTING_INPUT_SIZE','Question type and Input Size disagree.');
 if(type==='select'&&raw(selection).trim())check((['multi','multiple','multiplechoice'].includes(token(selection))?'multiple':token(selection))===variant,'CONFLICTING_SELECTION','Question type and Selection Type disagree.');
 if(type!=='text')check(!raw(size).trim(),'UNSUPPORTED_INPUT_SIZE','Input Size is only applicable to Free Text.');
 if(type!=='select')check(!raw(selection).trim(),'UNSUPPORTED_SELECTION','Selection Type is only applicable to Dropdown.');
 return {type,inputSize:type==='text'?variant:null,selection:type==='select'?variant:null,currency:cur};
}
function delimiterValue(v){if(!raw(v).trim())return null;const x=raw(v).trim(),m={comma:',',semicolon:';',pipe:'|',newline:'\n',csv:','};const d=m[token(x)]||x;check([',',';','|','\n'].includes(d),'ANSWER_DELIMITER','Use comma, semicolon, pipe or newline as the explicit delimiter.');return d;}
function answers(v,delimiter){const d=delimiterValue(delimiter);if(Array.isArray(v))return validateAnswers(v,true);const text=raw(v).replace(/\r\n?/g,'\n');if(!text.trim())return [];
 if(/^\s*\[/.test(text)){let a;try{a=JSON.parse(text);}catch(_){throw new Review('ANSWER_JSON','Invalid JSON answer array.');}check(Array.isArray(a)&&a.every(x=>typeof x==='string'),'ANSWER_JSON','Answers must be a JSON array of strings.');return validateAnswers(a,true);}
 if(d)return validateAnswers(csv(text,d),true);
 const counts={';':0,'|':0,',':0};let quoted=false;for(let i=0;i<text.length;i++){if(text[i]==='"'){if(quoted&&text[i+1]==='"')i++;else quoted=!quoted;}else if(!quoted&&Object.hasOwn(counts,text[i]))counts[text[i]]++;}
 if(text.includes('\n')&&!/^\s*"/.test(text)){let p=text.split('\n').filter(x=>x.trim());if(p.length>1&&p.every(x=>/^\s*(?:\d+[.)]|[-•*])\s+/.test(x)))p=p.map(x=>x.replace(/^\s*(?:\d+[.)]|[-•*])\s+/,''));return validateAnswers(p);}
 check(!(counts[';']&&counts['|']),'AMBIGUOUS_ANSWERS','Mixed semicolon and pipe separators need an explicit delimiter.');
 if(counts[';'])return validateAnswers(csv(text,';'),true);if(counts['|'])return validateAnswers(csv(text,'|'),true);
 if(counts[',']){if(/^\s*"/.test(text))return validateAnswers(csv(text,','),true);if(/^[^,]+,\s*[A-Z](?:\.[A-Z])+\.\s*$/.test(text))return [text];throw new Review('AMBIGUOUS_ANSWERS','Comma-separated answers need CSV quotes or an explicit delimiter.');}
 return validateAnswers([text],true);
}
function csv(text,d){const a=[];let value='',quoted=false,wasQuoted=false,closed=false;const push=()=>{a.push(wasQuoted?value:value.trim());value='';wasQuoted=false;closed=false;};for(let i=0;i<text.length;i++){const c=text[i];if(quoted){if(c==='"'){if(text[i+1]==='"'){value+='"';i++;}else{quoted=false;closed=true;}}else value+=c;}else if(c===d)push();else if(c==='"'){check(!value.trim()&&!closed,'ANSWER_QUOTES','A quote occurs inside an unquoted answer.');value='';quoted=true;wasQuoted=true;}else if(closed)check(/\s/.test(c),'ANSWER_QUOTES','Unexpected content after a closing quote.');else value+=c;}check(!quoted,'ANSWER_QUOTES','Unclosed quoted answer.');push();return a;}
function validateAnswers(a,preserve=false){check(a.every(x=>typeof x==='string'),'ANSWER_TYPE','Answer values must be strings.');const out=preserve?a.slice():a.map(x=>x.trim());check(out.every(x=>x.trim()),'EMPTY_ANSWER','Remove empty answer options.');check(new Set(out.map(key)).size===out.length,'DUPLICATE_ANSWERS','Answer options are duplicated.');return out;}
const HEADER_GROUPS={title:['question name','question title','screening question name','technical name'],question:['question','question text','screening question','screening question text'],type:['question type','field type'],scope:['scope','question scope'],diversity:['diversity','diversity question?'],combined:['diversity scope'],category:['question category','category'],values:['values','values if applicable','answer options','options'],answer:['answer value','dropdown value'],answerOrder:['answer order'],size:['input size','text size'],selection:['selection type'],currency:['currency','currency code'],delimiter:['answer delimiter'],setName:['set name','question set name','screening question set name'],jobAdType:['job ad type'],pictures:['allow pictures'],active:['active','status'],required:['required','mandatory'],visibility:['visibility','which user can see it?'],branch:['branching question','create question branch'],logic:['parentchild logic','parent child logic'],parent:['parent question name'],trigger:['trigger answer'],child:['child question name'],knockout:['knock out','knockout'],reason:['rejection reason'],email:['rejection email template name'],delay:['rejection delay'],};
const HEADERS=Object.fromEntries(Object.entries(HEADER_GROUPS).flatMap(([k,vs])=>vs.map(v=>[token(v),k])));
Object.assign(HEADERS,{accessgroupname:'groupName',groupname:'groupName',description:'description',offertemplatename:'templateName',templatename:'templateName',documentpath:'documentPath',filepath:'documentPath',dateformat:'dateFormat',language:'language',availability:'availability',mergefields:'mergeFields',offertokens:'mergeFields',jobspecificquestionsetname:'setName'});
Object.assign(HEADERS,{rejectionreasonid:'reasonId',rejectionemailsubject:'emailSubject',rejectionemailcontent:'emailContent'});
Object.assign(HEADERS,{questionposition:'position',assignmentposition:'position',position:'position',recordid:'recordId',questionid:'recordId',ruleaction:'ruleAction',decision:'decision',notes:'notes',comments:'comments',region:'region'});
Object.assign(HEADERS,{applicationfieldname:'fieldName',fieldname:'fieldName',fieldkind:'fieldKind',applicationfieldkind:'fieldKind',standardfieldid:'standardFieldId',sapsfcandidateprofileapplicationfieldequivalent:'sourceField',candidateprofile:'candidateProfile',offerform:'offerForm',offerapprovalform:'offerForm',newhireform:'newHireForm',candidateprofilerequired:'candidateRequired',offerformrequired:'offerRequired',newhireformrequired:'newHireRequired',reapproval:'reapproval',fieldvalidationtype:'validationType',validationpattern:'validationPattern',valuesdropdownonly:'values',offertemplate:'offerTemplate',orgfields:'sourceOrgFields',otherorgfields:'otherOrgFields',applytoallorgfields:'allOrgFields',communicationtemplatename:'communicationName',templatetype:'templateType',communicationtype:'templateType',emailsubject:'subject',emailbody:'body',emailcontent:'body',bodyformat:'bodyFormat',locale:'locale',defaultlanguage:'defaultLanguage'});
const INFORMATIONAL=new Set(['decision','notes','comments','region']);
function disposition(record,implemented,preserved=[]){record.dispositions={};for(const [field,value] of Object.entries(record.data)){const supplied=raw(value).trim()!=='';record.dispositions[field]={raw:value,source:record.cells?.[field]?.cell||null,status:!supplied?'preserved_unspecified':INFORMATIONAL.has(field)?'ignored_established_informational_policy':preserved.includes(field)?'preserved':implemented.includes(field)||field.startsWith('org:')?'implemented':'review_required'};check(!supplied||record.dispositions[field].status!=='review_required','UNHANDLED_CONFIGURATION_FIELD','Configuration field '+field+' has no implemented disposition.');}}
function combinedScope(d,sheetHint,policy){if(!raw(d.combined).trim())return;let parts=raw(d.combined).split(/[|;\r\n]+/).map(x=>x.trim()).filter(Boolean);let s=parts.map(scope).filter(Boolean),b=parts.filter(x=>['yes','no','true','false'].includes(token(x)));if(parts.length===1&&sheetHint&&b.length===1)s=[sheetHint];check(s.length===1&&b.length===1&&parts.length<=2,'COMBINED_SCOPE_REVIEW','Combined Diversity Scope must explicitly contain one Yes/No and one recognized scope, or a Boolean with an established worksheet scope.');check(!raw(d.scope).trim()||scope(d.scope)===s[0],'CONFLICTING_SCOPE','Combined and separate Scope disagree.');check(!raw(d.diversity).trim()||boolean(d.diversity,'diversity')===boolean(b[0],'diversity'),'CONFLICTING_DIVERSITY','Combined and separate Diversity disagree.');d.scope=s[0];d.diversity=b[0];}
function diversityValue(d,cell,policy){if(raw(d.diversity).trim())return boolean(d.diversity,'diversity');if(policy.diversityBlankNo===true)return false;if(policy.diversityColorPolicy==='BLACK_BLANK_NO'){check(cell?.fillInfo?.effectiveKnown!==false,'DIVERSITY_CONDITIONAL_FORMAT','Effective conditional fill is unknown; Diversity needs explicit Yes/No.');check(cell?.fillInfo?.rgb==='000000','DIVERSITY_COLOR_REVIEW','Blank Diversity is not proven black by the selected workbook policy.');return false;}return boolean(d.diversity,'diversity');}
function scope(v){const t=token(v);if(['library','screening','screeningquestions','orgspecific'].includes(t))return 'library';if(['jobspecific','jobspecificquestions','jssq'].includes(t))return 'job_specific';return null;}
function sheetScope(name){if(token(name).includes('jobspecific'))return 'job_specific';if(/screeningquestions|screeningquestionlibrary/.test(token(name)))return 'library';return null;}
function parseWorkbook(book,policy={}){
 const model={version:VERSION,objects:[],issues:[],sheets:[],normalizations:[],source:book.path||'',fingerprint:book.fingerprint||hash(book)};
 const questionRows=[],answerRows=[],setGroups=new Map(),communicationGroups=new Map();
 const issue=(code,message,source)=>model.issues.push({code,message,source});
 for(const sheet of book.sheets){
  if(sheet.name==='Instructions'){model.sheets.push({name:sheet.name,status:'IGNORED_INSTRUCTIONS'});continue;}
  if(sheet.state&&sheet.state!=='visible'){model.sheets.push({name:sheet.name,status:'IGNORED_HIDDEN'});continue;}
  model.sheets.push({name:sheet.name,status:'READ'});let map=null,kind=null,table=0,sectionCategory='',previousHeader=null;
  const rowMap=new Map(sheet.rows.map(r=>[Number(r.r),r]));
  const merges=(sheet.merges||[]).map(m=>typeof m==='string'?range(m):m);
  const valueAt=(row,col)=>{let c=row.cells[col];if(c&&raw(c.value)!=='')return c;const n=colNumber(col);const m=merges.find(m=>row.r>=m.r1&&row.r<=m.r2&&n>=m.c1&&n<=m.c2);if(m){const top=rowMap.get(m.r1);const anchor=top&&top.cells[colName(m.c1)];if(anchor)return {...anchor,inheritedFrom:colName(m.c1)+m.r1};}return c||{value:'',raw:''};};
  for(const row of sheet.rows){
   const candidate={},dupes=[],headings={};const identify=h=>{if(/^org\s*field\s*:/i.test(h))return 'org:'+h.replace(/^org\s*field\s*:\s*/i,'').replace(/^<+|>+$/g,'').trim();return HEADERS[token(h)];};
   const columns=new Set([...Object.keys(row.cells),...Object.keys(previousHeader?.cells||{})]);for(const col of columns){const h=raw(valueAt(row,col).value).trim(),above=previousHeader?raw(valueAt(previousHeader,col).value).trim():'';let k=identify(h);if(!k&&above)k=identify(above+' '+h);headings[col]=h||above;
    if(k){if(candidate[k])dupes.push(k);else candidate[k]=col;}
   }
   let next=candidate.fieldName&&candidate.type?'application':(candidate.communicationName||candidate.templateName)&&candidate.templateType&&candidate.subject&&candidate.body?'communication':candidate.groupName?'groups':candidate.templateName&&candidate.documentPath?'templates':candidate.setName&&candidate.title?'sets':candidate.title&&candidate.question&&candidate.type?'questions':candidate.title&&candidate.answer?'answers':null;
   if(next==='groups'){for(const [k,col] of Object.entries(candidate)){if(!['groupName','description','otherOrgFields','decision','notes','comments'].includes(k)&&!k.startsWith('org:')){delete candidate[k];candidate['org:'+headings[col]]=col;}}}
   if(next){map=candidate;kind=next;table++;if(dupes.length){issue('DUPLICATE_HEADER','Duplicate recognized headings: '+dupes.join(', '),{sheet:sheet.name,row:row.r});model.issues.at(-1).kind=next;map=null;}else for(const [col,h] of Object.entries(headings))if(h&&!Object.values(map).includes(col))map[(next==='groups'?'org:':'unmapped:')+h]=col;previousHeader=null;continue;}
   if(!map){previousHeader=row;continue;}
   const filled=Object.values(row.cells).map(c=>raw(c.value)).filter(v=>v.trim());if(filled.length<=3){const s=token(filled.join(' '));if(s.includes('preconfiguredquestions')){sectionCategory='Standard';continue;}if(s.includes('customapplicationscreeningquestions')){sectionCategory='Custom';continue;}}
   const data={},cells={},source={sheet:sheet.name,row:row.r,table};let invalid=false;
   for(const [k,col] of Object.entries(map)){const c=valueAt(row,col);data[k]=c.value;cells[k]={cell:col+row.r,raw:c.raw===undefined?c.value:c.raw,inheritedFrom:c.inheritedFrom||null,style:c.style,fill:c.fill,fillInfo:c.fillInfo,dateValue:c.dateValue,numberFormat:c.numberFormat};if(c.formula||c.type==='e'){invalid=true;issue('FORMULA_OR_ERROR_FIELD','Review formula/error at '+col+row.r+'; use reviewed literal values.',source);}if(c.precisionRisk||c.dateValue&&!INFORMATIONAL.has(k)){invalid=true;issue('IDENTIFIER_PRECISION','Numeric precision, date formatting or leading zeros are uncertain at '+col+row.r,source);}}
   for(const [col,c] of Object.entries(row.cells))if(!Object.values(map).includes(col)&&raw(c.value).trim())data['unmapped:column '+col]=c.value;
   if(!Object.values(data).some(v=>raw(v).trim()))continue;
   if(kind==='sets'&&map.title&&valueAt(row,map.title).strike===true){issue('STRUCK_ASSIGNMENT_SKIPPED','Excluded fully struck question assignment.',source);continue;}
   if(row.hidden&&!policy.includeHiddenRows){issue('HIDDEN_ROW_POLICY','Hidden/filtered data row requires an explicit import policy.',source);invalid=true;}
   const record={data,cells,source,invalid,sheetScope:sheetScope(sheet.name)};
   if(kind==='application'){const o={...record,module:'application_fields',name:raw(data.fieldName)};try{normalizeApplication(o);}catch(e){o.invalid=true;o.validation={code:e.code||'VALIDATION',message:e.message};issue(o.validation.code,o.validation.message,source);}model.objects.push(o);}
   if(kind==='communication'){const name=raw(data.communicationName||data.templateName);const id=sheet.name+'|'+table+'|'+key(name);let o=communicationGroups.get(id);if(!o){o={...record,module:'communication_templates',name,variants:[],invalid:false};communicationGroups.set(id,o);model.objects.push(o);}o.invalid=o.invalid||record.invalid;o.variants.push(record);}
   if(kind==='groups'||kind==='templates'){const o={...record,module:kind==='groups'?'access_groups':'offer_templates',name:raw(data[kind==='groups'?'groupName':'templateName'])};try{disposition(o,kind==='groups'?['groupName','description','otherOrgFields']:['templateName','documentPath','language','availability','mergeFields','dateFormat']);check(o.name.trim(),'MISSING_NAME','Configuration name is required.');if(kind==='groups'){check(raw(data.description).trim(),'GROUP_DESCRIPTION','An explicit Access Group description is required.');check(Object.keys(data).some(k=>k.startsWith('org:')),'GROUP_CRITERIA','Supply organization criterion columns; blanks never mean All.');}else{check(raw(data.documentPath).trim(),'DOCUMENT_REQUIRED','Supply the offer template document path.');o.document=(book.documents||[]).find(x=>x.requestedPath===raw(data.documentPath));check(o.document?.status==='VALID','DOCUMENT_REVIEW',o.document?.reason||'Document has not passed local file validation.');check(o.name.length<=400,'OFFER_TEMPLATE_NAME_LIMIT','SAP Academy limits offer template names to 400 characters.');o.mergeFields=raw(data.mergeFields).trim()?answers(data.mergeFields):[];if(Array.isArray(o.document.mergeTokens))check(o.mergeFields.every(t=>o.document.mergeTokens.includes(t)),'MERGE_TOKEN_MISSING','Requested merge fields are missing from the selected document. Tenant token existence still requires independent validation.');}}catch(e){o.invalid=true;o.validation={code:e.code||'VALIDATION',message:e.message};issue(o.validation.code,o.validation.message,source);}model.objects.push(o);}
   if(kind==='questions'&&record.sheetScope==='library'&&!invalid&&(!raw(data.scope).trim()||scope(data.scope)==='library')&&!valueAt(row,map.title).strike&&!valueAt(row,map.question).strike&&raw(data.title).trim()&&raw(data.question).trim()){
    (model.questionDirectory??=[]).push({name:raw(data.title).trim(),text:raw(data.question),source});
   }
   if(kind==='questions'){record.data.category=record.data.category||sectionCategory;questionRows.push(record);}
   if(kind==='answers')answerRows.push(record);
   if(kind==='sets'){
    if(!raw(data.setName).trim()){issue('SET_GROUP_REVIEW','Question assignment has no set name or valid merged-cell inheritance.',source);continue;}
    const id=sheet.name+'|'+table+'|'+raw(data.setName);let set=setGroups.get(id);
    if(!set){set={module:sheetScope(sheet.name)==='job_specific'||scope(data.scope)==='job_specific'?'job_specific_sets':'question_sets',name:raw(data.setName),data:clone(data),source,cells,assignments:[],invalid:false};setGroups.set(id,set);model.objects.push(set);}
    for(const k of Object.keys(data).filter(k=>k.startsWith('org:')||['jobAdType','pictures','active'].includes(k))){if(raw(data[k]).trim()&&raw(set.data[k]).trim()&&key(data[k])!==key(set.data[k])){set.invalid=true;issue('SET_ROW_CONFLICT','Repeated set-level values disagree for '+k,source);}else if(raw(data[k]).trim())set.data[k]=data[k];}
    set.invalid=set.invalid||invalid;if(raw(data.title).trim())set.assignments.push(record);
   }
  }
  if(table===0&&sheet.rows.some(r=>Object.values(r.cells).some(c=>raw(c.value).trim())))issue('UNRECOGNIZED_WORKSHEET','No supported table header was found. Review worksheet information; no records were inferred.',{sheet:sheet.name});
 }
 const answerIndex=new Map();for(const a of answerRows){if(raw(a.data.scope).trim()&&!scope(a.data.scope)||scope(a.data.scope)&&a.sheetScope&&scope(a.data.scope)!==a.sheetScope){a.invalid=true;a.scopeInvalid=true;issue('INVALID_ANSWER_SCOPE','External answer scope is invalid or conflicts with its worksheet.',a.source);}const s=scope(a.data.scope)||a.sheetScope||'';const k=s+'|'+raw(a.data.title);if(!answerIndex.has(k))answerIndex.set(k,[]);answerIndex.get(k).push(a);}
 const scopesByTitle=new Map();for(const r of questionRows){let s;try{const d=clone(r.data);combinedScope(d,r.sheetScope,policy);s=scope(d.scope)||r.sheetScope;}catch(_){s=null;}const k=raw(r.data.title);if(!scopesByTitle.has(k))scopesByTitle.set(k,new Set());scopesByTitle.get(k).add(s);}
 const usedAnswers=new Set();
 for(const r of questionRows){
  const d=r.data,q={...r,module:'screening_questions',name:raw(d.title)};
  try{
   disposition(q,['title','question','type','diversity','combined','category','values','size','selection','currency','delimiter','scope']);combinedScope(d,r.sheetScope,policy);
   const explicit=raw(d.scope).trim()?scope(d.scope):null;check(!raw(d.scope).trim()||explicit,'INVALID_SCOPE','Unknown explicit Scope.');check(!explicit||!r.sheetScope||explicit===r.sheetScope,'CONFLICTING_SCOPE','Scope column conflicts with worksheet scope.');q.scope=explicit||r.sheetScope;check(q.scope,'INVALID_SCOPE','Add an explicit Scope column or an established scope worksheet name.');q.module=q.scope==='library'?'screening_questions':'job_specific_questions';
   check(q.name.trim()&&raw(d.question).trim(),'INCOMPLETE_QUESTION','Question technical name and text are required.');
   check(['standard','custom'].includes(token(d.category)),'CATEGORY_REVIEW','Specify Standard or Custom in Question Category.');q.standard=token(d.category)==='standard';
   const t=questionType(d.type,d.size,d.selection);Object.assign(q,t);q.text=raw(d.question);check(q.standard||!/[<>;]/.test(q.text),'QUESTION_TEXT_CHARACTER','SAP Academy disallows <, > and semicolon in custom question text. Content was preserved for review.');
   if(q.scope==='library')q.diversity=diversityValue(d,r.cells.diversity,policy);
   else {check(!raw(d.diversity).trim()||boolean(d.diversity)===false,'JSSQ_DIVERSITY_UNSUPPORTED','Job-Specific Questions do not expose Diversity.');q.diversity=false;}
   check(!answerRows.some(a=>a.scopeInvalid&&raw(a.data.title)===q.name),'INVALID_ANSWER_SCOPE','Related external answers have invalid Scope.');let a=answers(d.values,d.delimiter),ext=answerIndex.get(q.scope+'|'+q.name)||[];
   const unscoped=answerIndex.get('|'+q.name)||[];if(unscoped.length){check(scopesByTitle.get(q.name).size===1,'ANSWER_SCOPE_REVIEW','External answers collide across question scopes. Add Scope.');ext=ext.concat(unscoped);}
   if(ext.length){for(const x of ext)disposition(x,['title','scope','answer','answerOrder']);check(ext.every(x=>!x.invalid),'ANSWER_SOURCE_INVALID','An external answer row contains an invalid value.');const ordered=ext.some(x=>raw(x.data.answerOrder).trim());if(ordered){check(ext.every(x=>/^\d+$/.test(raw(x.data.answerOrder))),'ANSWER_ORDER','Provide a numeric order on every external answer row.');ext.sort((a,b)=>Number(a.data.answerOrder)-Number(b.data.answerOrder));check(new Set(ext.map(x=>raw(x.data.answerOrder))).size===ext.length,'ANSWER_ORDER','Duplicate external answer order.');}const values=validateAnswers(ext.map(x=>raw(x.data.answer)),true);check(!a.length||stable(a)===stable(values),'ANSWER_CONFLICT','Inline and external answer values or ordering disagree.');a=values;ext.forEach(x=>usedAnswers.add(x));q.answerSources=ext.map(x=>x.source);}
   check(q.type==='select'||!raw(d.delimiter).trim(),'UNSUPPORTED_DELIMITER','An answer delimiter is not applicable to this question type.');q.answers=a;if(q.type==='select')check(a.length>=2,'MISSING_ANSWER_OPTIONS','Dropdown needs at least two ordered options after external answer resolution.');
   if(q.type==='currency'){check(!ext.length,'UNSUPPORTED_ANSWERS','Currency cannot consume external answer-option rows.');const codes=[q.currency,raw(d.currency).trim()?currency(d.currency):null,raw(d.values).trim()?currency(d.values):null].filter(Boolean);check(codes.length,'CURRENCY_REVIEW','Supply a supported currency code.');check(new Set(codes).size===1,'CURRENCY_CONFLICT','Question type, Currency and Values columns specify conflicting currencies.');q.currency=codes[0];q.answers=[];if(raw(d.values).trim())q.dispositions.values.status='implemented_currency_code';}
   else {check(!raw(d.currency).trim(),'UNSUPPORTED_CURRENCY','Currency is supplied for a non-currency question.');if(q.type==='radio'){check(!a.length||stable(a.map(token))===stable(['yes','no']),'UNSUPPORTED_ANSWERS','Yes/No questions support only the fixed ordered answers Yes; No.');q.fixedAnswers=['Yes','No'];q.answers=[];if(a.length)q.dispositions.values.status='implemented_fixed_yes_no_policy';}else if(q.type==='checkbox'){check(!a.length||stable(a)===stable(['Confirmed']),'UNSUPPORTED_ANSWERS','Checkbox supports only the verified fixed Confirmed option.');q.fixedAnswers=['Confirmed'];q.answers=[];}else if(q.type!=='select')check(!a.length,'UNSUPPORTED_ANSWERS','Answer options are not applicable to '+q.type+'.');}
   check(q.name.length<=100&&q.text.length<=1440&&q.answers.every(a=>a.length<=300),'FIELD_LENGTH','A field exceeds the historical editor boundary; review tenant limits. Content has not been truncated.');
   model.normalizations.push({source:r.source,raw:d.type,normalized:{type:q.type,inputSize:q.inputSize,selection:q.selection,currency:q.currency},rule:'shared-alias-registry',confidence:'deterministic',outcome:'RESOLVED'});
  }catch(e){q.invalid=true;if(q.dispositions)for(const v of Object.values(q.dispositions))if(raw(v.raw).trim()&&v.status!=='ignored_established_informational_policy')v.status='review_required';issue(e.code||'VALIDATION',e.message,r.source);q.validation={code:e.code||'VALIDATION',message:e.message};}
  model.objects.push(q);
 }
 for(const a of answerRows)if(!usedAnswers.has(a))issue('ORPHAN_ANSWERS','External answer was not associated with one valid scoped question.',a.source);
 for(const o of communicationGroups.values()){try{normalizeCommunication(o);}catch(e){o.invalid=true;o.validation={code:e.code||'VALIDATION',message:e.message};issue(o.validation.code,o.validation.message,o.source);}}
 const identities=new Map();for(const o of model.objects){const k=o.module+'|'+key(o.name);if(!identities.has(k))identities.set(k,[]);identities.get(k).push(o);}
 for(const os of identities.values())if(os.length>1)for(const o of os){o.invalid=true;o.validation={code:'DUPLICATE_WORKBOOK_IDENTITY',message:'Multiple configuration objects have the same scoped identity.'};issue(o.validation.code,o.validation.message,o.source);}
 model.objects.forEach((o,i)=>o.key=o.module+':'+i+':'+hash([o.module,o.name,o.source]));return model;
}
function orgMode(d){
 const all=raw(d.allOrgFields).trim()?boolean(d.allOrgFields,'apply to all org fields'):false;
 const other=raw(d.otherOrgFields).trim();check(!other||allCriterion(other),'OTHER_ORG_FIELDS','Other org fields must explicitly say All, or be blank with all fields supplied.');
 const columns=Object.entries(d).filter(([k,v])=>k.startsWith('org:')&&raw(v).trim());
 check(!all||columns.every(([,v])=>allCriterion(v)),'ORG_SCOPE_CONFLICT','Apply to all org fields cannot be combined with restricted criteria.');
 check(all||columns.length>0||allCriterion(other),'ORG_SCOPE_REQUIRED','Specify Apply to all org fields = Yes or explicit org criteria.');
 return {all,otherAll:allCriterion(other)};
}
function placement(v,required,label){
 const t=token(v),m={yesrequired:[true,true],yesnotrequired:[true,false],no:[false,false],yes:[true,null],true:[true,null],false:[false,false],required:[true,true],optional:[true,false],notrequired:[true,false]};
 let a=m[t];if(!a){if(/^yesrequired/.test(t))a=[true,true];else if(/^yesnotrequired/.test(t))a=[true,false];else if(/^nodo/.test(t))a=[false,false];}
 check(a,'PLACEMENT_REVIEW','Specify '+label+' as No, Yes (Required), Yes (Not Required), or Yes with its Required column.');
 const explicit=raw(required).trim()?boolean(required,'required'):null;
 check(explicit===null||a[1]===null||explicit===a[1],'PLACEMENT_CONFLICT',label+' Required disagrees with placement.');
 const req=explicit===null?a[1]:explicit;check(req!==null&&(!req||a[0]),'PLACEMENT_REQUIRED',label+' requires an explicit compatible Required value.');return {display:a[0],required:req};
}
function normalizeApplication(o){
 const d=o.data;disposition(o,['fieldName','fieldKind','standardFieldId','sourceField','type','validationType','validationPattern','values','delimiter','candidateProfile','candidateRequired','offerForm','offerRequired','newHireForm','newHireRequired','reapproval','visibility','allOrgFields','otherOrgFields'],['offerTemplate','sourceOrgFields']);
 check(o.name.trim()&&o.name.length<=1000,'APPLICATION_FIELD_NAME','Application field name is required (maximum 1000 characters).');
 const kind=token(d.fieldKind);check(['standard','custom'].includes(kind),'APPLICATION_FIELD_KIND','Explicitly select Standard or Custom; no automatic custom creation.');
 const types={freetext:'Free text',datepicker:'Date picker',date:'Date picker',singleselect:'Single-select',multiselect:'Multi-select',multipleselect:'Multi-select',country:'Country',region:'Region',number:'Number',currency:'Currency'};
 const fieldType=types[token(d.type)];check(fieldType,'APPLICATION_FIELD_TYPE','Unknown Application Field type; confirm the tenant option.');
 const validation={none:'None',email:'Email',custompattern:'Custom pattern'}[token(d.validationType)];
 check(fieldType!=='Free text'||validation,'APPLICATION_VALIDATION','Free text requires None, Email, or Custom pattern.');
 check(fieldType==='Free text'||!raw(d.validationType).trim()||validation==='None','APPLICATION_VALIDATION','Validation type is only supported for Free text.');
 check(validation==='Custom pattern'?raw(d.validationPattern).trim():!raw(d.validationPattern).trim(),'APPLICATION_PATTERN','Custom pattern requires an explicit pattern; other validation types cannot have one.');
 const values=raw(d.values).trim()?answers(d.values,d.delimiter):[];const select=['Single-select','Multi-select'].includes(fieldType);
 check(select?values.length>0:!values.length,'APPLICATION_VALUES','Select types require options; non-select types cannot have options.');
 const placements={candidateProfile:placement(d.candidateProfile,d.candidateRequired,'Candidate profile'),offerForm:placement(d.offerForm,d.offerRequired,'Offer form'),newHireForm:placement(d.newHireForm,d.newHireRequired,'New hire form')};
 const reapproval=boolean(d.reapproval,'reapproval');check(!reapproval||placements.offerForm.display,'APPLICATION_REAPPROVAL','Reapproval requires Offer form placement.');
 const visibilityTypes={all:'All',userswithfullaccess:'Users with full access',fullaccess:'Users with full access'};
 const vtext=raw(d.visibility).trim(),vis=visibilityTypes[token(vtext)]||(/^ALL\s*[-–]/i.test(vtext)?'All':null);check(vis,'APPLICATION_VISIBILITY','Specify All or Users with full access.');
 o.normalized={kind,fieldType,validation:validation||null,pattern:raw(d.validationPattern),values,placements,reapproval,visibility:vis,standardFieldId:raw(d.standardFieldId),sourceField:raw(d.sourceField),org:orgMode(d),preservedOfferTemplate:raw(d.offerTemplate),preservedSourceOrgFields:raw(d.sourceOrgFields)};
}
function normalizeCommunication(o){
 const data=o.data;check(o.name.trim(),'COMMUNICATION_NAME','Template name is required.');
 const t=raw(data.templateType).trim();check(t,'COMMUNICATION_TYPE','Specify the exact template type identifier.');
 let defaults=0;const seen=new Set(),variants=[];
 const common=d=>stable({type:raw(d.templateType).trim(),all:orgMode(d),criteria:Object.fromEntries(Object.entries(d).filter(([k])=>k.startsWith('org:')).map(([k,v])=>[k,raw(v)]))});
 for(const r of o.variants){const d=r.data;disposition(r,['communicationName','templateName','templateType','language','locale','defaultLanguage','subject','body','bodyFormat','allOrgFields','otherOrgFields']);check(common(d)===common(data),'COMMUNICATION_VARIANT_CONFLICT','Template type and organization criteria must agree across language rows.');
  const locale=raw(d.locale||d.language).trim();check(/^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$/.test(locale),'COMMUNICATION_LOCALE','Use an exact locale code, e.g. en or en-GB.');check(!seen.has(key(locale)),'COMMUNICATION_DUPLICATE_LOCALE','Duplicate template language.');seen.add(key(locale));
  const def=boolean(d.defaultLanguage,'default language');if(def)defaults++;
  check(raw(d.subject).trim()&&raw(d.body).trim(),'COMMUNICATION_CONTENT','Both subject and body are required.');
  const format=token(d.bodyFormat);check(['plaintext','html'].includes(format),'COMMUNICATION_FORMAT','Specify Plain text or HTML; content is preserved for review only.');
  variants.push({locale,default:def,subject:raw(d.subject),body:raw(d.body),format,source:r.source});
 }check(defaults===1,'COMMUNICATION_DEFAULT_LANGUAGE','Exactly one language must be marked default.');
 o.normalized={type:t,variants,org:orgMode(data)};
}
function additionalCriteria(o,fields,audit){
 if(o.normalized.org.all){check(fields.length,'ORG_FIELDS','No active organization field inventory is available.');return Object.fromEntries(fields.map(f=>[f.criteriaKey,{everyValueSupported:true,ids:[]}]))}
 return resolveCriteria(o.data,fields,null,audit);
}
function colNumber(s){let n=0;for(const c of s)n=n*26+c.charCodeAt(0)-64;return n;}
function colName(n){let s='';for(;n;n=Math.floor((n-1)/26))s=String.fromCharCode(65+(n-1)%26)+s;return s;}
function range(s){const m=s.match(/^([A-Z]+)(\d+):([A-Z]+)(\d+)$/);check(m,'MERGE_RANGE','Invalid merged range.');return {c1:colNumber(m[1]),r1:+m[2],c2:colNumber(m[3]),r2:+m[4]};}
const SCOPE={library:'ORG_SPECIFIC',job_specific:'JOB_SPECIFIC'};
function list(x,label){if(Array.isArray(x))return x;if(x&&Array.isArray(x.questionSets)&&!Object.hasOwn(x,'content'))return x.questionSets;check(x&&Array.isArray(x.content),'RESPONSE_SCHEMA',label+' has an unsupported response shape.');return x.content;}
// Public Configuration API: exact documented payload and pagination, never an internal fallback.
const PUBLIC_GROUP_PATH='/configuration/access-groups';
const publicGroupSelected=s=>s.publicApi===true&&s.modules.includes('access_groups');
function publicGet(r,path,tag){return r('GET',path,null,tag,'public',false);}
function publicPages(r,path,tag,pageSize=1000){
 const out=[],ids=new Set(),cursors=new Set();let cursor=null,total=null;
 for(let i=0;i<1000;i++){
  const d=publicGet(r,path+'?pageSize='+pageSize+(cursor?'&pageId='+encodeURIComponent(cursor):''),tag+':'+i);
  check(d&&Array.isArray(d.content),'PUBLIC_PAGE_SCHEMA','Documented public API content array is missing.');
  if(Object.hasOwn(d,'totalFound')){check(Number.isSafeInteger(d.totalFound)&&d.totalFound>=0,'PUBLIC_PAGE_SCHEMA','Invalid public API total.');if(total===null)total=d.totalFound;check(total===d.totalFound,'PUBLIC_PAGE_DRIFT','Public inventory changed during pagination.');}
  for(const x of d.content){check(x&&typeof x.id==='string'&&x.id&&!ids.has(x.id),'PUBLIC_PAGE_IDENTITY','Invalid or repeated public API identity.');ids.add(x.id);out.push(x);}
  const next=d.nextPageId;
  if(next==null||next===''){check(total===null||out.length===total,'PUBLIC_PAGE_INCOMPLETE','Public API total does not match retrieved records.');return out;}
  check(typeof next==='string'&&next.length<=2048&&!cursors.has(next)&&d.content.length>0,'PUBLIC_PAGE_CURSOR','Invalid or repeated continuation token.');cursors.add(next);cursor=next;
 }
 throw new Review('PUBLIC_PAGE_LIMIT','Public API inventory exceeds the bounded pagination limit.');
}
function publicCompany(r,s,tag){
 const c=publicGet(r,'/configuration/company',tag);
 check(c&&typeof c.identifier==='string'&&c.identifier===s.tenantId&&typeof c.name==='string','PUBLIC_TENANT_MISMATCH','Authenticated company does not match the confirmed target.');
 return c;
}
function publicOrg(r,tag){
 const d=publicGet(r,'/configuration/job-properties',tag+':fields');
 check(d&&Array.isArray(d.content)&&Number.isSafeInteger(d.totalFound)&&d.totalFound===d.content.length,'PUBLIC_ORG_FIELDS','Complete job-property inventory is required.');
 const ids=new Set(),fields=[];
 for(const f of d.content){
  check(f&&typeof f.id==='string'&&f.id&&!ids.has(f.id)&&['job','organization'].includes(f.category),'PUBLIC_ORG_SCHEMA','Invalid or repeated job-property identity.');ids.add(f.id);
  if(f.category!=='organization')continue;
  check(typeof f.active==='boolean'&&typeof f.label==='string','PUBLIC_ORG_SCHEMA','Unverified organization field status.');
  if(!f.active)continue;
  const values=publicPages(r,'/configuration/job-properties/'+encodeURIComponent(f.id)+'/values',tag+':'+f.id,1000);
  check(values.every(v=>typeof v.label==='string'&&typeof v.archived==='boolean'),'PUBLIC_ORG_VALUES','Active status or label of organization values is missing.');
  const active=values.filter(v=>v.archived===false);
  if(active.length)fields.push({...f,criteriaKey:f.id,values:active});
 }
 check(fields.length>0,'PUBLIC_ORG_FIELDS','No eligible organization properties with active values.');
 return fields;
}
function publicGroupScope(a){
 check(a&&typeof a.id==='string'&&a.id&&typeof a.name==='string'&&typeof a.description==='string'&&a.criteria&&Object.keys(a.criteria).length===1&&Object.hasOwn(a.criteria,'include'),'PUBLIC_GROUP_DETAIL','Public group detail does not contain the complete supported criteria shape.');
 return groupInclude(a.criteria.include);
}
function publicGroupMatch(a,p){try{return a.name===p.name&&a.description===p.description&&stable(publicGroupScope(a))===stable(groupInclude(p.criteria.include));}catch(_){return false;}}
function publicGroupPayload(o,fields,audit){
 const p=groupPayload(o,fields,audit);
 check(/^[a-zA-Z0-9\s]{1,100}$/.test(p.name)&&p.name.trim()===p.name&&p.description.length>=1&&p.description.length<=1000,'PUBLIC_GROUP_SCHEMA','Public API requires an alphanumeric/space group name (1–100) and a description (1–1000).');
 return p;
}
function publicGroups(r,tag){
 const rows=publicPages(r,PUBLIC_GROUP_PATH,tag);
 check(rows.every(x=>typeof x.name==='string'&&typeof x.description==='string'),'PUBLIC_GROUP_LIST','Public group list has incomplete identity fields.');
 return rows;
}
function publicGroupDetail(r,id,tag){const a=publicGet(r,PUBLIC_GROUP_PATH+'/'+encodeURIComponent(id),tag);check(a?.id===id,'PUBLIC_GROUP_IDENTITY','Public group detail identity differs.');publicGroupScope(a);return a;}
function discoverPublicGroups(model,settings,r,inv){
 publicCompany(r,settings,'public-company');
 inv.publicGroupOrg=publicOrg(r,'public-org');
 inv.groups=publicGroups(r,'public-groups');
 const targets=new Set(model.objects.filter(o=>o.module==='access_groups'&&!o.invalid).map(o=>key(o.name)));
 for(const g of inv.groups.filter(g=>targets.has(key(g.name)))){
  if(inv.groups.filter(x=>key(x.name)===key(g.name)).length!==1)continue;
  const d=publicGroupDetail(r,g.id,'public-group-detail:'+g.id);
  check(d.name===g.name&&d.description===g.description,'PUBLIC_GROUP_IDENTITY','Public list and detail disagree.');
  Object.assign(g,d);
 }
}
function executePublicAccessGroup(op,inv,settings,r,reconcileOnly){
 check(settings.publicApi===true&&settings.apiAuthorized===true&&settings.tenantId&&op.verificationContract==='PUBLIC_INDEPENDENT_DETAIL'&&op.status==='READY'&&settings.mode===(op.operation==='UPDATE'?'Update':'Create'),'PUBLIC_GROUP_APPROVAL','Public write requires explicit approved action and authenticated company.');
 publicCompany(r,settings,'public-company-before');
 const expected=publicGroupPayload(op.object,inv.publicGroupOrg);
 check(stable(expected)===stable(op.expected),'APPROVED_PLAN_CHANGED','Public payload changed.');
 const match=rows=>rows.filter(x=>key(x.name)===key(expected.name));
 const done=(saved,status)=>({status,recordId:saved.id,record:saved,creationStatus:status==='CREATED_VERIFIED'?'CREATED':'PERSISTED_MATCH',verificationStatus:'VERIFIED',message:'Public API list and independent detail verify the exact saved group.'});
 if(reconcileOnly){
  const found=match(publicGroups(r,'public-reconcile-list'));
  if(found.length===1&&(!op.baseline||found[0].id===op.baseline.id)){
   const saved=publicGroupDetail(r,found[0].id,'public-reconcile-detail');
   if(publicGroupMatch(saved,expected))return done(saved,'RECONCILED_VERIFIED');
  }
  return {status:'WRITE_UNCONFIRMED',code:'PUBLIC_RECONCILIATION_REQUIRED',message:'No unique fully matching group; uncertain write was not retried.',halt:true};
 }
 const fields=publicOrg(r,'public-fresh-org'),freshPayload=publicGroupPayload(op.object,fields);
 check(stable(freshPayload)===stable(expected),'PUBLIC_ORG_DRIFT','Organization criteria changed since approval.');
 const before=publicGroups(r,'public-before-list'),found=match(before);
 let method='POST',path=PUBLIC_GROUP_PATH;
 if(op.baseline){
  check(found.length===1&&found[0].id===op.baseline.id,'STALE_IDENTITY','Approved access group identity changed.');
  const current=publicGroupDetail(r,op.baseline.id,'public-before-detail');
  check(stable(current)===stable(op.baseline),'BASELINE_DRIFT','Group detail changed since approval.');
  method='PUT';path+='/'+encodeURIComponent(current.id);
 }else check(found.length===0,'DUPLICATE_CONFLICT','Public group already exists; no create issued.');
 const ack=r(method,path,expected,'public-group-save','public',true);
 check(ack&&typeof ack.id==='string'&&ack.id&&(op.baseline?ack.id===op.baseline.id:!before.some(g=>g.id===ack.id))&&publicGroupMatch(ack,expected),'PUBLIC_GROUP_RECEIPT','Public save receipt differs; reconcile, never retry.');
 const fresh=match(publicGroups(r,'public-after-list'));
 check(fresh.length===1&&fresh[0].id===ack.id&&fresh[0].name===expected.name&&fresh[0].description===expected.description,'PUBLIC_GROUP_READBACK','Fresh list does not verify saved group.');
 const saved=publicGroupDetail(r,ack.id,'public-after-detail');
 check(publicGroupMatch(saved,expected),'PUBLIC_GROUP_READBACK','Independent detail does not verify exact criteria.');
 return done(saved,op.baseline?'UPDATED_VERIFIED':'CREATED_VERIFIED');
}

function discover(model,settings,r){
 check(settings.modules?.length&&settings.modules.every(m=>MODULES.includes(m)),'MODULE_SCOPE','Select a recognized configuration module.');const modules=new Set(settings.modules),inv={questions:[],sets:[],org:[],currencies:[],groups:[],communicationTemplates:[],communicationTypes:[],communicationRequiredMerge:{},communicationLanguages:[]};
 const requested=String(settings.discoveryMode||'AUTO').toUpperCase();check(['AUTO','FULL','TARGETED'].includes(requested),'DISCOVERY_MODE','Choose AUTO, FULL or TARGETED.');const references=model.objects.filter(o=>modules.has(o.module)&&!o.invalid&&o.scope).map(o=>({name:o.name,scope:o.scope})).concat(model.objects.filter(o=>modules.has(o.module)&&o.module==='question_sets').flatMap(o=>o.assignments.map(a=>({name:raw(a.data.title),scope:'library'}))));const targets=[...new Map(references.map(x=>[x.scope+'|'+x.name,x])).values()];const safeTargets=targets.every(t=>t.name===t.name.normalize('NFKC').replace(/[\s\u00a0]+/gu,' ').trim());check(modules.has('question_sets')||requested!=='TARGETED'||safeTargets,'TARGETED_NAME_REVIEW','Use FULL discovery for names containing compatibility characters or irregular whitespace.');const targeted=!modules.has('question_sets')&&safeTargets&&(requested==='TARGETED'||requested==='AUTO'&&targets.length<=25);inv.discoveryMode=targeted?'TARGETED':'FULL';
 if(modules.has('screening_questions')||modules.has('job_specific_questions')||modules.has('question_sets')){
  check(settings.internalApproved,'INTERNAL_METHOD_NOT_APPROVED','Permission to use the captured internal integration must be established.');
  if(targeted){for(const t of targets){const found=list(r('LOOKUP','/settings/api/screening-questions',t,'targeted:'+t.scope+':'+t.name),'Scoped lookup');for(const q of found){const detail=r('GET','/settings/api/screening-questions/'+encodeURIComponent(q.id),null,'targeted-detail:'+q.id);check(detail.id===q.id&&detail.scope===SCOPE[t.scope],'TARGET_SCOPE_MISMATCH','Target lookup detail identity/scope differs.');inv.questions.push(detail);}}}else if(modules.has('screening_questions')||modules.has('question_sets'))inv.questions=list(r('GET','/settings/api/screening-questions',null,'question-inventory'),'Question inventory').filter(q=>q.deleted!==true&&q.scope==='ORG_SPECIFIC');
  check(new Set(inv.questions.map(q=>q.id)).size===inv.questions.length,'DUPLICATE_INVENTORY_ID','Question inventory repeats identities.');
  if(model.objects.some(o=>modules.has(o.module)&&!o.invalid&&o.type==='currency'))inv.currencies=list(r('GET','/settings/api/dictionary/currencies',null,'currencies'),'Currencies').map(c=>c.id);
 }
 if(modules.has('job_specific_questions')&&!targeted){
  const qs=[];let ids=new Set(),total=null;
  for(let page=0;page<10000;page++){const d=r('GET','/settings/api/screening-questions/library-questions?scope=JOB_SPECIFIC&page='+page+'&size=20',null,'jssq:'+page);check(d&&Array.isArray(d.content)&&d.page===page&&Number.isInteger(d.totalElements)&&d.size>0,'JSSQ_PAGINATION_SCHEMA','Job-specific pagination contract is not established for this tenant.');if(total===null)total=d.totalElements;check(total===d.totalElements,'STALE_INVENTORY','Question count changed during discovery.');for(const q of d.content){check(q.scope==='JOB_SPECIFIC'&&q.id&&!ids.has(q.id),'JSSQ_SCOPE','Invalid or repeated scoped question.');ids.add(q.id);qs.push(q);}if(qs.length===total)break;check(d.content.length>0&&qs.length<total,'JSSQ_PAGINATION_INCOMPLETE','Incomplete job-specific inventory.');}
  inv.questions=inv.questions.filter(q=>q.scope!=='JOB_SPECIFIC').concat(qs.filter(q=>q.deleted!==true));
 }
 if(publicGroupSelected(settings)){discoverPublicGroups(model,settings,r,inv);}
 if(modules.has('access_groups')&&!publicGroupSelected(settings)){check(settings.internalApproved,'INTERNAL_METHOD_NOT_APPROVED','Permission to use the captured integration must be established.');inv.groups=list(r('GET','/settings/api/permissions/access-groups',null,'group-inventory'),'Access Groups');check(inv.groups.every(g=>g.id&&typeof g.name==='string')&&new Set(inv.groups.map(g=>g.id)).size===inv.groups.length,'GROUP_INVENTORY_SCHEMA','Access Group identities are missing or repeated.');
  const targets=new Set(model.objects.filter(o=>o.module==='access_groups'&&!o.invalid).map(o=>key(o.name)));
  for(const g of inv.groups)if(targets.has(key(g.name))&&inv.groups.filter(x=>key(x.name)===key(g.name)).length===1){const saved=r('GET','/settings/api/permissions/access-groups/'+encodeURIComponent(g.id),null,'group-detail:'+g.id);check(saved?.id===g.id&&saved.name===g.name&&saved.description===g.description,'GROUP_IDENTITY_READBACK','Access Group list and detail disagree.');Object.assign(g,saved);}
 }
 if(modules.has('question_sets')){
  inv.sets=list(r('GET','/settings/api/criteria-question-sets',null,'set-inventory'),'Question Sets');
 }
 if(modules.has('communication_templates')){
  check(settings.internalApproved,'INTERNAL_METHOD_NOT_APPROVED','Permission to use the captured integration must be established.');
  const base='/settings/api/communication-templates';
  inv.communicationTypes=list(r('GET',base+'/types',null,'communication-types'),'Communication types');check(inv.communicationTypes.every(t=>typeof t==='string'),'COMMUNICATION_TYPES_SCHEMA','Template type dictionary is incomplete.');
  const records=list(r('GET',base,null,'communication-inventory'),'Communication templates');
  check(records.every(v=>v.template?.id&&typeof v.template.name==='string'&&typeof v.template.type==='string'),'COMMUNICATION_INVENTORY_SCHEMA','Template inventory identity missing.');
  const names=new Set(model.objects.filter(o=>o.module==='communication_templates'&&!o.invalid).map(o=>key(o.name)));inv.communicationMergeTokens=observedCommunicationTokens(records);
  inv.communicationTemplates=records.map(v=>({id:v.template.id,name:v.template.name,type:v.template.type,defaultLocale:v.template.defaultLocale,availableLocales:v.availableLocales,...(names.has(key(v.template.name))?{configuration:v}:{})}));check(new Set(inv.communicationTemplates.map(v=>v.id)).size===inv.communicationTemplates.length,'COMMUNICATION_INVENTORY_SCHEMA','Repeated template IDs.');
  inv.communicationRequiredMerge=r('GET','/settings/api/required-merge-fields',null,'communication-required-merge');check(inv.communicationRequiredMerge&&typeof inv.communicationRequiredMerge==='object'&&!Array.isArray(inv.communicationRequiredMerge),'COMMUNICATION_MERGE_SCHEMA','Merge requirements missing.');
  inv.communicationLanguages=list(r('GET',base+'/languages',null,'communication-languages'),'Communication languages').map(x=>x.locale);check(inv.communicationLanguages.every(x=>typeof x==='string'),'COMMUNICATION_LANGUAGES_SCHEMA','Locale dictionary invalid.');
 }
 if(['question_sets','application_fields','communication_templates'].some(m=>modules.has(m))||modules.has('access_groups')&&!publicGroupSelected(settings)){
  check(settings.internalApproved,'INTERNAL_METHOD_NOT_APPROVED','Permission to use the captured integration must be established.');
  inv.org=list(r('GET','/backoffice/web/criteria/fields?includeInactive=true&useLegacyCriteriaKeys=true&providePermittedInfo=false',null,'organization-fields'),'Organization fields').filter(f=>f.active===true);
  const wanted=new Map();for(const o of model.objects.filter(o=>modules.has(o.module)&&!o.invalid&&(['question_sets','access_groups','application_fields','communication_templates'].includes(o.module))&&!(o.module==='access_groups'&&publicGroupSelected(settings)))){for(const [k,v] of Object.entries(o.data).filter(([k,v])=>k.startsWith('org:')&&raw(v).trim()&&!allCriterion(v))){try{const id=orgColumn(k.slice(4),inv.org).field.id;if(!wanted.has(id))wanted.set(id,new Set());wanted.get(id).add(o);}catch(_){/* Row-level plan reports unknown/ambiguous fields; never guess a field. */}}}
  for(const f of inv.org)if(wanted.has(f.id)){try{f.values=orgValues(r,f);}catch(e){if(!(e instanceof Review)||!/^ORG_/.test(e.code||''))throw e;f.values=null;f.valuesError={code:e.code,message:e.message};if(e.code==='ORG_CURSOR_CONTRACT'){const labels=new Set();for(const o of wanted.get(f.id)){try{for(const label of organizationSearchLabels(o.data,inv.org,f)||[])labels.add(label);}catch(_){/* The affected source row will be rejected by its plan. */}}f.searchResults=[...labels].map(label=>readOrgSearch(r,f,label));}}}
 }
 if(modules.has('question_sets')){
  for(const s of inv.sets)if(model.objects.some(o=>modules.has(o.module)&&o.module==='question_sets'&&key(o.name)===key(s.name)))Object.assign(s,r('GET','/settings/api/criteria-question-sets/'+encodeURIComponent(s.id),null,'set-detail:'+s.id));
 }
 return inv;
}
function orgValues(r,f){let out=[],cursor='',seen=new Set(),ids=new Set();for(let i=0;i<10000;i++){
 // Continuation is enabled only when the tenant's permitted contract establishes its parameter.
 const p='/backoffice/web/criteria/'+encodeURIComponent(f.id)+'/values?applyCriteriaAvailability=false'+(cursor?'&'+encodeURIComponent(f.cursorParameter)+'='+encodeURIComponent(cursor):'');
 const d=r('GET',p,null,'org-values:'+f.id+':'+i);check(d&&Array.isArray(d.values),'ORG_VALUE_SCHEMA','Organization value schema unavailable.');
 for(const v of d.values){check(v.id&&!ids.has(v.id),'ORG_PAGINATION_REPEAT','Missing/repeated value IDs; cursor parameter is not validated for this tenant.');ids.add(v.id);out.push(v);}
 if(!d.nextChunkId)return out;check(f.cursorParameter&&['chunkId','nextChunkId'].includes(f.cursorParameter),'ORG_CURSOR_CONTRACT','The capture shows a continuation token but not its request parameter. Supply a vendor-permitted pagination contract before restricted Question Set criteria can use this incomplete inventory.');check(d.values.length&&typeof d.nextChunkId==='string'&&!seen.has(d.nextChunkId),'ORG_CURSOR','Invalid or repeated organization cursor.');seen.add(d.nextChunkId);cursor=d.nextChunkId;
 }throw new Review('ORG_PAGINATION_LIMIT','Organization inventory did not terminate.');}
// Organization criteria resolve against persisted identities, not display labels alone.
const allCriterion=v=>['all','allselected'].includes(token(v));
const CODE_FIELDS=['code','externalCode','crossSystemDataCode']; // only explicitly code-named response properties; other keys require explicit selectors
function exactCode(v){return typeof v==='string'?v.trim():typeof v==='number'&&Number.isSafeInteger(v)?String(v):null;}
function orgColumn(heading,fields){
 const text=raw(heading).trim();let match=fields.filter(f=>key(f.label)===key(text));
 if(match.length){check(match.length===1,'ORG_FIELD_REVIEW','Organization field '+text+' is ambiguous.');return {field:match[0],mode:'auto',heading:text};}
 const m=text.match(/^(.*?)\s*(?:\[(code|id|label|name|externalCode|crossSystemDataCode|externalId|key)\]|\s+(code|id|label|name))$/i);
 if(m){const base=m[1].trim(),mode=(m[2]||m[3]).toLowerCase();match=fields.filter(f=>key(f.label)===key(base));
  // Common workbook companion headings: Company Code / Company Name; applies to every org field, not just company.
  if(!match.length&&!m[2])match=fields.filter(f=>key(raw(f.label).replace(/\s+(name|label)$/i,''))===key(base));
  check(match.length===1,'ORG_FIELD_REVIEW','Organization field '+text+' is missing or ambiguous; use Org Field: <exact label> [Code/ID/Label].');
  return {field:match[0],mode:mode==='name'?'label':mode,heading:text};
 }
 throw new Review('ORG_FIELD_REVIEW','Organization field '+text+' is missing or ambiguous; aliases are not inferred.');
}
function criterionList(value,allowDuplicateLabels=false){
 try{return answers(value);}catch(e){if(!allowDuplicateLabels||e.code!=='DUPLICATE_ANSWERS')throw e;}
 // Preserve repeated display labels only while independently cross-checking a complete code/ID list.
 if(Array.isArray(value))return value.slice();
 const x=raw(value).replace(/\r\n?/g,'\n');let a;
 if(/^\s*\[/.test(x)){a=JSON.parse(x);check(Array.isArray(a)&&a.every(v=>typeof v==='string'),'ANSWER_JSON','Expected label strings.');}
 else if(x.includes(';')&&!x.includes('|'))a=csv(x,';');else if(x.includes('|')&&!x.includes(';'))a=csv(x,'|');else if(x.includes('\n'))a=x.split('\n').filter(v=>v.trim());else if(/^\s*"/.test(x))a=csv(x,',');else throw new Review('ORG_LABEL_LIST','Use aligned semicolon-separated names or a JSON array.');
 check(a.every(v=>typeof v==='string'&&v.trim()),'ORG_LABEL_LIST','Blank companion labels are not permitted.');return a;
}
// The 27-Dec capture demonstrates query-by-label and an explicitly terminal null cursor.
// A search is NOT a complete field inventory. Only explicitly specified labels (or aligned name/code pairs)
// may use its complete filtered results. A code-only request still requires complete inventory.
function searchLabel(input,mode,companion=false){
 const t=raw(input).trim(),tag=t.match(/^(code|id|label|name|externalCode|crossSystemDataCode|externalId|key)\s*:\s*(.+)$/i);
 const label=companion?t:tag&&['label','name'].includes(tag[1].toLowerCase())?tag[2].trim():!tag&&mode==='label'?t:null;
 if(!label||label.length>500||label!==label.normalize('NFKC').replace(/\s+/g,' ').trim()||/[\u0000-\u001f\u007f]/.test(label))return null;
 return label;
}
function searchLabelsFor(columns){
 const filled=columns.filter(c=>raw(c.value).trim());if(!filled.length||filled.some(c=>allCriterion(c.value)))return null;
 const technical=filled.filter(c=>!['auto','label'].includes(c.mode)),labels=filled.filter(c=>['auto','label'].includes(c.mode));
 if(technical.length>1||labels.length!==1)return null;
 const primary=technical[0]||labels[0],selectors=criterionList(primary.value,true),names=technical.length?criterionList(labels[0].value,true):selectors;
 if(names.length!==selectors.length)return null;
 const out=names.map(x=>searchLabel(x,labels[0].mode,technical.length>0));
 return out.every(Boolean)?out:null;
}
function organizationSearchLabels(data,fields,f){
 const columns=[];for(const [k,v] of Object.entries(data).filter(([k])=>k.startsWith('org:'))){try{const c=orgColumn(k.slice(4),fields);if(c.field.id===f.id)columns.push({...c,value:v});}catch(_){/* unrelated invalid criterion is reported by planning */}}
 return searchLabelsFor(columns);
}
function readOrgSearch(r,f,label){
 try{
  const p='/backoffice/web/criteria/'+encodeURIComponent(f.id)+'/values?query='+encodeURIComponent(label)+'&applyCriteriaAvailability=false';
  const d=r('GET',p,null,'org-label-search:'+f.id+':'+label);
  check(d&&Array.isArray(d.values)&&Object.hasOwn(d,'nextChunkId'),'ORG_SEARCH_SCHEMA','Filtered organization response is incomplete.');
  check(d.nextChunkId===null,'ORG_SEARCH_INCOMPLETE','Filtered organization search for '+label+' still has a continuation token; no selection is assumed.');
  const ids=new Set();for(const v of d.values){check(v&&typeof v.id==='string'&&v.id&&typeof v.label==='string'&&typeof v.available==='boolean'&&!ids.has(v.id),'ORG_SEARCH_SCHEMA','Search response contains invalid or repeated identities.');ids.add(v.id);}
  return {label,values:d.values.filter(v=>key(v.label)===key(label)),complete:true};
 }catch(e){if(!(e instanceof Review)||!/^ORG_/.test(e.code||''))throw e;return {label,error:{code:e.code,message:e.message},complete:false};}
}
function scopedValueField(f,label){
 const result=f.searchResults?.find(x=>x.label===label);
 check(result?.complete,result?.error?.code||'ORG_SEARCH_REQUIRED',result?.error?.message||'No complete exact-label search for '+f.label+': '+label+'.');
 return {...f,values:result.values};
}
function loadedValues(f){return Array.isArray(f.values)?f.values:(f.searchResults||[]).flatMap(x=>x.complete?x.values:[]);}
function valueAttributes(v){return Object.fromEntries(['id','label',...CODE_FIELDS,'externalId','key'].filter(k=>Object.hasOwn(v,k)).map(k=>[k,v[k]]));}
function matchOrgValue(field,input,mode){
 const text=raw(input).trim(),tag=text.match(/^(code|id|label|name|externalCode|crossSystemDataCode|externalId|key)\s*:\s*(.+)$/i),chosen=tag?tag[1].toLowerCase():mode,needle=tag?tag[2].trim():text;
 const type=chosen==='name'?'label':chosen;
 check(!tag||mode==='auto'||mode===type||mode==='code'&&['code','externalcode','crosssystemdatacode','id','externalid','key'].includes(type),'ORG_SELECTOR_CONFLICT','Value selector '+chosen+' conflicts with the column qualifier '+mode+'.');
 check(needle,'ORG_VALUE_REVIEW','Empty value selector for '+field.label+'.');
 const available=field.values.filter(x=>x.id&&(!Object.hasOwn(x,'available')||x.available===true)&&x.active!==false&&x.archived!==true&&x.deleted!==true);
 const properties=type==='auto'?['label','id',...CODE_FIELDS]:type==='code'?[...CODE_FIELDS]:type==='externalcode'?['externalCode']:type==='crosssystemdatacode'?['crossSystemDataCode']:type==='externalid'?['externalId']:[type];
 const matches=available.map(v=>({v,matched:properties.filter(p=>p==='label'?key(v.label)===key(needle):exactCode(v[p])===needle)})).filter(m=>m.matched.length);
 check(matches.length===1,'ORG_VALUE_REVIEW','Missing, unavailable or ambiguous value for '+field.label+': '+text+'. Supply an exact code/ID with an unambiguous selector.');
 return {value:matches[0].v,selector:type,input:text,matchedBy:matches[0].matched};
}
function orgList(value,field){
 const text=typeof value==='string'?value.trim():'';
 if(!text.includes(',')||/^["\[]/.test(text)||/[;|\n]/.test(text))return criterionList(value,true);
 check(Array.isArray(field.values)&&!field.valuesError,'ORG_VALUE_REVIEW','Use quoted CSV or semicolons with a partial organization catalog.');
 const parts=csv(text,',');
 check(parts.every(p=>p.trim()&&!allCriterion(p)),'ORG_VALUE_REVIEW','Supply each restricted organization name.');
 const known=new Set(field.values.flatMap(x=>[x.label,x.id,...CODE_FIELDS.map(k=>x[k])]).filter(Boolean).map(x=>key(x).replace(/\s*,\s*/g,',')));
 const full=key(text).replace(/\s*,\s*/g,',');
 if(known.has(full)){
  check(!parts.every(p=>known.has(key(p))),'ORG_VALUE_REVIEW','Ambiguous comma list. Quote the full name or separate entries with semicolons.');
  return [text];
 }
 for(const name of known)if(name.includes(',')&&(','+full+',').includes(','+name+','))throw new Review('ORG_VALUE_REVIEW','Use quoted CSV for names containing commas.');
 return parts;
}
function resolveCriteria(data,fields,existing,audit){
 const out=clone(existing||{}),groups=new Map();
 for(const [k,v] of Object.entries(data).filter(([k])=>k.startsWith('org:'))){
  const resolved=orgColumn(k.slice(4),fields),f=resolved.field,id=f.criteriaKey;
  check(id,'ORG_FIELD_KEY','Organization field has no contract key.');
  if(!groups.has(id))groups.set(id,{field:f,columns:[]});
  const group=groups.get(id);
  check(group.field.id===f.id&&!group.columns.some(c=>c.mode===resolved.mode),'DUPLICATE_ORG_COLUMN','Several workbook columns map to the same '+resolved.mode+' selector for '+f.label);
  group.columns.push({...resolved,value:v});
 }
 for(const [id,{field:f,columns}] of groups){
  const filled=columns.filter(c=>raw(c.value).trim());
  if(!filled.length){check(existing&&Object.hasOwn(existing,id),'BLANK_CRITERION','Blank organization criterion '+f.label+' is unspecified, not All.');continue;}
  if(filled.some(c=>allCriterion(c.value))){check(filled.every(c=>allCriterion(c.value)),'ORG_CRITERION_CONFLICT','All and restricted selectors conflict for '+f.label);out[id]={everyValueSupported:true,ids:[]};if(audit)audit.push({field:f.label,criteriaKey:id,all:true,columns:filled.map(c=>c.heading),matches:[]});continue;}
  const technical=filled.filter(c=>!['auto','label'].includes(c.mode)),labels=filled.filter(c=>['auto','label'].includes(c.mode));
  check(technical.length<=1&&labels.length<=1,'DUPLICATE_ORG_COLUMN','Use one exact technical selector and at most one companion display-label column for '+f.label);
  const primary=technical[0]||labels[0],selectors=orgList(primary.value,f);check(!selectors.some(allCriterion),'ORG_CRITERION_CONFLICT','All must be standalone for '+f.label+'; use label:All only for a literal value named All.');
  const full=Array.isArray(f.values)&&!f.valuesError,searchLabels=full?null:searchLabelsFor(columns);
  check(full||f.valuesError?.code==='ORG_CURSOR_CONTRACT'&&searchLabels,f.valuesError?.code||'ORG_VALUES_MISSING',f.valuesError?.message||'Complete values have not been loaded for '+f.label+'. A paginated code-only lookup requires an aligned display label or verified full inventory.');
  const selected=selectors.map((v,i)=>matchOrgValue(full?f:scopedValueField(f,searchLabels[i]),v,primary.mode));
  if(technical.length&&labels.length){
   const names=orgList(labels[0].value,f);check(names.length===selected.length,'ORG_NAME_CODE_CONFLICT','Name/code counts differ for '+f.label+'; pair in the same order.');
   for(let i=0;i<names.length;i++)check(key(names[i])===key(selected[i].value.label),'ORG_NAME_CODE_CONFLICT','Name/code mismatch for '+f.label+' at selection '+(i+1)+'.');
  }
  const ids=selected.map(x=>x.value.id);
  check(new Set(ids).size===ids.length,'ORG_VALUE_REVIEW','Several selectors resolve to the same value for '+f.label+'.');
  out[id]={everyValueSupported:false,ids};
  if(audit)audit.push({field:f.label,criteriaKey:id,all:false,scope:full?'FULL_FIELD':'COMPLETE_EXACT_LABEL_SEARCH',columns:filled.map(c=>c.heading),matches:selected.map(x=>({...valueAttributes(x.value),input:x.input,selector:x.selector,matchedBy:x.matchedBy}))});
 }
 for(const f of fields){const id=f.criteriaKey;if(!Object.hasOwn(out,id)&&allCriterion(data.otherOrgFields))out[id]={everyValueSupported:true,ids:[]};check(Object.hasOwn(out,id),'MISSING_ORG_CRITERION','Specify '+f.label+' explicitly; missing fields do not mean All.');}
 return out;
}
function qView(q){const f=Array.isArray(q.fields)?q.fields[0]:null;return {scope:q.scope,name:q.name||q.title,text:q.label,type:q.type,diversity:q.scope==='JOB_SPECIFIC'?false:typeof q.diversity==='boolean'?q.diversity:null,inputSize:q.inputSize||q.metadata?.inputSize||f?.inputSize||f?.size||null,selection:q.type==='select'?(typeof f?.multipleChoice==='boolean'?(f.multipleChoice?'multiple':'single'):null):null,currency:q.metadata?.currency||q.currency||null,answers:(f?.values||[]).map(v=>v.label)};}
function expectedQ(o){return {scope:SCOPE[o.scope],name:o.name,text:o.text,type:o.type,diversity:o.diversity,inputSize:o.inputSize,selection:o.selection,currency:o.type==='currency'?o.currency:null,answers:o.type==='select'?o.answers:o.type==='radio'?['Yes','No']:o.type==='checkbox'?['Confirmed']:[]};}
function matchQ(o,q){const a=qView(q),b=expectedQ(o);const checks=Object.fromEntries(Object.keys(b).map(k=>[k,stable(a[k])===stable(b[k])]));if(o.type!=='text')checks.inputSize=true;return {ok:Object.values(checks).every(Boolean),checks};}
function visibility(v){if(!raw(v).trim())return null;const t=token(v);if(['all','allusers','everyone','yes','true'].includes(t))return true;if(['userswithfullaccess','fullaccess','restricted','no','false'].includes(t))return false;throw new Review('VISIBILITY_REVIEW','Unsupported visibility '+JSON.stringify(v));}
function validateAssignment(a,q){const d=a.data;disposition(a,['setName','title','jobAdType','pictures','active','required','visibility','branch','logic','parent','trigger','child','knockout','reason','reasonId','email','emailSubject','emailContent','delay','question','type','diversity','size','selection','currency','values','delimiter','scope','ruleAction','recordId','position']);
 check(!raw(d.delimiter).trim()||raw(d.values).trim(),'ASSIGNMENT_DELIMITER','An explicit delimiter needs assignment Values.');if(raw(d.delimiter).trim())delimiterValue(d.delimiter);
 const branch=raw(d.branch).trim()?boolean(d.branch,'branching'):false,ko=raw(d.knockout).trim()?boolean(d.knockout,'knockout'):false;
 check(!raw(d.ruleAction).trim(),'RULE_MUTATION_CONTRACT','Rule replacement/removal needs a captured, permitted update contract; unrelated rules are preserved.');
 check(branch||!['logic','parent','child'].some(k=>raw(d[k]).trim()),'UNFLAGGED_BRANCH_CONFIGURATION','Branch relationship fields are supplied without explicit Branching Question = Yes.');
 check(ko||!['reason','reasonId','email','emailSubject','emailContent','delay'].some(k=>raw(d[k]).trim()),'UNFLAGGED_REJECTION_CONFIGURATION','Rejection settings are supplied without explicit Knock Out = Yes.');
 check(branch||ko||!raw(d.trigger).trim(),'UNFLAGGED_TRIGGER','Trigger Answer has no explicit branching or knockout operation.');
 if(raw(d.logic).trim()){const m=raw(d.logic).match(/^\s*(.*?)\s*(?:->|=>|→)\s*(.*?)\s*$/);check(m&&m[1]===raw(d.trigger)&&m[2]===raw(d.child),'BRANCH_PROSE_REVIEW','ParentChild Logic is not equivalent to the explicit Trigger Answer and Child Question Name.');}
 check(!raw(d.reason).trim(),'REJECTION_LABEL_UNRESOLVED','Rejection Reason display label has no verified identity-discovery contract; supply only the exact approved Reason ID.');
 check(!raw(d.email).trim(),'EMAIL_TEMPLATE_UNRESOLVED','Email template name cannot be verified from available discovery evidence; use approved explicit email content without a template label.');
 if(raw(d.scope).trim())check(scope(d.scope)==='library','SET_QUESTION_SCOPE','Question Set assignments require Screening scope.');
 if(q){const view=q.scope==='library'?expectedQ(q):qView(q);if(raw(d.question).trim())check(raw(d.question)===view.text,'ASSIGNMENT_TEXT_MISMATCH','Assignment question text differs from the resolved library question.');
  if(raw(d.type).trim()||raw(d.size).trim()||raw(d.selection).trim()){const t=questionType(d.type||q.type,d.size||view.inputSize,d.selection||view.selection);check(t.type===view.type&&(!t.inputSize||t.inputSize===view.inputSize)&&(!t.selection||t.selection===view.selection),'ASSIGNMENT_TYPE_MISMATCH','Assignment type/size/selection differs or is not independently exposed.');}
  if(raw(d.diversity).trim())check(boolean(d.diversity,'diversity')===view.diversity,'ASSIGNMENT_DIVERSITY_MISMATCH','Assignment Diversity differs from library metadata.');
  if(raw(d.currency).trim())check(view.type==='currency'&&currency(d.currency)===view.currency,'ASSIGNMENT_CURRENCY_MISMATCH','Assignment currency differs from library metadata.');
  if(raw(d.values).trim())check(view.type==='currency'?currency(d.values)===view.currency:stable(answers(d.values,d.delimiter))===stable(view.answers),'ASSIGNMENT_ANSWERS_MISMATCH','Assignment options differ from library metadata.');
 }else check(!['question','type','size','selection','diversity','currency','values'].some(k=>raw(d[k]).trim()),'ASSIGNMENT_METADATA_UNVERIFIED','Assignment metadata cannot be verified without one resolved question.');
}
// SAP Academy functional rules are separate from tenant request/enum evidence.
const SET_LIMIT=100,SETS_PER_TYPE=500;
function identity(q){return q?.canonicalId||q?.id||null;}
function rejectionDelay(v){const t=token(v);if(['onehour','1hour','1h','60minutes','60min'].includes(t))return 'ONE_HOUR';if(['twodays','2days','48hours','48h'].includes(t))return '2_DAYS_DOCUMENTED_UNVERIFIED';if(['fivedays','5days','120hours','120h'].includes(t))return '5_DAYS_DOCUMENTED_UNVERIFIED';throw new Review('KNOCKOUT_DELAY_REVIEW','SAP documents 1 hour, 2 days or 5 days. The supplied delay is not recognized.');}
function canonicalCriteria(s){const c=s.orgFieldCriteriaConfiguration?.matchingCriteria;if(!c||!Object.keys(c).length)return null;const out={};for(const field of Object.keys(c).sort()){const v=c[field];if(typeof v?.everyValueSupported!=='boolean'||!Array.isArray(v.ids)||v.ids.some(x=>typeof x!=='string')||v.everyValueSupported&&v.ids.length)return null;out[field]={everyValueSupported:v.everyValueSupported,ids:[...new Set(v.ids)].sort()};}return stable({jobAdType:raw(s.jobAdType).toUpperCase(),criteria:out});}
function configurationRef(s){return {id:s.id||null,name:s.name||null,jobAdType:s.jobAdType,active:s.active,defaultSet:s.defaultSet===true,organization:s.orgFieldCriteriaConfiguration?.matchingCriteria||null};}
function setConflict(expected,sets,excludeId){const proposed=canonicalCriteria(expected),conflicts=[];for(const s of sets){if(s.id===excludeId||s.defaultSet||raw(s.jobAdType).toUpperCase()!==raw(expected.jobAdType).toUpperCase())continue;const actual=canonicalCriteria(s);if(proposed&&actual===proposed)conflicts.push({kind:'DUPLICATE_ORG_ASSIGNMENT',...configurationRef(s)});else if(overlap({...expected,active:true},{...s,active:true}))conflicts.push({kind:'POTENTIAL_ORG_OVERLAP',...configurationRef(s)});}if(!conflicts.length)return null;const exact=conflicts.find(c=>c.kind==='DUPLICATE_ORG_ASSIGNMENT'),selected=exact||conflicts[0];return {code:selected.kind,message:exact?'Another custom Question Set has the same resolved organizational criteria and advertisement type.':'Organizational criteria may overlap another custom set. No matching precedence is assumed.',conflictingConfiguration:{...selected,allConflicts:conflicts}};}

// Only an explicitly inactive new set may coexist with a potential overlap.
// Exact duplicate criteria, updates and activation keep the strict conflict check.
function setWriteConflict(expected,sets,baseline,notices,source){
 const conflict=setConflict(expected,sets,baseline?.id);
 if(!conflict||baseline||expected.active!==false||conflict.code!=='POTENTIAL_ORG_OVERLAP')return conflict;
 if(notices)notices.push({category:'INACTIVE_ORG_OVERLAP',action:'SAVE_INACTIVE_ONLY',source,
  message:'Organization criteria may overlap another set. Save inactive only. Activation requires a separate conflict check.',
  conflictingConfiguration:conflict.conflictingConfiguration});
 return null;
}

function setCheck(ok,code,message,details={}){check(ok,code,message,details);}
// Resolve before building rules. Keep the original workbook and approved input immutable.
// Bind decisions to worksheet coordinates, original input and a fresh catalog.
function resolutionPlan(model,inv,settings,answers,shown){
 const tasks=[],catalog=[],creates=[],selected=new Set(settings.modules),extra=new Set();
 const live=inv.questions.filter(q=>q.scope==='ORG_SPECIFIC'&&!q.deleted&&!q.archived&&q.active!==false&&q.id&&q.name);
 const normalize=s=>key(s).replace(/[\p{P}\s]+/gu,' ').trim();
 const named=new Map(),exact=new Map(),loose=new Map();
 function index(map,k,i){if(k){if(!map.has(k))map.set(k,new Set());map.get(k).add(i);}}
 for(const q of live){
  const i=catalog.push({name:q.name,label:q.label||q.defaultLabel,id:q.id,type:q.type})-1;
  index(named,q.name,i);
  for(const s of [q.name,q.label,q.defaultLabel])if(s){index(exact,s,i);index(loose,normalize(s),i);}
 }
 const byId=new Map();
 for(const q of catalog)byId.set(q.id,byId.has(q.id)?null:q);
 const directory=new Map(),masterNames=new Set(),metadataResults=new Map(),bySet=new Map();
 for(const entry of model.questionDirectory||[]){
  const k=key(entry.text);
  if(!directory.has(k))directory.set(k,new Map());
  directory.get(k).set(entry.name,entry.source);
  masterNames.add(entry.name);
 }
 for(const set of inv.sets||[]){const k=key(set.name);if(!bySet.has(k))bySet.set(k,[]);bySet.get(k).push(set);}
 const incoming=model.objects.filter(q=>q.module==='screening_questions'&&q.scope==='library'&&!q.invalid&&!q.standard&&q.name&&q.text);
 const usedNames=new Set(live.map(q=>key(q.name))),counts=new Map();
 for(const q of incoming)counts.set(key(q.name),(counts.get(key(q.name))||0)+1);
 if(settings.mode==='Create')for(const q of incoming){
  if(!usedNames.has(key(q.name))&&counts.get(key(q.name))===1)
   creates.push({name:q.name,label:q.text,row:q.source.row,type:q.type});
 }
 const omitted=new Set();
 function ask(o,a,title,kind,options,suggestions=[],existing=[],allowCreate=[]){
  const task={set:o.name,sheet:a.source.sheet,row:a.source.row,title,kind,options,suggestions,existing,allowCreate};
  const n=tasks.push(task)-1;
  if(!answers)return;
  const v=answers[n];
  check(typeof v==='string'&&v,'RESOLUTION_REQUIRED','Choose a mapping or skip the affected configuration.');
  if(kind==='Question'&&v==='omit'){
   omitted.add(a);
   (o.omissions??=[]).push({source:a.source,questionTitle:title,category:'QUESTION_SKIPPED',action:'OMIT_WORKBOOK_ROW',message:'Skipped only this workbook question by request. Existing assignments are retained.'});
   return;
  }
  if(v==='skip'){o.resolutionSkip=true;return;}
  const [tag,num]=v.split(':'),i=Number(num);
  check(Number.isSafeInteger(i)&&i>=0&&v===tag+':'+i,'RESOLUTION_INVALID','Invalid selection.');
  if(tag==='org'&&options?.[i]){
   if(shown){
    const prior=shown.tasks[n],entry=prior?.options?.[i];
    check(prior?.set===task.set&&prior.row===task.row&&prior.kind===kind&&prior.title===title&&entry?.id===options[i].id&&entry?.name===options[i].name,'RESOLUTION_INVALID','Organization choice changed. Analyze again.');
   }
   return options[i];
  }
  if(kind==='Question'&&tag==='live'){
   const displayed=(shown||{catalog}).catalog[i];
   const q=displayed&&byId.get(displayed.id);
   check(q&&q.name===displayed.name&&q.label===displayed.label,'RESOLUTION_INVALID','Row '+task.row+' — '+title+' — selected library ID is missing, duplicated or changed. Analyze again.');
   return q;
  }
  if(kind==='Question'&&tag==='new'&&allowCreate.includes(i))return creates[i];
  throw new Review('RESOLUTION_INVALID','The selected record is unavailable. Analyze again.');
 }
 for(const o of model.objects){
  if(!selected.has(o.module)||o.invalid)continue;
  if(o.module==='question_sets'){
   const fields=inv.org||[],groups=new Map(),existing=bySet.get(key(o.name))||[];
   let unknown=false;
   for(const [col,value] of Object.entries(o.data||{})){
    if(!col.startsWith('org:'))continue;
    try{
     const {field,mode}=orgColumn(col.slice(4),fields);
     if(!groups.has(field))groups.set(field,[]);
     groups.get(field).push({col,value,mode});
    }catch{unknown=true;}
   }
   const missing=[];
   for(const field of fields){
    const cols=groups.get(field)||[],filled=cols.filter(x=>raw(x.value).trim());
    if(!filled.length){
     // Default only new sets. Preserve existing scope on update and never mask an unknown header.
     if(!unknown&&!existing.length&&settings.mode!=='Update'&&(cols.length||!allCriterion(o.data.otherOrgFields)))
      missing.push({field,col:cols[0]?.col||'org:'+field.label});
     continue;
    }
    if(filled.length!==1||field.valuesError||!Array.isArray(field.values))continue;
    const {col,value,mode}=filled[0];
    if(mode!=='auto'||allCriterion(value))continue;
    let parts;try{parts=orgList(value,field);}catch{continue;}
    const mapped=parts.slice();
    for(const [j,part] of parts.entries()){
     if(allCriterion(part)||/^\s*(?:code|id|externalCode|crossSystemDataCode|externalId|key)\s*:/i.test(part))continue;
     try{matchOrgValue(field,part,mode);continue;}catch(e){if(e.code!=='ORG_VALUE_REVIEW')throw e;}
     const available=field.values.filter(v=>v.id&&v.label&&v.active!==false&&!v.deleted&&!v.archived&&(!Object.hasOwn(v,'available')||v.available===true));
     const exact=available.filter(v=>key(v.label)===key(part));
     const options=(exact.length?exact:available).map(v=>({id:v.id,name:v.label,label:v.crossSystemDataCode||v.externalCode||v.code||''}));
     if(!options.length)continue;
     const choice=ask(o,o,part,field.label+' (organization)',options);
     if(choice){
      mapped[j]='id:'+choice.id;
      (o.decisions??=[]).push({col,original:part,choice});
     }
    }
    if(mapped.some((x,i)=>x!==parts[i]))o.data[col]=JSON.stringify(mapped);
   }
   for(const {field,col} of missing){
    (o.decisions??=[]).push({col,original:o.data[col]??null,action:'DEFAULT_ALL',choice:{name:'All',id:field.id}});
    o.data[col]='All';
   }
  }
  for(const [col,v] of Object.entries(o.data||{})){
   if(!col.startsWith('org:')||!raw(v).trim()||allCriterion(v)||typeof v!=='string')continue;
   let field,mode;try{({field,mode}=orgColumn(col.slice(4),o.module==='access_groups'&&inv.publicGroupOrg?inv.publicGroupOrg:inv.org));}catch{continue;}
   if(o.module==='question_sets'&&mode!=='label')continue;
   if(!['auto','label'].includes(mode)||!Array.isArray(field.values)||Object.keys(o.data).some(k=>k!==col&&k.startsWith('org:')&&key(k.slice(4)).startsWith(key(field.label)+' ')))continue;
   const options=field.values.filter(x=>x.id&&key(x.label)===key(v)&&x.active!==false&&!x.deleted&&!x.archived&&x.available!==false).map(x=>({id:x.id,name:x.label,label:x.crossSystemDataCode||x.externalCode||x.code||x.id}));
   if(options.length<2)continue;
   const choice=ask(o,o,v,field.label+' (organization)',options);
   if(choice){if(mode==='label'){o.data['org:'+field.label+' [ID]']=choice.id;}else o.data[col]='id:'+choice.id;(o.decisions??=[]).push({col,original:v,choice});}
  }
  if(o.module!=='question_sets')continue;
  const current=bySet.get(key(o.name))||[];
  const refs=new Map();
  for(const a of o.assignments){
   const d=a.data,title=raw(d.title);
   if(raw(d.recordId).trim())continue; // never override an explicit identity
   const hits=[...(exact.get(title)||[])];
   // A set cell may contain the technical name or the display text from the master sheet.
   const master=directory.get(key(title));
   const direct=named.get(title);
   const candidate=direct?.size===1&&(masterNames.has(title)||hits.length===1)?title:
    !direct&&master?.size===1?[...master.keys()][0]:null;
   // Distinguish same-name questions by the wording in the set, never by list order.
   const eligible=candidate?[...(named.get(candidate)||[])].filter(i=>candidate===title||
    [live[i].label,live[i].defaultLabel].some(v=>v&&key(v)===key(title))):[];
   const unique=eligible.length===1?eligible[0]:
    !master?.size&&hits.length===1?hits[0]:undefined;
   if(unique!==undefined){
    const q=catalog[unique];
    if(byId.get(q.id)){
     if(q.name!==title||hits.length>1||named.get(q.name).size>1){
      (o.decisions??=[]).push({source:a.source,original:title,master:master?.get(q.name),choice:q});
      d.title=q.name;d.recordId=q.id;
      if(!refs.has(title))refs.set(title,new Set());refs.get(title).add(q.name);
     }
     continue;
    }
   }
   const conflict=master?.size&&(!candidate||!named.has(candidate)||!direct);

   if(!conflict&&hits.length===1&&named.get(catalog[hits[0]].name).size===1)continue;
   if(!conflict&&hits.length){
    const signature=JSON.stringify([title,d.type,d.size,d.selection,d.question,d.values,d.delimiter,d.currency,d.diversity]);
    if(!metadataResults.has(signature)){
     try{resolveSetReferences({assignments:[a]},inv);metadataResults.set(signature,true);}
     catch(e){if(e.code!=='QUESTION_IDENTITY_REVIEW')throw e;metadataResults.set(signature,false);}
    }
    if(metadataResults.get(signature))continue;
   }
   if(!hits.length&&selected.has('screening_questions')&&incoming.some(q=>q.name===title))continue;
   const suggestions=[...new Set([...Array.from(master?.keys()||[]).flatMap(n=>[...(named.get(n)||[])]),...(hits.length?hits:loose.get(normalize(title))||[])])];
   const existing=current.length===1?suggestions.filter(i=>current[0].questions?.some(q=>q.id===catalog[i].id)):[];
   const allowed=hits.length?[]:creates.flatMap((q,i)=>[q.name,q.label].some(x=>normalize(x)===normalize(title))?[i]:[]);
   const choice=ask(o,a,title,'Question',null,suggestions,existing,allowed);
   if(master)tasks.at(-1).workbookNames=[...master.keys()];
   if(!choice)continue;
   if(!choice.id)extra.add(choice.name);
   (o.decisions??=[]).push({source:a.source,original:title,choice});
   d.title=choice.name;if(choice.id)d.recordId=choice.id;
   if(!refs.has(title))refs.set(title,new Set());refs.get(title).add(choice.name);
  }
  if(o.omissions?.length){
   o.assignments=o.assignments.filter(a=>!omitted.has(a));
   const removed=new Set(o.omissions.map(x=>key(x.questionTitle)));
   o.omittedDependency=o.assignments.some(a=>[a.data.parent,a.data.child].some(x=>x&&removed.has(key(x))));
   if(!o.assignments.length)o.resolutionSkip=true;
  }
  for(const a of o.assignments)for(const k of ['parent','child']){
   const names=refs.get(a.data[k]);if(names?.size===1)a.data[k]=[...names][0];
  }
 }
 if(answers){
  check(answers.length===tasks.length,'RESOLUTION_INVALID','Decision count changed.');
  if(extra.size&&!selected.has('screening_questions')){
   const used=new Set(model.objects.filter(o=>!o.resolutionSkip).flatMap(o=>(o.decisions||[]).filter(d=>!d.choice.id).map(d=>d.choice.name)));
   model.objects=model.objects.filter(o=>o.module!=='screening_questions'||used.has(o.name));
   if(used.size)settings.modules.push('screening_questions');
  }
 }
 return {tasks,catalog,creates,target:settings.target?.label||settings.tenantId,mode:settings.mode,book:model.fingerprint};
}

function resolveSetReferences(o,inv,future=[],audit=[]){
 const names=new Map(),labels=new Map(),errors=[],refs=new Map();
 function add(map,key,q){if(!key)return;if(!map.has(key))map.set(key,[]);map.get(key).push(q);}
 for(const q of inv.questions){
  if(q.deleted||q.archived||q.active===false||q.scope!=='ORG_SPECIFIC')continue;
  add(names,q.name,q);
  for(const label of new Set([q.label,q.defaultLabel]))add(labels,label,q);
 }
 const planned=new Set(future.filter(q=>q.scope==='library'&&!q.invalid).map(q=>q.name));
 const assignments=o.assignments.map(a=>({...a,data:{...a.data}}));
 for(const a of assignments){
  const d=a.data,title=raw(d.title),id=raw(d.recordId).trim();
  if(!names.has(title)&&planned.has(title)&&!id)continue;
  const pool=[...new Set([...(names.get(title)||[]),...(labels.get(title)||[])])];
  let matches=id?pool.filter(q=>q.id===id||q.canonicalId===id):pool;
  if(matches.length>1&&!names.has(title)){
   matches=matches.filter(q=>{try{validateAssignment({...a},q);return true;}catch{return false;}});
  }
  const q=matches[0];
  if(matches.length!==1||!q?.id||!q.name||(!id&&names.get(q.name)?.length!==1)){
   const choices=pool.map(x=>x.name+' ['+x.id+']').join(', ');
   errors.push({source:a.source,title,message:'Row '+(a.source?.row??'?')+' — '+title+' — '+(pool.length?(id&&!matches.length?'Question ID mismatch. ':'No unique verified match. ')+'Candidates: '+choices:'No exact Screening name or text found.')});
   continue;
  }
  if(id)d.recordId=q.id;
  if(title!==q.name){
   add(refs,title,q);
   d.title=q.name;
   const binding={source:a.source,title,name:q.name,id:q.id,questionTitle:q.name,questionId:q.id};

   audit.push({...binding,category:'QUESTION_REFERENCE',action:'MATCHED_EXACT_TEXT',message:'Matched exact question text to '+q.name});
  }
 }
 if(errors.length)setCheck(false,errors.length===1&&errors[0].message.includes('Question ID mismatch.')?'ASSIGNMENT_ID_MISMATCH':'QUESTION_IDENTITY_REVIEW',errors.map(e=>e.message).join('\n'),{source:errors[0].source,questionTitle:errors[0].title});
 for(const {data:d} of assignments)for(const k of ['parent','child']){
  const hits=refs.get(d[k]);
  if(hits&&new Set(hits.map(q=>q.id)).size===1)d[k]=hits[0].name;
 }
 return {...o,assignments};
}
// Restrict only name-based lookups within this set. Preserve the full inventory for readback.
function setBindings(o){
 const ids=new Map();
 for(const {data,source} of o.assignments)if(data.recordId){
  const name=raw(data.title);
  if(!ids.has(name))ids.set(name,new Set());
  ids.get(name).add(data.recordId);
 }
 return q=>!ids.has(q.name)||ids.get(q.name).has(q.id);
}
function prepareSet(o,current,inv,allowMissing,future,audit,bound){
 const records=[...inv.questions,...(current?.questions||[])],byName=new Map();for(const q of records.filter(q=>q.scope==='ORG_SPECIFIC'&&bound(q))){if(!byName.has(raw(q.name)))byName.set(raw(q.name),[]);if(!byName.get(raw(q.name)).some(x=>x.id===q.id))byName.get(raw(q.name)).push(q);}
 const resolve=(name,id)=>{const actual=(byName.get(raw(name))||[]).filter(q=>!id||q.id===id);if(actual.length===1)return actual[0];const f=future.filter(q=>q.scope==='library'&&q.name===raw(name)&&!q.invalid);return allowMissing&&!actual.length&&f.length===1?{...f[0],id:null,canonicalId:'future:'+f[0].name}:null;};
 const childUse=new Map(),clean=[],seen=new Map();
 for(const a of o.assignments){const d=a.data;if(raw(d.branch).trim()&&boolean(d.branch,'branching')){const p=resolve(d.parent),c=resolve(d.child);setCheck(p&&c,'BRANCH_PARENT_NOT_VERIFIED','Both branching identities must resolve to assigned Screening questions.',{source:a.source});setCheck(p.type==='select'&&(p.selection||qView(p).selection)==='single'&&p.diversity!==true,'BRANCH_PARENT_TYPE','SAP Academy requires a single-select dropdown parent for branching.',{source:a.source,questionTitle:raw(d.parent),questionId:p.id});const edge={parent:identity(p),child:identity(c),trigger:raw(d.trigger)};const prior=childUse.get(edge.child);setCheck(!prior||stable(prior.edge)===stable(edge),'BRANCH_CHILD_DUPLICATE','A library child may occupy only one branch position in a set.',{source:a.source,questionTitle:raw(d.child),questionId:c.id,conflictingAssignment:prior});childUse.set(edge.child,{edge,source:a.source});}}
 for(const a of o.assignments){const d=a.data,q=resolve(d.title,d.recordId);try{validateAssignment(a,q?.scope==='library'?q:q);setCheck(q,'QUESTION_IDENTITY_REVIEW','Resolve one exact Screening question before assigning it.');if(raw(d.recordId).trim())setCheck([q.id,q.canonicalId].includes(raw(d.recordId)),'ASSIGNMENT_ID_MISMATCH','Supplied Question ID differs from the resolved system identity.');const id=identity(q),isChild=childUse.has(id),position=token(d.position||'auto');setCheck(['auto','root','branch','child'].includes(position),'ASSIGNMENT_POSITION','Position must be Root, Branch or Auto.');setCheck(!(position==='root'&&isChild),'ROOT_BRANCH_DUPLICATE','This question is explicitly Root and also assigned as a branching child.');setCheck(!['branch','child'].includes(position)||isChild,'ORPHAN_BRANCH_POSITION','A Branch position has no explicit parent/trigger relationship.');const old=current?baselineAssignments(current).find(x=>x.id===q.id):null;const semantic={required:raw(d.required).trim()?boolean(d.required,'required'):old?.required===true,visibleToAll:visibility(d.visibility)??(old?.visibleToAll===true),position:isChild?'branch':'root',branch:raw(d.branch).trim()?boolean(d.branch):false,parent:raw(d.parent).trim()?identity(resolve(d.parent)):null,child:raw(d.child).trim()?identity(resolve(d.child)):null,trigger:raw(d.trigger),knockout:raw(d.knockout).trim()?boolean(d.knockout):false,reasonId:raw(d.reasonId),emailSubject:raw(d.emailSubject),emailContent:raw(d.emailContent),delay:raw(d.delay).trim()?rejectionDelay(d.delay):null};const previous=seen.get(id);if(previous){setCheck(stable(previous.semantic)===stable(semantic),'DUPLICATE_ASSIGNMENT_CONFLICT','Repeated resolved question has conflicting attributes, position or branching/knockout settings.',{conflictingAssignment:{source:previous.source,attributes:previous.semantic},proposedAttributes:semantic});audit.push({category:'REDUNDANT_ASSIGNMENT',action:'DEDUPLICATED_EXACT_ASSIGNMENT',questionTitle:raw(d.title),questionId:q.id,canonicalQuestionId:id,source:a.source,retainedSource:previous.source,message:'Exactly redundant assignment removed; first occurrence and workbook order retained.'});continue;}seen.set(id,{semantic,source:a.source});clean.push(a);
 }catch(e){e.source=e.source||a.source;e.questionTitle=e.questionTitle||raw(d.title);e.questionId=e.questionId||q?.id||null;throw e;}}
 return {...o,assignments:clean};
}
function validateCompleteSet(payload,current,inv,allowMissing=false,future=[]){
 const catalog=new Map();for(const q of [...(current?.questions||[]),...inv.questions])if(q.scope==='ORG_SPECIFIC'&&q.id)catalog.set(q.id,q);
 const assigned=new Map(),canonical=new Map();for(const a of payload.questionAssignments){let q=a.unresolved?future.find(q=>q.name===a.unresolved&&q.scope==='library'):catalog.get(a.id);setCheck(q||allowMissing&&a.unresolved,'QUESTION_METADATA_UNAVAILABLE','Cannot validate an assigned existing question without its detail metadata.');const id=a.unresolved?'future:'+a.unresolved:identity(q);setCheck(id&&!canonical.has(id),'DUPLICATE_SYSTEM_QUESTION','A resolved library identity occurs more than once in the complete set, including retained assignments.',{questionId:a.id,questionTitle:q?.name});canonical.set(id,q);assigned.set(id,a);}
 setCheck(assigned.size>0&&assigned.size<=SET_LIMIT,'QUESTION_SET_LIMIT','A Question Set must contain 1–100 unique questions, including branch children and preserved assignments.');
 const parents=new Set(),children=new Map();for(const rule of payload.conditionalConfiguration?.rules||[]){const p=canonical.get(rule.questionCanonicalId);setCheck(p,'BRANCH_PARENT_NOT_ASSIGNED','Existing or proposed branch parent is not assigned.');setCheck(p.type==='select'&&qView(p).selection==='single'&&p.diversity!==true,'BRANCH_PARENT_TYPE','Existing and proposed branch parents must be single-select dropdowns.',{questionId:p.id,questionTitle:p.name});parents.add(rule.questionCanonicalId);const f=p.fields?.[0];setCheck(f&&rule.fieldName===f.name&&Array.isArray(rule.fieldValues)&&rule.fieldValues.length>0&&new Set(rule.fieldValues).size===rule.fieldValues.length&&rule.fieldValues.every(id=>f.values?.some(v=>v.id===id)),'BRANCH_TRIGGER_REVIEW','Branch trigger must resolve to a current answer identity.');setCheck(Array.isArray(rule.conditionalQuestionCanonicalIds)&&rule.conditionalQuestionCanonicalIds.length,'BRANCH_CHILD_MISSING','A branch needs at least one assigned child.');for(const child of rule.conditionalQuestionCanonicalIds){setCheck(canonical.has(child),'BRANCH_CHILD_NOT_ASSIGNED','An existing or proposed branch child is absent from assignments.');setCheck(!children.has(child),'BRANCH_CHILD_DUPLICATE','A library child appears more than once across branch positions.',{questionId:canonical.get(child)?.id});children.set(child,rule.questionCanonicalId);}}
 setCheck([...children.keys()].every(c=>!parents.has(c)),'BRANCH_DEPTH','Only one branching level is supported; cycles and parent/child reuse are invalid.');
 const knockout=payload.knockOutConfiguration,byQuestion=new Map();for(const rule of knockout?.rules||[]){const q=canonical.get(rule.questionCanonicalId);setCheck(q&&['radio','select'].includes(q.type)&&q.diversity!==true,'KNOCKOUT_QUESTION_REVIEW','Knockout requires an assigned non-Diversity Yes/No or dropdown question.');setCheck(!parents.has(rule.questionCanonicalId),'COMBINED_RULE_REVIEW','A branching parent cannot also have an inferred knockout operation.');const f=q.fields?.[0];setCheck(f&&rule.fieldName===f.name&&Array.isArray(rule.fieldValues)&&rule.fieldValues.length>0&&rule.fieldValues.every(id=>f.values?.some(v=>v.id===id)),'KNOCKOUT_TRIGGER_REVIEW','Knockout trigger must resolve to a current answer identity.');if(!byQuestion.has(q.id))byQuestion.set(q.id,new Set());for(const id of rule.fieldValues)byQuestion.get(q.id).add(id);setCheck(byQuestion.get(q.id).size<f.values.length,'KNOCKOUT_ALL_ANSWERS','At least one answer must remain non-knockout.',{questionId:q.id,questionTitle:q.name});}
 if((knockout?.rules||[]).length){setCheck(raw(knockout.rejectionReasonId).trim(),'KNOCKOUT_REASON_ID','Every set with knockout rules requires an explicit verified rejection reason ID.');const email=knockout.rejectionEmailConfiguration;if(email){setCheck(raw(email.emailSubject).trim()&&raw(email.emailContent).trim()&&raw(email.emailSendDelay).trim(),'KNOCKOUT_EMAIL_CONTENT','Requested rejection email needs subject, content and delay.');const preserved=stable(email)===stable((current?baselineKnockout(current):null)?.rejectionEmailConfiguration);setCheck(preserved||email.emailSendDelay==='ONE_HOUR','TENANT_DELAY_OPTIONS_UNVERIFIED','Two/five-day labels are documented, but their current authorized tenant values must be observed before new writes.');}}
 return payload;
}
function correction(code){if(/QUESTION_DEPENDENCY/.test(code||''))return 'Refresh the library, review the changed dependency/answer identities and re-analyze and approve this configuration. Preserve any reported inactive set ID.';if(/DUPLICATE|ROOT_BRANCH/.test(code||''))return 'Keep one assignment per resolved question/set identity; separate organization criteria or remove the redundant workbook configuration. Do not delete existing system records.';if(/OVERLAP/.test(code||''))return 'Review the conflicting set and provide distinct, explicit organizational criteria; do not remove criteria or assume matching precedence.';if(/BRANCH/.test(code||''))return 'Use a single-select dropdown parent, exact saved trigger and one unique child position at one level.';if(/KNOCKOUT|REJECTION|DELAY|EMAIL/.test(code||''))return 'Supply the approved reason ID and supported answer/email settings; capture authorized tenant options before using an unverified delay.';if(/LIMIT/.test(code||''))return 'Reduce the question count to 100 or request an administrator review of the 500-set limit for this advertisement type.';if(/DEPENDENCY|QUESTION_/.test(code||''))return 'Correct or create the missing exact Screening-library dependency, verify it, then reprocess this set.';if(/ACTIVATION/.test(code||''))return 'Preserve the reported inactive system ID, resolve the conflict and run a reviewed Update batch; never repeat creation blindly.';return 'Review the exact source row and existing configuration, correct the workbook and run Analyze before a new approved batch.';}
function reportDetails(op,inv,outcome,workbook){const o=op.object,e=op.expected||{},criteria=e.orgFieldCriteriaConfiguration?.matchingCriteria;return {workbook:workbook||'',worksheet:outcome.source?.sheet||o.source.sheet,sourceRow:outcome.source?.row||o.source.row,questionSetName:o.name,existingSystemId:op.baseline?.id||null,existingConfiguration:op.baseline?{...configurationRef(op.baseline),questions:(op.baseline.questions||[]).map(q=>({id:q.id,canonicalId:q.canonicalId,title:q.name,required:q.required,visibleToAll:q.visibleToAll})),conditionalConfiguration:op.baseline.conditionalConfiguration,knockoutConfiguration:op.baseline.knockoutConfiguration}:null,systemId:outcome.recordId||op.baseline?.id||null,jobAdType:e.jobAdType||raw(o.data.jobAdType).toUpperCase(),organization:criteria?Object.entries(criteria).map(([id,v])=>{const f=inv.org.find(f=>f.criteriaKey===id);return {fieldId:id,field:f?.label||id,all:v.everyValueSupported,valueIds:v.ids,values:v.ids.map(id=>(f?loadedValues(f):[]).find(x=>x.id===id)?.label||id)};}):Object.entries(o.data).filter(([k])=>k.startsWith('org:')).map(([field,values])=>({field:field.slice(4),requested:values})),questions:o.assignments.map(a=>{const q=inv.questions.find(q=>q.scope==='ORG_SPECIFIC'&&q.name===raw(a.data.title));return {title:raw(a.data.title),id:q?.id||null,canonicalId:identity(q),source:a.source,required:a.data.required,visibility:a.data.visibility,position:a.data.position||'Auto'};}),questionTitle:outcome.questionTitle||op.questionTitle||null,questionId:outcome.questionId||op.questionId||null,errorCategory:outcome.code||null,reason:outcome.message||'',conflictingConfiguration:outcome.conflictingConfiguration||op.conflictingConfiguration||null,conflictingAssignment:outcome.conflictingAssignment||op.conflictingAssignment||null,proposedAttributes:outcome.proposedAttributes||op.proposedAttributes||null,action:outcome.action||(/EXISTING/.test(outcome.status)?'NO_WRITE_ALREADY_EXISTING':/UNCONFIRMED/.test(outcome.status)?'HALT_AND_RECONCILE':/ACTIVATION_FAILED|CREATED_INACTIVE/.test(outcome.status)?'PRESERVE_INACTIVE_SKIP_ACTIVATION':/VERIFIED$/.test(outcome.status)?outcome.status:'SKIP_AFFECTED_SET'),suggestedCorrection:correction(outcome.code),creationStatus:outcome.creationStatus||(op.baseline?'EXISTING':outcome.recordId?'CREATED':'NOT_CREATED'),verificationStatus:outcome.verificationStatus||(/VERIFIED$/.test(outcome.status)||['CREATED_INACTIVE','ACTIVATION_FAILED'].includes(outcome.status)?'VERIFIED':'NOT_VERIFIED'),activationStatus:outcome.activationStatus||(/EXISTING|VERIFIED$/.test(outcome.status)?(e.active?'ACTIVE':'INACTIVE'):'NOT_ATTEMPTED'),notices:(op.notices||[]).map(n=>{if(['QUESTION_SKIPPED','INACTIVE_ORG_OVERLAP'].includes(n.category))return n;const q=inv.questions.find(q=>q.scope==='ORG_SPECIFIC'&&(n.questionId?q.id===n.questionId:q.name===n.questionTitle));return {...n,questionId:q?.id||n.questionId,canonicalQuestionId:identity(q)||n.canonicalQuestionId};})};}

function baselineAssignments(v){const a=v.questionAssignments,b=v.questions,hasA=a!==undefined,hasB=b!==undefined;check(hasA||hasB,'ASSIGNMENT_METADATA_MISSING','Persisted assignment inventory is missing; refusing to infer an empty set.');check(!hasA||Array.isArray(a),'ASSIGNMENT_SCHEMA','Persisted questionAssignments metadata is not an array.');check(!hasB||Array.isArray(b),'ASSIGNMENT_SCHEMA','Persisted questions metadata is not an array.');const view=xs=>xs.map(q=>{check(q&&q.id&&typeof q.required==='boolean'&&typeof q.visibleToAll==='boolean','ASSIGNMENT_METADATA_MISSING','Persisted assignment identity/Required/visibility metadata is incomplete.');return {id:q.id,required:q.required,visibleToAll:q.visibleToAll};});const out=view(hasA?a:b);if(hasA&&hasB)check(stable(out)===stable(view(b)),'ASSIGNMENT_SCHEMA_CONFLICT','Persisted assignment representations disagree.');return out;}
function baselineKnockout(v){const a=v.knockOutConfiguration,b=v.knockoutConfiguration,hasA=a!==undefined,hasB=b!==undefined;if(hasA&&hasB)check(stable(a)===stable(b),'KNOCKOUT_SCHEMA_CONFLICT','Persisted knockout representations disagree.');const out=hasA?a:hasB?b:null;check(out===null||typeof out==='object'&&!Array.isArray(out),'KNOCKOUT_SCHEMA','Persisted knockout metadata must be an object or null.');return out;}
function buildSet(o,current,inv,allowMissing=false,futureQuestions=[],audit=[]){
 o=resolveSetReferences(o,inv,allowMissing?futureQuestions:[],audit);
 const bound=setBindings(o);
 o=prepareSet(o,current,inv,allowMissing,futureQuestions,audit,bound);
 const d=o.data,existing=current||{},old=current?baselineAssignments(existing):[];
 const assignments=clone(old),index=new Map(assignments.map((a,i)=>[a.id,i])),byTitle=new Map();
 for(const q of inv.questions.filter(q=>q.scope==='ORG_SPECIFIC'&&bound(q))){const k=raw(q.name);if(!byTitle.has(k))byTitle.set(k,[]);byTitle.get(k).push(q);}
 const wanted=[],titles=new Set(),bindings=new Set();for(const a of o.assignments){const name=raw(a.data.title),binding=JSON.stringify([name,a.data.recordId]);check(!bindings.has(binding),'DUPLICATE_ASSIGNMENT','Question assigned twice within the set.');bindings.add(binding);titles.add(name);const requestedRequired=raw(a.data.required).trim()?boolean(a.data.required,'required'):null,requestedVisibility=visibility(a.data.visibility);const qs=(byTitle.get(name)||[]).filter(q=>!a.data.recordId||q.id===a.data.recordId),future=futureQuestions.filter(q=>q.scope==='library'&&q.name===name&&!q.invalid);validateAssignment(a,qs.length===1?qs[0]:future.length===1?future[0]:null);if(allowMissing&&qs.length===0){wanted.push({unresolved:name,required:requestedRequired??false,visibleToAll:requestedVisibility??false});continue;}check(qs.length===1,'QUESTION_IDENTITY_REVIEW','Set assignment needs one exact scoped technical question name: '+a.data.title);const q=qs[0];let required=requestedRequired??(index.has(q.id)?assignments[index.get(q.id)].required:false);let visible=requestedVisibility;if(visible===null)visible=index.has(q.id)?assignments[index.get(q.id)].visibleToAll:false;const entry={id:q.id,required,visibleToAll:visible};check(!wanted.some(x=>x.id===q.id),'DUPLICATE_ASSIGNMENT','Question assigned twice within the set.');wanted.push(entry);}
 // Workbook order leads; existing assignments omitted from the workbook retain relative order afterwards.
 const merged=wanted.concat(assignments.filter(a=>!wanted.some(w=>w.id===a.id)));
 let ad=raw(d.jobAdType).trim()?token(d.jobAdType):token(existing.jobAdType);if(ad==='external')ad='public';check(['public','internal'].includes(ad),'JOB_AD_TYPE_REVIEW','Specify Public or Internal job ad type.');
 const criteria=resolveCriteria(d,inv.org,existing.orgFieldCriteriaConfiguration?.matchingCriteria);
 const payload={name:o.name,active:raw(d.active).trim()?boolean(d.active,'active'):current?current.active:false,applicantPicturesEnabled:raw(d.pictures).trim()?boolean(d.pictures):current?current.applicantPicturesEnabled:false,jobAdType:ad.toUpperCase(),orgFieldCriteriaConfiguration:{matchingCriteria:criteria},questionAssignments:merged,conditionalConfiguration:clone(existing.conditionalConfiguration||null),knockOutConfiguration:clone(baselineKnockout(existing))};
 if(current&&current.modifiedAt)payload.modifiedAt=current.modifiedAt;
 const logicalQuestion=(name,id)=>{const actual=(byTitle.get(raw(name))||[]).filter(q=>!id||q.id===id);if(actual.length===1)return actual[0];const future=futureQuestions.filter(q=>q.scope==='library'&&q.name===raw(name)&&!q.invalid);return future.length===1?{...future[0],diversity:future[0].diversity,name:future[0].name}:null;};
 const triggerExists=(q,label)=>q?.fields?.[0]?.values?.some(v=>v.label===label)||(q?.type==='radio'&&['Yes','No'].includes(label))||(q?.answers||[]).includes(label);
 const branchEdges=o.assignments.filter(a=>raw(a.data.branch).trim()&&boolean(a.data.branch)).map(a=>[raw(a.data.parent),raw(a.data.child)]);const branchParents=new Set(branchEdges.map(e=>e[0]));check(branchEdges.every(e=>!branchParents.has(e[1])),'BRANCH_DEPTH','Only single-level branching is enabled.');const childParents=new Map();for(const [parent,child] of branchEdges){check(!childParents.has(child)||childParents.get(child)===parent,'BRANCH_MULTIPLE_PARENTS','A child question has more than one parent.');childParents.set(child,parent);}
 const rules=[],knockoutRules=[];let rejection=null;for(const a of o.assignments){const ad=a.data;check(!(raw(ad.knockout).trim()&&boolean(ad.knockout)&&raw(ad.branch).trim()&&boolean(ad.branch)),'COMBINED_RULE_REVIEW','A question cannot receive inferred combined branching and knockout behavior. Review the exact vendor contract.');if(raw(ad.knockout).trim()&&boolean(ad.knockout)){
   const semantic=logicalQuestion(ad.title,ad.recordId);check(semantic&&['radio','select'].includes(semantic.type)&&semantic.diversity!==true,'KNOCKOUT_QUESTION_REVIEW','Knockout requires one exact supported non-Diversity question.');check(triggerExists(semantic,raw(ad.trigger)),'KNOCKOUT_TRIGGER_REVIEW','Specify an exact Trigger Answer; No is not inferred.');
   check(raw(ad.reasonId).trim(),'KNOCKOUT_REASON_ID','Supply the authorized Rejection Reason ID. Display labels are not guessed.');
   const qs=(byTitle.get(raw(ad.title))||[]).filter(q=>!ad.recordId||q.id===ad.recordId);check(qs.length===1||allowMissing&&qs.length===0,'KNOCKOUT_QUESTION_REVIEW','Knockout requires one exact supported question identity.');const q=qs[0],f=q?.fields?.[0],vs=(f?.values||[]).filter(v=>v.label===raw(ad.trigger));
   if(q)check(vs.length===1&&f.name&&q.canonicalId,'KNOCKOUT_TRIGGER_REVIEW','Specify an exact Trigger Answer; No is not inferred.');
   check(raw(ad.reasonId).trim(),'KNOCKOUT_REASON_ID','Supply the authorized Rejection Reason ID. Display labels are not guessed.');
   const next={rejectionReasonId:raw(ad.reasonId)};
   if(raw(ad.email).trim()||raw(ad.emailSubject).trim()||raw(ad.emailContent).trim()){
    check(raw(ad.emailSubject).trim()&&raw(ad.emailContent).trim(),'KNOCKOUT_EMAIL_CONTENT','Template name alone is insufficient; supply approved Rejection Email Subject and Rejection Email Content.');
    const delay=rejectionDelay(ad.delay);check(delay==='ONE_HOUR','TENANT_DELAY_OPTIONS_UNVERIFIED','SAP documents 2 days and 5 days, but their current authorized tenant labels/values have not been verified. No enum is guessed.');
    next.rejectionEmailConfiguration={emailSubject:raw(ad.emailSubject),emailContent:raw(ad.emailContent),emailSendDelay:'ONE_HOUR'};
   }else check(!raw(ad.delay).trim(),'KNOCKOUT_DELAY_REVIEW','A rejection delay without approved email content is ambiguous.');
   check(!rejection||stable(rejection)===stable(next),'KNOCKOUT_SET_CONFLICT','All knockout rules in a set must agree on rejection configuration.');rejection=next;if(q)knockoutRules.push({questionCanonicalId:q.canonicalId,fieldName:f.name,fieldValues:[vs[0].id]});
  }if(raw(ad.branch).trim()&&boolean(ad.branch)){
   check(ad.parent&&ad.child&&raw(ad.trigger).trim(),'BRANCH_IDENTITY_REVIEW','Use exact Parent Question Name, Trigger Answer and Child Question Name columns; free-form relationship prose is not inferred.');
   const semanticParent=logicalQuestion(ad.parent),semanticChild=logicalQuestion(ad.child);check(semanticParent&&semanticChild,'BRANCH_PARENT_NOT_VERIFIED','Branch identities are ambiguous.');check(semanticParent.type==='select'&&(semanticParent.selection||qView(semanticParent).selection)==='single'&&semanticParent.diversity!==true,'BRANCH_PARENT_TYPE','Branch parent type or Diversity is unsupported.');check(titles.has(raw(ad.parent))&&titles.has(raw(ad.child)),'BRANCH_ASSIGNMENT','Parent and child must both be assigned.');check(triggerExists(semanticParent,raw(ad.trigger)),'BRANCH_TRIGGER_REVIEW','Trigger answer is not an exact supported parent answer.');
   const p=byTitle.get(raw(ad.parent))||[],c=byTitle.get(raw(ad.child))||[];if(allowMissing&&(!p.length||!c.length))continue;check(p.length===1&&c.length===1,'BRANCH_PARENT_NOT_VERIFIED','Branch identities are ambiguous.');const f=p[0].fields?.[0];const vs=(f?.values||[]).filter(v=>v.label===raw(ad.trigger));check(vs.length===1&&f.name&&p[0].canonicalId&&c[0].canonicalId,'BRANCH_TRIGGER_REVIEW','Resolve one exact triggering answer and canonical identities.');rules.push({questionCanonicalId:p[0].canonicalId,fieldName:f.name,fieldValues:[vs[0].id],conditionalQuestionCanonicalIds:[c[0].canonicalId]});
  }}
 if(rules.length){const parents=new Set(rules.map(x=>x.questionCanonicalId));check(rules.every(x=>x.conditionalQuestionCanonicalIds.every(id=>!parents.has(id))),'BRANCH_DEPTH','Only independently evidenced single-level dependencies are enabled.');const oldRules=payload.conditionalConfiguration?.rules||[];payload.conditionalConfiguration={rules:oldRules.concat(rules.filter(x=>!oldRules.some(y=>stable(x)===stable(y))))};}
 if(knockoutRules.length){const old=normalizeRules(payload.knockOutConfiguration);if(old){const oldConfig={...old};delete oldConfig.rules;check(stable(oldConfig)===stable(rejection),'KNOCKOUT_EXISTING_CONFLICT','Existing rejection configuration differs. Changing it requires an explicit separately reviewed plan.');}payload.knockOutConfiguration={...rejection,rules:(old?.rules||[]).concat(knockoutRules.filter(x=>!(old?.rules||[]).some(y=>stable(x)===stable(y))))};}
 return validateCompleteSet(payload,current,inv,allowMissing,futureQuestions);
}
function overlap(a,b){if(raw(a.jobAdType).toUpperCase()!==raw(b.jobAdType).toUpperCase()||b.defaultSet||b.active!==true)return false;const x=a.orgFieldCriteriaConfiguration?.matchingCriteria,y=b.orgFieldCriteriaConfiguration?.matchingCriteria;if(!x||!y)return true;return [...new Set([...Object.keys(x),...Object.keys(y)])].every(k=>!x[k]||!y[k]||x[k].everyValueSupported||y[k].everyValueSupported||x[k].ids.some(id=>y[k].ids.includes(id)));}

// Captured browser creation returns complete criteria; independent inventory verifies identity only.
function groupPayload(o,fields,audit){
 check(Array.isArray(fields)&&fields.length>0,'GROUP_FIELDS','Active organization fields are required.');
 check(fields.every(f=>f.active===true&&typeof f.id==='string'&&typeof f.criteriaKey==='string'&&f.criteriaKey),'GROUP_FIELD_SCHEMA','Every active field requires an identity and criteria key.');
 check(new Set(fields.map(f=>f.criteriaKey)).size===fields.length,'GROUP_FIELD_SCHEMA','Several fields share a criteria identity.');
 const criteria=resolveCriteria(o.data,fields,null,audit),include={};
 for(const [id,v] of Object.entries(criteria)){check(v.everyValueSupported||v.ids.length>0,'EMPTY_GROUP_CRITERION','Restricted criteria require at least one resolved value.');include[id]={all:v.everyValueSupported,values:v.ids};}
 check(Object.values(include).some(v=>!v.all),'UNRESTRICTED_ACCESS_GROUP','All criteria are unrestricted; no permission broadening is approved.');
 return {name:o.name,description:raw(o.data.description),criteria:{include:[include]}};
}
function planAdditional(op,inv){const o=op.object;
 if(o.module==='application_fields'){
  op.criteriaResolution=[];op.expected={name:o.name,...o.normalized,criteria:additionalCriteria(o,inv.org,op.criteriaResolution)};
  op.code='APPLICATION_FIELD_SAVE_CONTRACT';op.message='Application field workbook and organization criteria validated. Inventory, exact standard-field identity, editor save and independent readback were not captured; no writes.';
 }else if(o.module==='communication_templates'){
  const n=o.normalized;const type=n.type==='Generic message'?'NORMAL_MESSAGE':n.type;
  check(inv.communicationTypes.includes(type),'COMMUNICATION_TYPE_REVIEW','Template type is not in the captured tenant dictionary.');
  const req=inv.communicationRequiredMerge[type];check(Array.isArray(req)&&req.every(x=>typeof x==='string'),'COMMUNICATION_MERGE_SCHEMA','Required merge-field contract missing for this type.');
  for(const v of n.variants)check(req.every(x=>v.body.includes(x)||v.subject.includes(x)),'COMMUNICATION_REQUIRED_MERGE','Missing required merge field for '+v.locale+': '+req.filter(x=>!v.body.includes(x)&&!v.subject.includes(x)).join(', '));
  const matches=inv.communicationTemplates.filter(t=>key(t.name)===key(o.name));check(matches.length<=1,'DUPLICATE_CONFLICT','Multiple communication templates share the requested name.');op.baseline=matches[0]||null;op.operation=op.baseline?'UPDATE':'CREATE';if(op.baseline)check(op.baseline.type===type,'COMMUNICATION_TYPE_CONFLICT','Existing template name has a different type.');
  op.criteriaResolution=[];op.expected={name:o.name,...n,type,criteria:additionalCriteria(o,inv.org,op.criteriaResolution),requiredMergeFields:req,localeInventoryNotice:n.variants.filter(v=>!inv.communicationLanguages.includes(v.locale)).map(v=>v.locale)};
  op.message='Email template preflight complete; create and independent list content/criteria verification available for eligible generic single-language templates.';
 }else if(o.module==='access_groups'){
  const matches=(inv.groups||[]).filter(g=>key(g.name)===key(o.name));check(matches.length<=1,'DUPLICATE_CONFLICT','Multiple existing Access Groups share the requested name.');op.baseline=matches[0]||null;op.operation=op.baseline?'UPDATE':'CREATE';op.criteriaResolution=[];op.expected=inv.publicGroupOrg?publicGroupPayload(o,inv.publicGroupOrg,op.criteriaResolution):groupPayload(o,inv.org,op.criteriaResolution);
  op.message='Eligible for exact tenant-scoped group write and independent detail criteria verification.';
 }else if(o.module==='job_specific_sets'){
  check(o.assignments.length>0,'MISSING_QUESTION','Provide at least one Job-Specific Question assignment.');
  const seen=new Map();for(const a of o.assignments){check(!a.invalid,'SOURCE_INVALID','A Job-Specific assignment source is invalid.');const d=a.data;disposition(a,['setName','title','scope','required','position']);check(!raw(d.scope).trim()||scope(d.scope)==='job_specific','SET_SCOPE_CONFLICT','Job-Specific Set assignments must use Job-Specific scope.');if(raw(d.required).trim())boolean(d.required,'required');if(raw(d.position).trim())check(/^\d+$/.test(raw(d.position))&&Number(d.position)>0,'POSITION_REVIEW','Question position must be a positive integer.');const k=key(d.title);check(!seen.has(k),'DUPLICATE_ASSIGNMENT_CONFLICT','Repeated Job-Specific assignment needs a verified canonical identity and settings review.');seen.set(k,a);}
  op.expected={name:o.name,scope:'JOB_SPECIFIC',assignments:o.assignments.map(a=>({title:raw(a.data.title),required:raw(a.data.required).trim()?boolean(a.data.required,'required'):null,position:raw(a.data.position).trim()?Number(a.data.position):null,source:a.source}))};op.code='JOB_SPECIFIC_SET_CONTRACT';op.message='Job-Specific Set inventory, save and association-readback contracts are not captured. Screening Set endpoints will not be reused.';
 }else{op.expected={name:o.name,document:o.document,language:raw(o.data.language),availability:raw(o.data.availability),dateFormat:raw(o.data.dateFormat),organization:Object.fromEntries(Object.entries(o.data).filter(([k])=>k.startsWith('org:'))),mergeFields:o.mergeFields};op.code='OFFER_TEMPLATE_CONTRACT';op.message='Document validated locally. Settings Offer Template inventory, upload/save, metadata and independent download/readback contracts are missing. Candidate offer APIs do not configure templates.';}
}
function additionalReport(op,workbook){return {workbook:raw(workbook).split(/[\\/]/).pop(),worksheet:op.object.source.sheet,sourceRow:op.object.source.row,name:op.name,existingSystemId:op.baseline?.id||null,reason:op.message,errorCategory:op.code,action:'SKIP_AFFECTED_CONFIGURATION',suggestedCorrection:op.message,creationStatus:op.baseline?'EXISTING':'NOT_CREATED',verificationStatus:'NOT_VERIFIED',activationStatus:'NOT_ATTEMPTED',capabilityGate:true,expected:op.expected,criteriaResolution:op.criteriaResolution||null};}

function executionBinding(settings){return {mode:settings.mode,modules:[...settings.modules].sort(),tenantId:settings.tenantId||'',target:settings.target||null,internalApproved:settings.internalApproved===true,...(settings.publicApi?{publicApi:true,apiAuthorized:settings.apiAuthorized===true}:{})};}
function plan(model,inv,settings){const ops=[];for(const o of model.objects.filter(o=>settings.modules.includes(o.module))){let op={object:o,key:o.key,module:o.module,name:o.name,status:'READY',operation:'CREATE',baseline:null};try{
 if(o.omissions?.length)op.notices=o.omissions.slice();
 check(!o.resolutionSkip,'USER_SKIPPED',o.omissions?.length&&!o.assignments.length?'No questions remain after skipping workbook rows.':'Skipped entire item during workbook resolution.');
 check(!o.omittedDependency,'SKIPPED_BRANCH_REFERENCE','A remaining branch references a skipped question. Resolve or omit the related branch before saving.');check(!o.invalid,o.validation?.code||'SOURCE_INVALID',o.validation?.message||'Source rows contain unresolved validation issues.');if(o.standard){op.status='STANDARD_NOT_CREATED';ops.push(op);continue;}
 if(o.module==='access_groups'&&publicGroupSelected(settings)){planAdditional(op,inv);check(settings.tenantId&&settings.apiAuthorized===true,'PUBLIC_TENANT_AUTH','Confirm the authenticated company and authorized API route.');op.verificationContract='PUBLIC_INDEPENDENT_DETAIL';if(op.baseline){publicGroupScope(op.baseline);check(op.baseline.name===op.name,'GROUP_NAME_CHANGE','Implicit rename is not supported.');if(publicGroupMatch(op.baseline,op.expected))op.status='EXISTING_VERIFIED';else check(settings.mode!=='Create','DUPLICATE_CONFLICT','Existing group differs; use Update.');}else check(settings.mode!=='Update','ACCESS_GROUP_CREATE_MODE','Update does not create missing groups.');ops.push(op);continue;}
 if(o.module==='access_groups'){planAdditional(op,inv);check(settings.mode==='Analyze'||settings.mode==='Create'||settings.mode==='Update','ACCESS_GROUP_CREATE_MODE','Choose an explicit access-group operation.');if(settings.mode!=='Analyze')check(settings.tenantId&&settings.internalApproved===true,'ACCESS_GROUP_TENANT_ID','An authorized exact tenant ID is required for Access Group writes.');op.verificationContract='INDEPENDENT_DETAIL';
  if(op.baseline){check(op.baseline.criteria,'ACCESS_GROUP_UPDATE_CONTRACT','Existing group detail must be retrieved independently before update.');check(op.baseline.name===op.name,'GROUP_NAME_CHANGE','Existing group name differs exactly; implicit rename is not supported.');groupScope(op.baseline,settings.tenantId);if(groupMatch(op.baseline,op.expected,settings.tenantId))op.status='EXISTING_VERIFIED';else check(settings.mode!=='Create','DUPLICATE_CONFLICT','Existing group differs; use Update mode with a fresh approved plan.');}else check(settings.mode!=='Update','ACCESS_GROUP_CREATE_MODE','Update mode will not create a missing group.');
  ops.push(op);continue;}
 if(o.module==='communication_templates'){planAdditional(op,inv);const n=op.expected;check(n.type==='NORMAL_MESSAGE','COMMUNICATION_TYPE_SAVE_CONTRACT','Only generic email message creation has a captured save contract.');check(n.variants.length===1,'COMMUNICATION_MULTILINGUAL_SAVE_CONTRACT','Multiple language creation requires an observed localeVariants save structure.');check(inv.communicationLanguages.includes(n.variants[0].locale),'COMMUNICATION_LOCALE_SAVE_CONTRACT','Locale must appear in the current tenant language inventory.');op.payload=communicationPayload(op,inv);op.verificationContract='INDEPENDENT_TEMPLATE_LIST';if(settings.mode!=='Analyze')check(settings.tenantId&&settings.internalApproved===true,'COMMUNICATION_TENANT_ID','An authorized exact tenant ID is required to create email templates.');if(op.baseline){if(op.baseline.configuration&&settings.tenantId&&communicationMatch(op.baseline.configuration,op.payload,settings.tenantId))op.status='EXISTING_VERIFIED';else throw new Review('COMMUNICATION_UPDATE_CONTRACT','Existing template preserved; no captured update route or matching full readback.');}else check(settings.mode!=='Update','COMMUNICATION_UPDATE_CONTRACT','Template Update mode is not supported. Use Create for a new template.');ops.push(op);continue;}
 if(GATED.includes(o.module)){planAdditional(op,inv);throw new Review(op.code,op.message);}
 const all=o.module==='question_sets'?inv.sets:inv.questions.filter(q=>q.scope===SCOPE[o.scope]);const found=all.filter(q=>key(q.name)===key(o.name));check(found.length<=1,'DUPLICATE_CONFLICT','Multiple existing records have the same scoped identity.',{conflictingConfiguration:found.map(configurationRef)});const current=found[0];op.baseline=current?clone(current):null;op.operation=current?'UPDATE':'CREATE';
 if(o.module==='screening_questions'||o.module==='job_specific_questions'){
  if(o.type==='currency')currency(o.currency,inv.currencies);
  if(current&&matchQ(o,current).ok)op.status='EXISTING_VERIFIED';else if(current&&settings.mode==='Create')throw new Review('DUPLICATE_CONFLICT','Existing configuration differs; Create mode does not update.');
  if(current&&o.type==='select')check((current.fields?.[0]?.values||[]).length<=o.answers.length,'ANSWER_REMOVAL_CONTRACT','Removing existing answer options requires a verified removal control.');
 }else if(o.module==='question_sets'){op.notices??=[];op.expected=buildSet(o,current,inv,true,model.objects,op.notices);const unresolved=op.expected.questionAssignments.filter(a=>a.unresolved);for(const a of unresolved)check(model.objects.some(q=>q.scope==='library'&&!q.invalid&&q.name===a.unresolved),'MISSING_QUESTION','No valid incoming or existing question for '+a.unresolved);const conflict=current&&equivalent(op.expected,current,o.module)?null:setWriteConflict(op.expected,inv.sets,current,op.notices,o.source);if(conflict)throw new Review(conflict.code,conflict.message,conflict);}
 if(current&&op.expected&&equivalent(op.expected,current,o.module))op.status='EXISTING_VERIFIED';else if(current&&op.status==='READY'&&settings.mode==='Create')throw new Review('DUPLICATE_CONFLICT','Existing configuration differs; select Update mode after review.');
 }catch(e){op.status=/DUPLICATE/.test(e.code||'')?'DUPLICATE_SKIPPED':/CONFLICT|OVERLAP/.test(e.code||'')?'CONFLICT':'REVIEW_REQUIRED';op.code=e.code||'PREFLIGHT';op.message=e.message;for(const k of ['conflictingConfiguration','conflictingAssignment','proposedAttributes','questionTitle','questionId','source'])if(e[k]!==undefined)op[k]=e[k];}
 ops.push(op);}
 const creates=new Set(ops.filter(o=>o.status==='READY'&&o.module==='screening_questions').map(o=>o.name));for(const op of ops.filter(o=>o.module==='question_sets'&&o.status==='READY'))for(const a of op.expected.questionAssignments.filter(a=>a.unresolved))if(!creates.has(a.unresolved)){op.status='REVIEW_REQUIRED';op.code='DEPENDENCY_BLOCKED';op.message='Referenced incoming question is not eligible for execution.';}
 ops.sort((a,b)=>({screening_questions:0,job_specific_questions:1,question_sets:2,job_specific_sets:3,access_groups:4,offer_templates:5,application_fields:6,communication_templates:7}[a.module]-{screening_questions:0,job_specific_questions:1,question_sets:2,job_specific_sets:3,access_groups:4,offer_templates:5,application_fields:6,communication_templates:7}[b.module]));
 const reserved=[],counts=new Map(['PUBLIC','INTERNAL'].map(t=>[t,inv.sets.filter(s=>s.jobAdType===t).length]));
 for(const op of ops.filter(op=>op.module==='question_sets'&&op.status==='READY')){const conflict=setWriteConflict(op.expected,reserved.map(p=>({...p.expected,id:p.key,name:p.name,defaultSet:false})),op.baseline,op.notices,op.object.source);if(conflict){op.status=conflict.code==='DUPLICATE_ORG_ASSIGNMENT'?'DUPLICATE_SKIPPED':'CONFLICT';op.code=conflict.code==='POTENTIAL_ORG_OVERLAP'?'INCOMING_ORG_OVERLAP':conflict.code;op.message=conflict.message;op.conflictingConfiguration=conflict.conflictingConfiguration;continue;}const type=op.expected.jobAdType;if(!op.baseline&&(counts.get(type)||0)>=SETS_PER_TYPE){op.status='REVIEW_REQUIRED';op.code='QUESTION_SET_TYPE_LIMIT';op.message='SAP Academy permits at most 500 sets per Public/Internal advertisement type; existing and ready incoming sets are counted.';continue;}reserved.push(op);if(!op.baseline)counts.set(type,(counts.get(type)||0)+1);}
 for(const op of ops){if(GATED.includes(op.module))op.report=additionalReport(op,model.source);if(['access_groups','communication_templates'].includes(op.module))op.report=writeModuleReport(op,model.source);if(op.module==='question_sets')op.report=reportDetails(op,inv,{status:op.status,code:op.code,message:op.message,source:op.source},raw(model.source).split(/[\\/]/).pop());op.fingerprint=hash(op);}
 return {version:VERSION,workbookFingerprint:model.fingerprint,workbookName:raw(model.source).split(/[\\/]/).pop(),ops,executionBinding:executionBinding(settings),fingerprint:hash({operations:ops.map(o=>o.fingerprint),executionBinding:executionBinding(settings)}),issues:(model.issues||[]).filter(i=>{if(settings.modules.length!==1||settings.modules[0]!=='question_sets')return true;return !['UNRECOGNIZED_WORKSHEET','DUPLICATE_HEADER'].includes(i.code)||model.objects.some(x=>x.module==='question_sets'&&x.source?.sheet===i.source?.sheet)||/question.*set/i.test(i.source?.sheet||'')||i.kind==='sets';})};}
function setView(v){return {name:v.name,active:v.active,applicantPicturesEnabled:v.applicantPicturesEnabled,jobAdType:v.jobAdType,orgFieldCriteriaConfiguration:canonicalCriteria(v),questionAssignments:baselineAssignments(v),conditionalConfiguration:normalizeRules(v.conditionalConfiguration),knockOutConfiguration:normalizeRules(baselineKnockout(v))};}
function normalizeRules(v){if(!v)return null;const c=clone(v);for(const r of c.rules||[]){delete r.questionId;delete r.conditionalQuestionIds;}return c;}
function equivalent(expected,current,module){if(module!=='question_sets')return false;const actual=setView(current);if(expected.questionAssignments?.some(a=>a.unresolved&&!a.id))return false;return stable(setView(expected))===stable(actual);}
function freshOrganization(op,inv,expected,r){const fields=inv.org;const current=list(r('GET','/backoffice/web/criteria/fields?includeInactive=true&useLegacyCriteriaKeys=true&providePermittedInfo=false',null,'fresh-organization-fields'),'Fresh organization fields').filter(f=>f.active===true);const criteria=expected.orgFieldCriteriaConfiguration.matchingCriteria;
 for(const f of current)check(Object.hasOwn(criteria,f.criteriaKey),'STALE_ORG_METADATA','A required active organization field was added after planning.');
 for(const [id,v] of Object.entries(criteria)){const found=current.filter(f=>f.criteriaKey===id),original=fields.find(f=>f.criteriaKey===id);check(found.length===1&&original&&found[0].label===original.label&&found[0].id===original.id,'STALE_ORG_METADATA','An organization field identity/label/active state changed.');if(!v.ids.length)continue;
  if(original.valuesError?.code==='ORG_CURSOR_CONTRACT'&&Array.isArray(original.searchResults)){const labels=organizationSearchLabels(op.object.data,current,found[0]);check(labels,'STALE_ORG_VALUE','Approved targeted criteria no longer have explicit label evidence.');found[0].values=null;found[0].valuesError=original.valuesError;found[0].searchResults=[...new Set(labels)].map(label=>readOrgSearch(r,found[0],label));}
  else found[0].values=orgValues(r,found[0]);
  const values=loadedValues(found[0]),previous=loadedValues(original);
  for(const value of v.ids){const old=previous.find(x=>x.id===value),actual=values.filter(x=>x.id===value&&x.available!==false);check(old&&actual.length===1&&stable(valueAttributes(actual[0]))===stable(valueAttributes(old)),'STALE_ORG_VALUE','An approved organization value was renamed, disabled, removed or its technical identity changed.');}}
 const again=resolveCriteria(op.object.data,current,criteria);check(stable(again)===stable(criteria),'STALE_ORG_VALUE','Approved organization criteria no longer resolve to the same saved identities.');
}
function dependencyView(q){return {id:q.id,canonicalId:q.canonicalId,scope:q.scope,name:q.name||q.title,label:q.label,type:q.type,diversity:q.diversity,inputSize:qView(q).inputSize,currency:qView(q).currency,deleted:q.deleted,archived:q.archived,active:q.active,fields:(q.fields||[]).map(f=>({name:f.name,type:f.type,multipleChoice:f.multipleChoice,inputSize:f.inputSize,size:f.size,required:f.required,values:f.values}))};}
function freshQuestionDependencies(op,inv,expected,r,tag){
 const catalog=new Map();for(const q of [...(op.baseline?.questions||[]),...inv.questions])if(q.id)catalog.set(q.id,q);
 // The established bulk Screening inventory refreshes all referenced identities in one browser request.
 // No result is reused for a different set or for the later activation boundary.
 const current=list(r('GET','/settings/api/screening-questions',null,tag),'Fresh Screening dependencies');
 for(const id of new Set(expected.questionAssignments.map(a=>a.id))){const approved=catalog.get(id),matches=current.filter(q=>q.id===id),actual=matches.length===1?matches[0]:null;check(approved,'QUESTION_DEPENDENCY_BASELINE_MISSING','Approved dependency metadata is unavailable; re-analyze this set.',{questionId:id});const before=dependencyView(approved),after=actual?dependencyView(actual):null;check(actual&&actual.scope==='ORG_SPECIFIC'&&actual.deleted!==true&&actual.archived!==true&&actual.active!==false&&stable(before)===stable(after),'STALE_QUESTION_DEPENDENCY','Referenced Screening question identity, metadata or answer identities changed after approval; no write may use the changed dependency.',{questionId:id,questionTitle:approved.name||approved.title,conflictingAssignment:{approvedDependency:before,currentDependency:after}});}
}
function ensureFresh(op,current){check(current&&current.id===op.baseline.id,'STALE_IDENTITY','Existing record identity changed.');check(stable(current)===stable(op.baseline),'STALE_BASELINE','Existing configuration changed after batch approval. Replan before writing.');}
function writeModuleReport(op,workbook,outcome){
 const report=additionalReport(op,workbook),status=outcome?.status||op.status,verified=['CREATED_VERIFIED','UPDATED_VERIFIED','EXISTING_VERIFIED','RECONCILED_VERIFIED'].includes(status);
 return {...report,requestPayload:op.payload||op.expected,previousCriteria:op.module==='access_groups'?op.baseline?.criteria?.include||null:null,capabilityGate:!verified&&op.status!=='READY',reason:outcome?.message||op.message,errorCategory:outcome?.code||op.code,action:outcome?.action||(verified?'SAVED_CONFIGURATION_VERIFIED':op.status==='READY'?op.operation==='UPDATE'?'UPDATE_APPROVED_CONFIGURATION':'CREATE_APPROVED_CONFIGURATION':'SKIP_AFFECTED_CONFIGURATION'),suggestedCorrection:outcome?.suggestedCorrection||(verified?null:op.status==='READY'?'Review the exact payload and target before approval; never repeat an uncertain save.':op.message),creationStatus:outcome?.creationStatus||(status==='EXISTING_VERIFIED'?'EXISTING':report.creationStatus),verificationStatus:verified?'VERIFIED':outcome?.verificationStatus||'NOT_VERIFIED',recordId:outcome?.recordId||op.baseline?.id||null,independentCriteriaReadback:verified,verificationContract:op.verificationContract||null};
}
function groupInclude(include){
 check(Array.isArray(include)&&include.length===1&&include[0]&&typeof include[0]==='object'&&!Array.isArray(include[0]),'GROUP_RECEIPT_CRITERIA','Unexpected include structure.');
 const entries=Object.entries(include[0]);check(entries.length>0,'GROUP_RECEIPT_CRITERIA','No returned criteria.');
 return Object.fromEntries(entries.map(([k,v])=>{check(v&&typeof v.all==='boolean'&&Array.isArray(v.values)&&Object.keys(v).sort().join(',')==='all,values'&&v.values.every(id=>typeof id==='string'&&id.length>0)&&new Set(v.values).size===v.values.length&&(v.all?v.values.length===0:v.values.length>0),'GROUP_RECEIPT_CRITERIA','Unexpected organization criterion or value structure.');return [k,{all:v.all,values:[...v.values].sort()}];}));
}
function groupScope(a,tenantId){
 const c=a?.criteria;check(a&&typeof a.id==='string'&&a.id&&typeof a.name==='string'&&typeof a.description==='string'&&a.companyId===tenantId&&c&&c.companyId===tenantId&&c.active===true&&c.refType==='EMPLOYEE_ORG_FIELDS'&&c.refId===a.id&&typeof c.id==='string'&&c.id&&Array.isArray(c.exclude)&&c.exclude.length===0,'GROUP_RECEIPT_SCOPE','Tenant, group criteria identity, active state or exclusion differs.');
 return groupInclude(c.include);
}
function groupMatch(a,p,tenantId){try{return a.name===p.name&&a.description===p.description&&stable(groupScope(a,tenantId))===stable(groupInclude(p.criteria.include));}catch(_){return false;}}
function orgMatching(include){return Object.fromEntries(Object.entries(include[0]).map(([k,v])=>[k,{everyValueSupported:v.all,ids:v.values}]));}
function executeAccessGroup(op,inv,settings,r,reconcileOnly){
 check(op.status==='READY'&&['CREATE','UPDATE'].includes(op.operation)&&!!op.baseline===(op.operation==='UPDATE')&&op.object&&op.verificationContract==='INDEPENDENT_DETAIL','ACCESS_GROUP_CREATE_CONTRACT','Only an approved group operation can enter this save path.');
 check(settings.mode===(op.operation==='UPDATE'?'Update':'Create')&&settings.internalApproved===true&&typeof settings.tenantId==='string'&&/^[-_a-zA-Z0-9]{3,100}$/.test(settings.tenantId),'ACCESS_GROUP_TENANT_ID','The explicit mode and authorized exact tenant ID are required.');
 const payload=groupPayload(op.object,inv.org);check(stable(payload)===stable(op.expected),'APPROVED_PLAN_CHANGED','Access Group payload differs from the approved plan.');
 const path='/settings/api/permissions/access-groups',tenant=settings.tenantId;
 function inventory(tag){const rows=r('GET',path,null,tag);check(Array.isArray(rows)&&rows.every(g=>g&&typeof g.id==='string'&&g.id&&typeof g.name==='string')&&new Set(rows.map(g=>g.id)).size===rows.length,'GROUP_INVENTORY_SCHEMA','Access Group inventory shape or identities are invalid.');return rows;}
 const matches=rows=>rows.filter(g=>key(g.name)===key(payload.name)),detail=(id,tag)=>r('GET',path+'/'+encodeURIComponent(id),null,tag);
 if(reconcileOnly){const found=matches(inventory('group-reconcile-identity'));if(found.length===1&&(!op.baseline||found[0].id===op.baseline.id)){const saved=detail(found[0].id,'group-reconcile-detail');if(saved?.id===found[0].id&&groupMatch(saved,payload,tenant)&&(!op.baseline||saved.criteria.id===op.baseline.criteria.id))return {status:'RECONCILED_VERIFIED',recordId:saved.id,record:saved,message:'Independent group detail matches approved configuration. No write was retried.',creationStatus:'PERSISTED_MATCH',verificationStatus:'VERIFIED'};}return {status:'WRITE_UNCONFIRMED',code:'GROUP_RECONCILIATION_REQUIRED',message:'No unique fully matching persisted group. No write was retried.',creationStatus:'UNCERTAIN',verificationStatus:'NOT_VERIFIED',halt:true};}
 const view=groupInclude(payload.criteria.include);check(Object.values(view).some(v=>!v.all),'UNRESTRICTED_ACCESS_GROUP','Unrestricted group creation or update is not approved.');
 freshOrganization(op,inv,{orgFieldCriteriaConfiguration:{matchingCriteria:orgMatching(payload.criteria.include)}},r);
 const before=inventory('group-fresh-duplicates'),found=matches(before);let body=payload,method='POST',writePath=path;
 if(op.baseline){check(found.length===1&&found[0].id===op.baseline.id,'STALE_IDENTITY','Approved group identity changed.');const current=detail(op.baseline.id,'group-fresh-detail');groupScope(current,tenant);ensureFresh(op,current);check(Object.keys(current.criteria).sort().join(',')==='active,companyId,createDate,exclude,id,include,refId,refType'&&Number.isFinite(current.criteria.createDate),'GROUP_UPDATE_SCHEMA','Update baseline criteria metadata differs from captured contract.');body={...payload,criteria:{...clone(current.criteria),include:payload.criteria.include}};method='PUT';writePath=path+'/'+encodeURIComponent(current.id);}
 else check(found.length===0,'DUPLICATE_CONFLICT','A matching Access Group exists; no create attempted.');
 const ack=r(method,writePath,body,op.baseline?'group-update':'group-create','browser',true);
 check(ack&&typeof ack.id==='string'&&ack.id&&(op.baseline?ack.id===op.baseline.id:!before.some(g=>g.id===ack.id))&&ack.name===payload.name&&ack.description===payload.description,'GROUP_RECEIPT_IDENTITY','Receipt identity, name or description differs.');
 check(stable(groupScope(ack,tenant))===stable(view),'GROUP_RECEIPT_CRITERIA','Receipt criteria differ from the approved organization identities.');
 if(op.baseline)check(ack.criteria.id===op.baseline.criteria.id&&ack.criteria.createDate===op.baseline.criteria.createDate,'GROUP_RECEIPT_SCOPE','Update changed criteria identity or creation metadata.');
 const fresh=matches(inventory('group-verify-identity'));check(fresh.length===1&&fresh[0].id===ack.id&&fresh[0].name===payload.name&&fresh[0].description===payload.description,'GROUP_IDENTITY_READBACK','Fresh group inventory does not confirm exactly the saved identity.');
 const saved=detail(ack.id,'group-verify-detail');check(saved?.id===ack.id&&groupMatch(saved,payload,tenant)&&saved.criteria.id===ack.criteria.id,'GROUP_CRITERIA_READBACK','Independent saved group detail differs from the approved name, description, tenant, identity or full criteria.');
 return {status:op.baseline?'UPDATED_VERIFIED':'CREATED_VERIFIED',recordId:saved.id,record:saved,message:'Saved Access Group verified through independent list and full detail criteria readback.',creationStatus:op.baseline?'EXISTING':'CREATED',verificationStatus:'VERIFIED',activationStatus:'NOT_APPLICABLE'};
}
function observedCommunicationTokens(records){const out={};for(const row of records){const t=row?.template,email=t?.channelContent?.EMAIL;if(!t||typeof t.type!=='string'||t.type!=='NORMAL_MESSAGE'||!email)continue;const set=new Set(out[t.type]||[]);for(const v of [email.subject,email.content])if(typeof v==='string')for(const m of v.matchAll(/\[m_[A-Za-z0-9_]+\]/g))set.add(m[0]);out[t.type]=[...set].sort();}return out;}
function emailContent(v){
 const text=v.body.replace(/\r\n?/g,'\n');
 if(v.format==='plaintext'){const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');return '<p>'+esc(text).replace(/\n/g,'<br>')+'</p>';}
 check(v.format==='html'&&!/[<>]/.test(text.replace(/<\/?(?:p|br|b|strong|i|em|u|ul|ol|li)\s*\/?>/gi,'')),'COMMUNICATION_HTML_REVIEW','Only basic formatting tags without attributes are supported. Use plain text or safe paragraph/list formatting.');
 return text;
}
function communicationPayload(op,inv){
 const n=op.expected,v=n.variants[0];check(v&&typeof v.subject==='string'&&!/[\r\n]/.test(v.subject),'COMMUNICATION_SUBJECT','Email subject must be a single line.');check(n.type==='NORMAL_MESSAGE'&&n.variants.length===1&&v.default===true,'COMMUNICATION_TYPE_SAVE_CONTRACT','Only generic single-default-language email create is enabled.');
 const allowed=new Set([...(inv.communicationMergeTokens?.[n.type]||[]),...(n.requiredMergeFields||[])]);
 for(const t of [v.subject,v.body]){check(!/\{\{|\$\{/.test(t),'COMMUNICATION_MERGE_REVIEW','Unsupported placeholder syntax; use an exact observed SmartRecruiters merge token.');for(const m of t.matchAll(/\[m_[^\]\r\n]*\]/g))check(allowed.has(m[0]),'COMMUNICATION_MERGE_REVIEW','Merge field '+m[0]+' was not observed for this email type in the current tenant.');}
 const include=Object.fromEntries(Object.entries(n.criteria).map(([k,v])=>[k,{all:v.everyValueSupported,values:v.ids}]));groupInclude([include]);
 return {template:{name:op.name,type:n.type,criteriaEnabled:true,channelContent:{EMAIL:{subject:v.subject,content:emailContent(v)}},defaultLocale:v.locale,localeVariants:[],deletedLocales:[]},criteria:{include:[include]}};
}
function communicationMatch(row,p,tenant){try{const t=row.template,c=row.criteria,e=p.template;return t.id&&t.companyId===tenant&&t.name===e.name&&t.type===e.type&&t.criteriaEnabled===true&&t.defaultLocale===e.defaultLocale&&stable(t.channelContent)===stable(e.channelContent)&&Array.isArray(t.localeVariants)&&t.localeVariants.length===0&&stable(row.availableLocales)===stable([e.defaultLocale])&&Array.isArray(row.localesInReview)&&row.localesInReview.length===0&&c&&typeof c.id==='string'&&c.id&&c.active===true&&c.companyId===tenant&&c.refId===t.id&&c.refType===e.type&&Array.isArray(c.exclude)&&c.exclude.length===0&&stable(groupInclude(c.include))===stable(groupInclude(p.criteria.include));}catch(_){return false;}}
function executeCommunication(op,inv,settings,r,reconcileOnly){
 check(op.status==='READY'&&op.operation==='CREATE'&&!op.baseline&&op.object&&op.verificationContract==='INDEPENDENT_TEMPLATE_LIST','COMMUNICATION_CREATE_CONTRACT','Only an approved new email template may enter this save path.');
 check(settings.mode==='Create'&&settings.internalApproved===true&&typeof settings.tenantId==='string'&&/^[-_a-zA-Z0-9]{3,100}$/.test(settings.tenantId),'COMMUNICATION_TENANT_ID','Create mode and an authorized exact tenant ID are required.');
 const base='/settings/api/communication-templates',payload=communicationPayload(op,inv),tenant=settings.tenantId;check(stable(payload)===stable(op.payload),'APPROVED_PLAN_CHANGED','Communication payload differs from approved plan.');
 function inventory(tag){const rows=r('GET',base,null,tag);check(Array.isArray(rows)&&rows.every(x=>typeof x?.template?.id==='string'&&x.template.id&&typeof x.template.name==='string')&&new Set(rows.map(x=>x.template.id)).size===rows.length,'COMMUNICATION_INVENTORY_SCHEMA','Template inventory identities are invalid.');return rows;}
 const matches=rows=>rows.filter(x=>key(x.template.name)===key(payload.template.name));
 if(reconcileOnly){const found=matches(inventory('communication-reconcile'));if(found.length===1&&communicationMatch(found[0],payload,tenant))return {status:'RECONCILED_VERIFIED',recordId:found[0].template.id,record:found[0],message:'Independent list matches approved email content and criteria. No save was retried.',creationStatus:'PERSISTED_MATCH',verificationStatus:'VERIFIED'};return {status:'WRITE_UNCONFIRMED',code:'COMMUNICATION_RECONCILIATION_REQUIRED',message:'No unique fully matching persisted email template. No write was retried.',creationStatus:'UNCERTAIN',verificationStatus:'NOT_VERIFIED',halt:true};}
 freshOrganization(op,inv,{orgFieldCriteriaConfiguration:{matchingCriteria:orgMatching(payload.criteria.include)}},r);
 const types=list(r('GET',base+'/types',null,'communication-fresh-types'),'Template types'),languages=list(r('GET',base+'/languages',null,'communication-fresh-languages'),'Template languages'),required=r('GET','/settings/api/required-merge-fields',null,'communication-fresh-merge');
 check(types.includes(payload.template.type)&&languages.some(x=>x.locale===payload.template.defaultLocale)&&stable(required?.[payload.template.type])===stable(op.expected.requiredMergeFields),'COMMUNICATION_DICTIONARY_CHANGED','Template type, locale, or merge requirements changed after approval.');
 const before=inventory('communication-fresh-duplicate');check(matches(before).length===0,'DUPLICATE_CONFLICT','A matching communication template exists; no create attempted.');
 check(stable(communicationPayload(op,{...inv,communicationMergeTokens:observedCommunicationTokens(before)}))===stable(payload),'APPROVED_PLAN_CHANGED','Template merge token evidence changed.');
 r('POST',base,payload,'communication-create','browser',true);
 const found=matches(inventory('communication-verify'));check(found.length===1&&!before.some(x=>x.template.id===found[0].template.id)&&communicationMatch(found[0],payload,tenant),'COMMUNICATION_READBACK','Independent email template name, ID, tenant, locale, channel content, or complete criteria differ.');
 return {status:'CREATED_VERIFIED',recordId:found[0].template.id,record:found[0],message:'Email template created and independently verified from full template list; no email was sent.',creationStatus:'CREATED',verificationStatus:'VERIFIED',activationStatus:'NOT_APPLICABLE'};
}
function execute(op,inv,settings,r,reconcileOnly=false){
 if(op.module==='access_groups'&&publicGroupSelected(settings))return executePublicAccessGroup(op,inv,settings,r,reconcileOnly);
 if(op.module==='access_groups')return executeAccessGroup(op,inv,settings,r,reconcileOnly);
 if(op.module==='communication_templates')return executeCommunication(op,inv,settings,r,reconcileOnly);
 check(!GATED.includes(op.module),'CAPABILITY_GATED','This module lacks an independently verified live write/readback contract. No write dispatched.');
 const o=op.object,transport='browser';check(['screening_questions','job_specific_questions','question_sets'].includes(op.module),'MODULE_SCOPE','Unsupported module.');
 const base=op.module==='question_sets'?'/settings/api/criteria-question-sets':'/settings/api/screening-questions';
 const audit=[];
 let expected=op.module==='question_sets'?buildSet(o,op.baseline,inv,false,[],audit):null;
 if(expected){
  const refs=xs=>(xs||[]).filter(x=>x.action==='MATCHED_EXACT_TEXT').map(x=>[x.title,x.name,x.id]);
  check(stable(refs(audit))===stable(refs(op.notices)),'STALE_QUESTION_DEPENDENCY','Question text resolution changed after approval.');
 }
 function findFresh(tag){const all=o.scope?list(r('LOOKUP',base,{scope:o.scope,name:o.name},tag),'Fresh scoped lookup'):list(r('GET',base,null,tag),tag);return all.filter(q=>key(q.name)===key(o.name)&&(o.scope? q.scope===SCOPE[o.scope]:true));}
 function read(id,tag){return r('GET',base+'/'+encodeURIComponent(id),null,tag,transport);}
 function verify(q){return o.scope?matchQ(o,q).ok:equivalent(expected,q,op.module);}
 if(reconcileOnly){const matches=op.baseline?[read(op.baseline.id,'reconcile-detail')]:findFresh('reconcile-inventory');if(matches.length===1){const current=read(matches[0].id,'reconcile-confirm');if(current?.id===matches[0].id&&verify(current))return {status:'RECONCILED_VERIFIED',recordId:current.id,record:current,message:'Independent readback reconciled a previously uncertain write.'};if(op.module==='question_sets'&&current.id===matches[0].id&&current.active===false&&equivalent({...expected,active:false},current,op.module))return {status:'CREATED_INACTIVE',recordId:current.id,message:'Persisted inactive set found. Review assignments/configuration and conflicts before any activation or retry.'};}return {status:'WRITE_UNCONFIRMED',code:'RECONCILIATION_REQUIRED',message:'No unique fully matching persisted record. No write was retried.',halt:true};}
 if(op.baseline)ensureFresh(op,read(op.baseline.id,'fresh-baseline'));else check(findFresh('fresh-duplicate').length===0,'DUPLICATE_CONFLICT','A matching identity appeared after preflight.');
 if(expected)freshOrganization(op,inv,expected,r);
 if(op.module==='question_sets'){
  const freshSets=list(r('GET',base,null,'fresh-set-constraints'),'Fresh Question Sets');const conflict=setWriteConflict(expected,freshSets,op.baseline);if(conflict)throw new Review(conflict.code,conflict.message,conflict);
  check(op.baseline||freshSets.filter(s=>s.jobAdType===expected.jobAdType).length<SETS_PER_TYPE,'QUESTION_SET_TYPE_LIMIT','The current tenant already has 500 sets for this advertisement type. No create was attempted.');
  freshQuestionDependencies(op,inv,expected,r,'pre-set-question-dependencies');
  const inactive={...expected,active:op.baseline?.active===true&&expected.active===true},path=base+(op.baseline?'/'+encodeURIComponent(op.baseline.id):'');let id,saved;
  if(op.baseline&&equivalent(inactive,op.baseline,op.module)){id=op.baseline.id;saved=read(id,'verify-set-inactive');}
  else {
   const ack=r(op.baseline?'PUT':'POST',path,inactive,'write-set',transport,true);id=ack.id||ack.questionSetId||op.baseline?.id;
   if([400,409,422].includes(ack._httpStatus)){
    if(!id){const found=findFresh('set-validation-reconcile');if(found.length===1)id=found[0].id;else if(found.length===0)return {status:'VALIDATION_FAILED',code:'HTTP_'+ack._httpStatus,message:'Deterministic configuration rejection; independent inventory has no matching record. Set skipped without retry.',creationStatus:'REJECTED',verificationStatus:'ABSENCE_CONFIRMED',activationStatus:'NOT_ATTEMPTED',action:'SKIP_AFFECTED_SET'};else return {status:'WRITE_UNCONFIRMED',code:'RECONCILIATION_REQUIRED',message:'Validation response left ambiguous set identities. No retry.',halt:true};}
    check(!op.baseline||id===op.baseline.id,'UPDATE_RECEIPT_ID','Question Set update returned another identity.');
    const actual=read(id,'set-422-reconcile'),matched=actual?.id===id&&actual.active===false&&equivalent({...expected,active:false},actual,op.module);
    return {status:matched?'CREATED_INACTIVE':'WRITE_UNCONFIRMED',recordId:id,record:matched?actual:undefined,code:'HTTP_'+ack._httpStatus+'_RECONCILED',message:'Configuration rejection reconciled against the returned persisted identity. Inactive record preserved; no retry.',creationStatus:op.baseline?'EXISTING':matched?'CREATED':'UNCERTAIN',verificationStatus:matched?'VERIFIED_INACTIVE':'MISMATCH',activationStatus:'NOT_ATTEMPTED_CONFLICT',halt:!matched};
   }
   check(id,'WRITE_RECEIPT','Question Set write has no identity.');check(!op.baseline||id===op.baseline.id,'UPDATE_RECEIPT_ID','Question Set update returned another identity.');saved=read(id,'verify-set-inactive');
  }
  check(saved.id===id&&equivalent(inactive,saved,op.module),'VERIFICATION_MISMATCH','Persisted configuration does not match.');
  if(expected.active&&!inactive.active){
   const beforeActivation=list(r('GET',base,null,'pre-activation-overlap'),'Fresh sets'),activationConflict=setConflict(expected,beforeActivation,id);
   if(activationConflict)return {status:'ACTIVATION_FAILED',recordId:id,record:saved,code:'ACTIVATION_CONFLICT',message:'Inactive creation verified, but fresh organizational conflict prevents activation. Record preserved; independent sets may continue.',conflictingConfiguration:activationConflict.conflictingConfiguration,creationStatus:op.baseline?'EXISTING':'CREATED',verificationStatus:'VERIFIED_INACTIVE',activationStatus:'FAILED_CONFLICT'};
   try{freshQuestionDependencies(op,inv,expected,r,'pre-activation-question-dependencies');}catch(e){if(e.code!=='STALE_QUESTION_DEPENDENCY')throw e;return {status:'ACTIVATION_FAILED',recordId:id,record:saved,code:e.code,message:'Inactive configuration verified, but a referenced library dependency changed before activation. Preserve the record and re-analyze before retry.',questionId:e.questionId,questionTitle:e.questionTitle,conflictingAssignment:e.conflictingAssignment,creationStatus:op.baseline?'EXISTING':'CREATED',verificationStatus:'VERIFIED_INACTIVE',activationStatus:'FAILED_DEPENDENCY_CHANGE'};}
   const ack=r('PUT',base+'/'+encodeURIComponent(id),{...expected,modifiedAt:saved.modifiedAt},'activate-set',transport,true);
   if([400,409,422].includes(ack._httpStatus)){
    const actual=read(id,'verify-activation-conflict');if(actual?.id===id&&actual.active===false&&equivalent({...expected,active:false},actual,op.module))return {status:'ACTIVATION_FAILED',recordId:id,record:actual,code:'ACTIVATION_CONFLICT',message:'Activation rejected; full independent readback verified the preserved inactive record. No retry.',creationStatus:op.baseline?'EXISTING':'CREATED',verificationStatus:'VERIFIED_INACTIVE',activationStatus:'FAILED_HTTP_'+ack._httpStatus};
    if(actual?.id===id&&equivalent(expected,actual,op.module))saved=actual;else return {status:'WRITE_UNCONFIRMED',recordId:id,code:'ACTIVATION_UNRESOLVED',message:'Activation response and persisted configuration disagree; no retry.',creationStatus:op.baseline?'EXISTING':'CREATED',verificationStatus:'MISMATCH',activationStatus:'UNRESOLVED',halt:true};
   }else saved=read(id,'verify-set-active');
   check(saved.id===id&&equivalent(expected,saved,op.module),'VERIFICATION_MISMATCH','Activation or persisted settings do not match.');
  }
  return {status:op.operation==='CREATE'?'CREATED_VERIFIED':'UPDATED_VERIFIED',recordId:id,record:saved,creationStatus:op.baseline?'EXISTING':'CREATED',verificationStatus:'VERIFIED',activationStatus:saved.active?'ACTIVE':'INACTIVE'};
 }
 let id,canonical;
 if(!op.baseline&&o.type!=='text'&&!(o.scope==='job_specific'&&o.type==='select'&&o.selection==='multiple')){
  const payload={label:o.text,title:o.name,type:o.type};if(o.type==='currency')payload.currency=o.currency;if(o.type==='select')payload.selectQuestionField={multipleChoice:o.selection==='multiple',values:o.answers.map(label=>({label}))};
  if(o.scope==='library')payload.diversity=o.diversity;
  const ack=r('POST',base+(o.scope==='job_specific'?'/jssq':'/org-questions'),payload,o.scope==='job_specific'?'write-jssq':'write-question-api','browser',true);id=ack.id;canonical=ack.canonicalQuestionId;check(id&&canonical,'WRITE_RECEIPT','Question creation returned incomplete record identities.');
 }else{
  r('UI',base,{question:o,existingId:op.baseline?.id||null,operation:op.operation},'write-question-ui','browser',true);
  const found=findFresh('verify-question-lookup');check(found.length===1,'WRITE_UNCONFIRMED','Saved question identity is not unique.');id=found[0].id;
 }
 check(!op.baseline||id===op.baseline.id,'UPDATE_RECEIPT_ID','Question update did not preserve its approved record identity.');const saved=read(id,'verify-question');check(saved?.id===id,'QUESTION_RECEIPT_MISMATCH','Independent record ID differs from the requested identity.');check(!canonical||saved.canonicalId===canonical,'QUESTION_RECEIPT_MISMATCH','Independent canonical identity differs from the creation receipt.');const v=matchQ(o,saved);
 if(o.type==='text'&&qView(saved).inputSize===null&&!v.checks.inputSize&&Object.entries(v.checks).filter(([k])=>k!=='inputSize').every(([,v])=>v))return {status:'TEXT_VERIFIED',recordId:id,record:saved,code:'INPUT_SIZE_READBACK_UNAVAILABLE',message:'Identity, text and exposed fields match. Persisted text input size is not exposed by the established detail contract.'};
 check(saved.id===id&&v.ok,'VERIFICATION_MISMATCH','Independent question readback differs: '+Object.entries(v.checks).filter(([,ok])=>!ok).map(([k])=>k).join(', '));return {status:op.operation==='CREATE'?'CREATED_VERIFIED':'UPDATED_VERIFIED',recordId:id,record:saved};
}
class NeedRequest {constructor(request){this.request=request;}}
function tick(frame){
 try{
  let pos=0;frame.trace=frame.trace||[];const r=(method,path,body,tag,transport='browser',write=false)=>{
   const request={method,path,body,tag,transport,write,tenantId:frame.settings.tenantId,internalApproved:frame.settings.internalApproved===true,...(frame.settings.target?{target:frame.settings.target}:{})};const prior=frame.trace[pos++];
   if(!prior)throw new NeedRequest(request);check(stable(prior.request)===stable(request),'REPLAY_MISMATCH','Checkpoint request trace does not match the current runtime.');
   check(prior.response,'UNRESOLVED_INTENT','Previous request has no response. Reconcile before retry.');const res=prior.response;
   if(res.status===0)throw new Review('NETWORK_UNCERTAIN','Request response was lost. Reconcile before retry.');
   if(method==='UI'&&res.body?.preSave===true&&res.body?.cleaned===true){const e=new Review('FAILED_PRE_SAVE',res.body.message||'Draft failed and was cancelled before Save.');e.safeBeforeSave=true;throw e;}
   if([400,409,422].includes(res.status)&&path.includes('criteria-question-sets')&&write)return {...res.body,_httpStatus:422};
   check(res.status>=200&&res.status<300,'HTTP_'+res.status,'Request '+tag+' returned HTTP '+res.status+'. '+(res.status===429?'Respect Retry-After; resume after reconciliation.':''));return res.body;
  };
  if(frame.phase==='DISCOVER'){
   frame.model=frame.model||parseWorkbook(frame.workbook,frame.settings.policy);delete frame.workbook;const inv=discover(frame.model,frame.settings,r);frame.inventory=inv;
   if(frame.settings.interactiveResolution){
    const choices=resolutionPlan(frame.model,inv,frame.settings);
    if(choices.tasks.length){
     frame.resolution=choices;frame.trace=[];frame.phase='RESOLVE';return {kind:'APPROVAL',frame};
    }
   }
   frame.plan=plan(frame.model,inv,frame.settings);delete frame.model;frame.trace=[];frame.phase='APPROVAL';return {kind:'APPROVAL',frame};
  }
  if(frame.phase==='RESOLVE'){
   if(!frame.choices)return {kind:'APPROVAL',frame};
   resolutionPlan(frame.model,frame.inventory,frame.settings,frame.choices,frame.resolution);
   delete frame.choices;delete frame.resolution;
   frame.plan=plan(frame.model,frame.inventory,frame.settings);delete frame.model;
   frame.phase='APPROVAL';return {kind:'APPROVAL',frame};
  }
  if(frame.phase==='APPROVAL')return {kind:'APPROVAL',frame};
  check(frame.phase==='EXECUTE','STATE','Unexpected runtime phase.');check(frame.approvedFingerprint===frame.plan.fingerprint&&frame.plan.fingerprint===hash({operations:frame.plan.ops.map(o=>o.fingerprint),executionBinding:executionBinding(frame.settings)})&&stable(frame.plan.executionBinding)===stable(executionBinding(frame.settings)),'APPROVED_PLAN_CHANGED','Approved plan changed. Replan and approve the changed batch.');
  if(frame.cursor>=frame.plan.ops.length)return {kind:'COMPLETE',frame};
  const op=frame.plan.ops[frame.cursor];const approved={...op};delete approved.fingerprint;check(op.fingerprint===hash(approved),'APPROVED_PLAN_CHANGED','Current operation differs from its approved configuration.');let outcome;
  if(op.status!=='READY')outcome={status:op.status,code:op.code,message:op.message,source:op.source||op.object.source,conflictingConfiguration:op.conflictingConfiguration,conflictingAssignment:op.conflictingAssignment,proposedAttributes:op.proposedAttributes};
  else outcome=execute(op,frame.inventory,frame.settings,r,frame.reconcile===true);
  if(op.module==='question_sets')outcome.details=reportDetails(op,frame.inventory,outcome,frame.plan.workbookName);if(['access_groups','communication_templates'].includes(op.module))outcome.details=writeModuleReport(op,frame.plan.workbookName,outcome);
  return {kind:'OUTCOME',frame,outcome:{...outcome,key:op.key,module:op.module,name:op.name,operation:op.operation,source:outcome.source||op.object.source}};
  }catch(e){if(e instanceof NeedRequest)return {kind:'REQUEST',frame,request:e.request};const op=frame.plan?.ops?.[frame.cursor],wrote=!e.safeBeforeSave&&(frame.reconcile===true||(frame.trace||[]).some(t=>t.request.write));const outcome={key:op?.key,module:op?.module,name:op?.name,operation:op?.operation,source:e.source||op?.object.source,status:wrote?'WRITE_UNCONFIRMED':e.safeBeforeSave?'FAILED_PRE_SAVE':/DUPLICATE/.test(e.code||'')?'DUPLICATE_SKIPPED':/CONFLICT|OVERLAP/.test(e.code||'')?'CONFLICT':'VALIDATION_FAILED',code:e.code||'RUNTIME_ERROR',message:e.message,conflictingConfiguration:e.conflictingConfiguration,conflictingAssignment:e.conflictingAssignment,questionTitle:e.questionTitle,questionId:e.questionId,proposedAttributes:e.proposedAttributes,halt:wrote||/HTTP_(401|403|429)|TENANT_MISMATCH|REPLAY|APPROVED/.test(e.code||'')};if(op?.module==='question_sets')outcome.details=reportDetails(op,frame.inventory,outcome,frame.plan.workbookName);if(['access_groups','communication_templates'].includes(op?.module)){outcome.creationStatus=wrote?'UNCERTAIN':'NOT_CREATED';outcome.details=writeModuleReport(op,frame.plan.workbookName,outcome);}return {kind:op?'OUTCOME':'ERROR',frame,outcome,error:{code:e.code||'RUNTIME_ERROR',message:e.message}};}

}
const api={publicPages,publicOrg,publicCompany,publicGroupPayload,publicGroupMatch,executePublicAccessGroup,resolutionPlan,resolveSetReferences,VERSION,groupPayload,resolveCriteria,Review,token,key,stable,hash,boolean,currency,questionType,answers,parseWorkbook,discover,plan,execute,tick,matchQ,buildSet,equivalent,overlap,orgValues,dependencyView,canonicalCriteria,setConflict,rejectionDelay,validateCompleteSet,reportDetails,aliases:TYPES};
if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.SRUniversal=api;
})(typeof globalThis!=='undefined'?globalThis:this);

/* Small PAD packets; immutable workbook/plan data stays in browser memory and a hashed context file. */
(function(root){'use strict';const cache=new Map();
const fields=['version','runId','runDir','phase','settings','cursor','trace','reconcile','approvedFingerprint','startedAt','objectStartedAt','contextFile','contextHash','workerId','resumeConfirmedStop'];
function compact(frame){const out={bridge:true};for(const k of fields)if(frame[k]!==undefined)out[k]=frame[k];out.objectKey=frame.plan?.ops?.[frame.cursor]?.key||'discovery';return out;}
function tick(input,U=root.SRUniversal){let frame;
 if(input.bridge){frame=cache.get(input.runId);if(!frame)return {kind:'NEED_CONTEXT',frame:input};for(const k of fields)if(input[k]!==undefined)frame[k]=input[k];}
 else{frame=input;cache.set(frame.runId,frame);}
 const step=U.tick(frame);cache.set(frame.runId,step.frame);
 if(step.kind==='OUTCOME'&&step.outcome?.record&&['CREATED_VERIFIED','UPDATED_VERIFIED','RECONCILED_VERIFIED'].includes(step.outcome.status)&&['screening_questions','job_specific_questions'].includes(step.outcome.module)){const records=frame.inventory.questions;const i=records.findIndex(q=>q.id===step.outcome.recordId);if(i<0)records.push(step.outcome.record);else records[i]=step.outcome.record;}
 if(step.kind!=='APPROVAL')step.frame=compact(step.frame);return step;
}
const api={tick,compact,clear:()=>cache.clear()};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.SRBridge=api;
})(typeof globalThis!=='undefined'?globalThis:this);

window.__SRBuild="10f7e4c07ec6054233d8cacfaae2ce348bd6a7525896beb090e6d61209045ea0";
}
/* PAD adapter: starts bounded async work, then returns ordinary strings on each poll. */
(function(root){'use strict';
const U=()=>root.SRUniversal;
const scan=(root,selector)=>{const out=new Set(),seen=new Set();function walk(r){if(!r||seen.has(r))return;seen.add(r);if(r.matches?.(selector))out.add(r);r.querySelectorAll(selector).forEach(e=>out.add(e));if(r.shadowRoot)walk(r.shadowRoot);r.querySelectorAll('*').forEach(e=>{if(e.shadowRoot)walk(e.shadowRoot);});}walk(root);return [...out].filter(e=>e.isConnected);};
const visible=e=>!!e?.isConnected&&e.getClientRects().length>0&&!e.hidden&&getComputedStyle(e).display!=='none'&&getComputedStyle(e).visibility!=='hidden';
const one=(a,name)=>{if(a.length!==1)throw Error(name+': expected one control, found '+a.length);return a[0];};
function guard(tenantId,target){
 if(location.protocol!=='https:'||!['www.smartrecruiters.com','smartrecruiters.com'].includes(location.hostname)||!location.pathname.startsWith('/settings/'))throw Error('Wrong origin or settings route.');
 if(scan(document,'input[type=password]').some(visible))throw Error('Authentication required.');
 const banners=scan(document,'[role=alert],[role=alertdialog]');if(banners.some(e=>visible(e)&&/session expired|access denied|captcha|unusual activity|temporarily restricted/i.test(e.textContent)))throw Error('Authentication or permission interruption.');
 const owned=e=>{for(let n=e;n;n=n.parentElement||n.getRootNode()?.host){if(n.getAttribute?.('data-test')==='sq-question-editor-dialog')return true;}return false;};
 if(scan(document,'dialog[open],[aria-modal=true],[role=alertdialog]').some(e=>visible(e)&&!owned(e)))throw Error('Blocking dialog present.');
 const nodes=scan(document,'*'),testLabel=/\btest\b|\bdemo\b|\bsandbox\b|\bdev\b/i;
 const norm=x=>String(x||'').normalize('NFKC').replace(/\s+/g,' ').trim();
 if(target?.kind==='VISIBLE_TEST_LABEL'){
  if(tenantId||target.testConfirmed!==true||!norm(target.label)||norm(target.label).length>180||!testLabel.test(target.label))throw Error('No-ID mode requires an explicitly confirmed, unique visible DEV/test/demo/sandbox label.');
  if(!nodes.some(e=>visible(e)&&norm(e.textContent)===norm(target.label)))throw Error('Approved visible test environment label changed or is missing.');
 }else if(target?.kind==='VISIBLE_TENANT_ID'){
  if(!tenantId||!/^[-_a-zA-Z0-9]{3,100}$/.test(tenantId)||target.confirmed!==true||!norm(target.label)||norm(target.label).length>350||!norm(target.label).endsWith('('+tenantId+')'))throw Error('Exact authorized tenant ID and full visible banner required.');
  if(!nodes.some(e=>visible(e)&&norm(e.textContent)===norm(target.label)))throw Error('Approved tenant banner changed or is missing.');
 }else if(target)throw Error('Unknown target identity mode.');
 else if(!tenantId||!nodes.some(e=>visible(e)&&e.textContent.length<350&&testLabel.test(e.textContent)&&e.textContent.includes('('+tenantId+')')))throw Error('Approved test tenant banner identity is not visible.');
}
function allowed(q){if(q.transport!=='browser')throw Error('Only the existing browser session is supported.');if(q.internalApproved!==true)throw Error('Captured same-origin integration is not explicitly authorized.');
 const p=q.path.split('?')[0];const get=/^\/(settings\/api\/(screening-questions(?:\/[^/]+)?|criteria-question-sets(?:\/[^/]+)?|dictionary\/currencies|permissions\/access-groups(?:\/[A-Za-z0-9_-]+)?|communication-templates(?:\/types|\/languages)?|required-merge-fields)|backoffice\/web\/criteria\/(fields|[^/]+\/values))$/.test(p);
 const write=q.method==='POST'&&(['/settings/api/screening-questions/jssq','/settings/api/screening-questions/org-questions','/settings/api/criteria-question-sets'].includes(p))||q.method==='PUT'&&/^\/settings\/api\/criteria-question-sets\/[^/]+(?:\/activate)?$/.test(p);
 const groupCreate=q.method==='POST'&&q.path==='/settings/api/permissions/access-groups',groupUpdate=q.method==='PUT'&&/^\/settings\/api\/permissions\/access-groups\/[A-Za-z0-9_-]+$/.test(q.path),groupWrite=groupCreate||groupUpdate,commWrite=q.method==='POST'&&q.path==='/settings/api/communication-templates';
 const keys=(v,k)=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).sort().join(',')===k;
 const tenant=()=>q.write===true&&typeof q.tenantId==='string'&&/^[-_a-zA-Z0-9]{3,100}$/.test(q.tenantId);
 const validInclude=(c,restricted)=>{const a=c?.include,fields=Array.isArray(a)&&a.length===1&&a[0]&&typeof a[0]==='object'&&!Array.isArray(a[0])?Object.values(a[0]):[];return fields.length>0&&(!restricted||fields.some(v=>v?.all===false))&&fields.every(v=>keys(v,'all,values')&&typeof v.all==='boolean'&&Array.isArray(v.values)&&v.values.every(x=>typeof x==='string'&&x)&&new Set(v.values).size===v.values.length&&(v.all?v.values.length===0:v.values.length>0));};
 if(groupWrite){const b=q.body,c=b?.criteria;
  if(!tenant()||!keys(b,'criteria,description,name')||typeof b.name!=='string'||!b.name.trim()||typeof b.description!=='string'||!b.description.trim()||!validInclude(c,true))throw Error('Access Group write requires an authorized exact tenant ID and restricted criteria.');
  if(groupCreate&&!keys(c,'include'))throw Error('Unexpected group create metadata.');
  if(groupUpdate&&(!keys(c,'active,companyId,createDate,exclude,id,include,refId,refType')||c.companyId!==q.tenantId||c.refId!==q.path.split('/').pop()||c.refType!=='EMPLOYEE_ORG_FIELDS'||c.active!==true||typeof c.id!=='string'||!c.id||!Number.isFinite(c.createDate)||!Array.isArray(c.exclude)||c.exclude.length!==0))throw Error('Group update must preserve captured tenant and criteria metadata.');
 }
 if(commWrite){const b=q.body,t=b?.template,c=b?.criteria,e=t?.channelContent?.EMAIL;
  if(!tenant()||!keys(b,'criteria,template')||!keys(c,'include')||!validInclude(c,false)||!keys(t,'channelContent,criteriaEnabled,defaultLocale,deletedLocales,localeVariants,name,type')||!keys(t.channelContent,'EMAIL')||!keys(e,'content,subject')||t.type!=='NORMAL_MESSAGE'||t.criteriaEnabled!==true||typeof t.name!=='string'||!t.name.trim()||typeof t.defaultLocale!=='string'||!/^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$/.test(t.defaultLocale)||!Array.isArray(t.localeVariants)||t.localeVariants.length||!Array.isArray(t.deletedLocales)||t.deletedLocales.length||typeof e.subject!=='string'||!e.subject.trim()||/[\r\n]/.test(e.subject)||typeof e.content!=='string'||!e.content.trim()||/[<>]/.test(e.content.replace(/<\/?(?:p|br|b|strong|i|em|u|ul|ol|li)\s*\/?>/gi,'')))throw Error('Email template write is limited to authorized generic single-language email and safe formatting.');
 }
 if(!((q.method==='GET'&&get)||write||groupWrite||commWrite||['UI','LOOKUP'].includes(q.method)&&p==='/settings/api/screening-questions'))throw Error('Request is outside the implemented configuration allowlist.');}
function targetLookup(q,id){const stateKey='SRUniversal:lookup:'+id;let state=JSON.parse(sessionStorage.getItem(stateKey)||'null')||{started:Date.now(),stage:'SEARCH'};if(Date.now()-state.started>30000)return {status:409,body:{message:'Scoped target search timed out; no write.'}};
 const job=q.body.scope==='job_specific',section=one(scan(document,'[data-test="'+(job?'screeningQuestions-library-jssqAccordion':'screeningQuestions-library-defaultQuestionsAccordion')+'"]'),'Scoped library');
 const toggles=scan(section,'[data-test="spl-accordion-toggle"]').filter(visible);if(toggles.length===1&&toggles[0].getAttribute('aria-expanded')==='false'){toggles[0].click();sessionStorage.setItem(stateKey,JSON.stringify(state));return {status:102,body:{message:'Opening scoped library.'}};}
 if(scan(document,'[data-test="sq-question-editor-dialog"]').some(e=>e.open===true))throw Error('Existing draft blocks target lookup.');
 const busy=scan(section,'[aria-busy=true]').some(visible),empty=scan(section,'*').some(e=>visible(e)&&String(e.textContent).trim()==='No questions found');
 const searchBoxes=scan(section,'input[aria-label="'+(job?'Search job-specific questions':'Search default questions')+'"]').filter(visible);
 if(empty&&!busy&&(!searchBoxes.length||searchBoxes.length===1&&(!searchBoxes[0].value||searchBoxes[0].value===q.body.name))){const pagers=scan(section,'spl-pagination').filter(visible),tables=scan(section,'[data-test="sq-questions-list"]').filter(visible);const names=tables.flatMap(t=>[...t.children].filter(e=>(e.getAttribute('slot')||'').startsWith('td_name_')));if(names.length||pagers.some(p=>Number(p.totalItems)!==0))return {status:409,body:{message:'Contradictory empty-library evidence; no write.'}};
  if(state.sample!=='CONFIRMED_EMPTY'){state.sample='CONFIRMED_EMPTY';state.stableAt=Date.now();sessionStorage.setItem(stateKey,JSON.stringify(state));return {status:102,body:{message:'Confirming empty scoped library.'}};}if(Date.now()-state.stableAt<350)return {status:102,body:{message:'Confirming empty scoped library.'}};return {status:200,body:[]};}
 const input=one(scan(section,'input[aria-label="'+(job?'Search job-specific questions':'Search default questions')+'"]').filter(visible),'Scoped search');
 if(state.stage==='SEARCH'){Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,q.body.name);for(const t of ['input','change'])input.dispatchEvent(new Event(t,{bubbles:true,composed:true}));state.stage='WAIT';state.sample='';state.changed=Date.now();sessionStorage.setItem(stateKey,JSON.stringify(state));return {status:102,body:{message:'Waiting for scoped target results.'}};}
 if(input.value!==q.body.name||scan(section,'[aria-busy=true]').some(visible))return {status:102,body:{message:'Scoped search is loading.'}};
 const tables=scan(section,'[data-test="sq-questions-list"]').filter(visible),pagers=scan(section,'spl-pagination').filter(visible);let records=[],total=0;
 if(pagers.length===1){const p=pagers[0];total=Number(p.totalItems);if(!Number.isInteger(total)||total<0||Number(p.page)!==1||total>Number(p.pageSize))return {status:409,body:{message:'Scoped target search is incomplete or spans pages. Use FULL discovery and establish complete targeted results before writes.'}};if(tables.length!==1)return {status:102,body:{message:'Waiting for scoped table.'}};const names=[...tables[0].children].filter(e=>(e.getAttribute('slot')||'').startsWith('td_name_'));if(names.length!==total)return {status:102,body:{message:'Waiting for complete scoped rows.'}};records=names.map(e=>({id:e.getAttribute('slot').slice(8),name:String((scan(e,'[data-test="sq-question-item-name"]')[0]||e).textContent||'').trim(),scope:job?'JOB_SPECIFIC':'ORG_SPECIFIC'}));}
 else {const empty=scan(section,'*').some(e=>visible(e)&&String(e.textContent).trim()==='No questions found');if(!empty)return {status:102,body:{message:'Waiting for explicit empty-search result.'}};}
 const signature=JSON.stringify(records);if(state.sample!==signature){state.sample=signature;state.stableAt=Date.now();sessionStorage.setItem(stateKey,JSON.stringify(state));return {status:102,body:{message:'Confirming stable target results.'}};}if(Date.now()-state.stableAt<350)return {status:102,body:{message:'Confirming search readiness.'}};
 return {status:200,body:records.filter(r=>r.name.normalize('NFKC').replace(/[\s\u00a0]+/gu,' ').trim().toLowerCase()===q.body.name.normalize('NFKC').replace(/[\s\u00a0]+/gu,' ').trim().toLowerCase())};
}
function editable(host,native=host){if(host.disabled||host.readOnly||host.getAttribute?.('aria-disabled')==='true'||host.getAttribute?.('aria-readonly')==='true'||native.disabled||native.readOnly||native.matches?.(':disabled'))throw Error('Requested control is disabled or read-only; no unsupported edit.');}
function setValue(host,value){
 const native=one(scan(host,'input:not([type=hidden]):not([type=checkbox]):not([type=radio]),textarea,select').filter(visible),'Native value control');
 if(native.value===value&&host.value===value)return;editable(host,native);
 const proto=native.tagName==='TEXTAREA'?HTMLTextAreaElement.prototype:native.tagName==='SELECT'?HTMLSelectElement.prototype:HTMLInputElement.prototype;
 Object.getOwnPropertyDescriptor(proto,'value').set.call(native,value);
 for(const type of ['input','change'])native.dispatchEvent(new Event(type,{bubbles:true,composed:true}));
}
function choose(host,value){
 editable(host);
 const native=scan(host,'select').filter(visible);if(native.length===1){setValue(host,value);return;}
 const radio=scan(host,'input[type=radio]').filter(e=>e.value===value);if(radio.length===1){if(!radio[0].checked){editable(host,radio[0]);radio[0].click();}return;}
 const options=scan(host,'[role=option],spl-select-option,spl-radio').filter(e=>(e.value===value||e.getAttribute('value')===value)&&visible(e));
 if(options.length===1){const inner=scan(options[0],'button,input').filter(visible);editable(options[0],inner[0]||options[0]);(inner[0]||options[0]).click();return;}
 const button=scan(host,'button,[role=combobox]').filter(visible);if(button.length===1){button[0].click();return;}
 throw Error('Combobox does not expose a verified selectable option: '+value);
}
function click(host){const b=one(scan(host,'button').filter(visible),'Native button');if(host.disabled||b.disabled||host.getAttribute('aria-disabled')==='true')throw Error('Button disabled.');b.click();}
function uiStep(q,id){
 const stateKey='SRUniversal:UI:'+id;let s=JSON.parse(sessionStorage.getItem(stateKey)||'null')||{started:Date.now(),stage:'START',saved:false};
 const save=()=>sessionStorage.setItem(stateKey,JSON.stringify(s));const pending=message=>{save();return {status:102,body:{message,saveClicked:s.saved}};};
 if(Date.now()-s.started>30000)return {status:s.saved?0:409,body:{message:'Editor readiness timed out.',saveClicked:s.saved,preSave:!s.saved}};
 const o=q.body.question;const expectedTitle=q.body.operation==='CREATE'?'create new question':null;
 const job=o.scope==='job_specific';const sections=scan(document,'[data-test="'+(job?'screeningQuestions-library-jssqAccordion':'screeningQuestions-library-defaultQuestionsAccordion')+'"]');const section=one(sections,job?'Job-specific accordion':'Screening accordion');
 const all=scan(document,'[data-test="sq-question-editor-dialog"]');const opened=all.filter(e=>e.open===true);
 if(s.failure){if(opened.length)return pending('Waiting for verified pre-save cleanup.');return {status:409,body:{message:s.failure,preSave:true,cleaned:true}};}
 if(s.stage==='START'){
  if(opened.length)return {status:409,body:{message:'Existing draft already open. Review or cancel it before a new run.',preSave:true}};
  if(q.body.operation==='CREATE')click(one(scan(section,'[data-test="'+(job?'sq-create-jssq-question':'sq-create-question')+'"]').filter(visible),'Create Question'));
  else {
   const input=one(scan(section,'input[aria-label="'+(job?'Search job-specific questions':'Search default questions')+'"]').filter(visible),'Library search');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,o.name);for(const type of ['input','change'])input.dispatchEvent(new Event(type,{bubbles:true,composed:true}));s.stage='SEARCH';return pending('Waiting for exact existing-record search.');
  }
  s.stage='OPEN';return pending('Waiting for editor open property.');
 }
 if(s.stage==='SEARCH'){
   const table=one(scan(section,'[data-test="sq-questions-list"]').filter(visible),'Question table');
   const cells=[...table.children].filter(e=>(e.getAttribute('slot')||'').endsWith('_'+q.body.existingId));
   if(!cells.length)return pending('Waiting for searched record identity.');
   const buttons=cells.flatMap(e=>scan(e,'button,spl-button')).filter(e=>visible(e)&&/\bedit\b/i.test(e.getAttribute('aria-label')||e.textContent));
   const buttonHost=e=>{for(let n=e;n;n=n.parentElement||n.getRootNode()?.host){if(n.tagName==='SPL-BUTTON')return n;}return e;};
   const unique=[...new Set(buttons.map(buttonHost))];click(one(unique,'Unique target Edit button'));
  s.stage='OPEN';return pending('Waiting for editor open property.');
 }
 if(s.saved){if(opened.length)return pending('Waiting for editor to close after Save.');return {status:200,body:{saveClicked:true}};}
 if(opened.length!==1)return pending('Waiting for one open editor.');const editor=opened[0];
 if(editor.tagName!=='SPL-SLIDEOUT')throw Error('Unexpected editor type.');
 if(expectedTitle&&String(editor.title||'').trim().toLowerCase()!==expectedTitle)throw Error('Not a creation dialog.');
 if(!expectedTitle&&!/edit/i.test(String(editor.title||'')))throw Error('Edit editor identity is unverified.');
 const get=name=>one(scan(editor,'[data-test="'+name+'"]').filter(visible),name);
 if(!expectedTitle&&s.stage==='OPEN'){const title=get('sq-question-title').value;if(!title)return pending('Waiting for existing draft identity.');if(title!==o.name)throw Error('Existing draft identity differs from the approved record.');s.stage='FILL';save();}
 if(get('sq-question-type').value!==o.type){choose(get('sq-question-type'),o.type);return pending('Waiting for question type.');}
 for(const [name,value] of [['sq-question-title',o.name],['sq-question-name',o.text]]){const h=get(name);if(h.value!==value){setValue(h,value);return pending('Waiting for '+name);}}
 let cb=null;if(job){if(scan(editor,'[data-test="sq-question-diversity"]').length)throw Error('Unexpected Diversity control in Job-Specific editor.');}else{const dh=get('sq-question-diversity');cb=one(scan(dh,'input[type=checkbox]'),'Diversity checkbox');if(cb.checked!==o.diversity){editable(dh,cb);cb.click();return pending('Waiting for Diversity.');}}
 if(o.type==='text'&&get('sq-question-size').value!==o.inputSize){choose(get('sq-question-size'),o.inputSize);return pending('Waiting for text size.');}
 if(o.type==='currency'&&get('sq-question-currency').value!==o.currency){choose(get('sq-question-currency'),o.currency);return pending('Waiting for currency.');}
 if(o.type==='select'){
  const group=one(scan(editor,'spl-radio-group').filter(e=>job?e.label==='Multiselect type'||e.getAttribute('label')==='Multiselect type':e.name==='select-type'||e.getAttribute('name')==='select-type'),'Selection type');if(group.value!==o.selection){choose(group,o.selection);return pending('Waiting for selection type.');}
  const rows=scan(get('sq-question-answers'),'li[data-test^="sq-question-answer-"]');
  if(rows.length>o.answers.length)throw Error('Existing answer removal is not established; update requires review.');
  for(let i=0;i<rows.length;i++){const h=one(scan(rows[i],'spl-input'),'Answer control');if(h.value!==o.answers[i]){setValue(h,o.answers[i]);return pending('Waiting for answer update.');}}
  if(rows.length<o.answers.length){setValue(get('sq-question-answer-input-new'),o.answers[rows.length]);click(get('sq-question-add-answer'));return pending('Waiting for answer addition.');}
  const uncommitted=get('sq-question-answer-input-new');if(uncommitted.value){setValue(uncommitted,'');return pending('Clearing uncommitted answer.');}
 }
 // Entire draft is read again immediately before the single save click.
 const nativeValue=h=>one(scan(h,'input:not([type=checkbox]):not([type=radio]):not([type=hidden]),textarea').filter(visible),'Native draft field').value;
 if(o.type==='text'&&get('sq-question-size').value!==o.inputSize||o.type==='currency'&&get('sq-question-currency').value!==o.currency)throw Error('ERROR_DRAFT_MISMATCH: variant');
 if(o.type==='select'){const groups=scan(editor,'spl-radio-group').filter(e=>job?e.label==='Multiselect type'||e.getAttribute('label')==='Multiselect type':e.name==='select-type'||e.getAttribute('name')==='select-type');if(one(groups,'Selection type').value!==o.selection)throw Error('ERROR_DRAFT_MISMATCH: selection');const labels=scan(get('sq-question-answers'),'li[data-test^="sq-question-answer-"]').map(row=>one(scan(row,'spl-input'),'Answer').value);if(JSON.stringify(labels)!==JSON.stringify(o.answers))throw Error('ERROR_DRAFT_MISMATCH: answers');}
 if(get('sq-question-title').value!==o.name||nativeValue(get('sq-question-title'))!==o.name||get('sq-question-name').value!==o.text||nativeValue(get('sq-question-name'))!==o.text||get('sq-question-type').value!==o.type||!job&&cb.checked!==o.diversity)throw Error('ERROR_DRAFT_MISMATCH');
 const button=get('sq-save-question');if(button.disabled||scan(button,'button').some(b=>b.disabled))return pending('Waiting for Save readiness.');
 s.saved=true;s.stage='SAVE_REQUESTED';save();click(button);return pending('Save requested once; awaiting editor close.');
}
function dispatch(request,runId,objectKey){
 const id=runId+':'+objectKey+':'+request.tag;
 try{
  guard(request.tenantId,request.target);allowed(request);
  if(request.method==='LOOKUP')return targetLookup(request,id);
  if(request.method==='UI')return uiStep(request,id);
  root.__SRRequests=root.__SRRequests||{};const previous=root.__SRRequests[id];if(previous)return previous;
  const marker='SRUniversal:request:'+id;
  if(request.write&&sessionStorage.getItem(marker))return {status:0,body:{message:'Write was started in a previous browser execution; reconcile before retry.'}};
  const x=new XMLHttpRequest();root.__SRRequests[id]={status:102,body:{message:'Network request pending.'}};
  x.open(request.method,request.path,true);x.timeout=30000;x.setRequestHeader('Accept','application/json');x.setRequestHeader('Cache-Control','no-cache');if(/^\/settings\/api\/(?:permissions\/access-groups(?:\/[^/?]+)?|communication-templates(?:\/(?:types|languages))?|required-merge-fields)(?:\?|$)/.test(request.path)&&request.tenantId)x.setRequestHeader('X-Caller-Company-Id',request.tenantId);if(request.body!==null)x.setRequestHeader('Content-Type','application/json');
  x.onload=()=>{try{if(new URL(x.responseURL).origin!==location.origin)throw Error('Unexpected response origin.');if(request.method==='GET'&&/rel=[\"']?next/.test(x.getResponseHeader('Link')||'')){root.__SRRequests[id]={status:409,body:{message:'Incomplete paginated inventory; continuation contract is not established. No write.'}};return;}root.__SRRequests[id]={status:x.status,body:x.responseText?JSON.parse(x.responseText):null,retryAfter:x.getResponseHeader('Retry-After')};}catch(_){root.__SRRequests[id]={status:0,body:{message:'Non-JSON or redirected response; reconcile any write.'}};}};
  x.onerror=x.ontimeout=()=>root.__SRRequests[id]={status:0,body:{message:'Lost or timed-out response; reconcile any write.'}};
  if(request.write)sessionStorage.setItem(marker,'WRITE_INTENT');x.send(request.body===null?null:JSON.stringify(request.body));return root.__SRRequests[id];
 }catch(e){
  if(request.method==='UI'){
   const storageKey='SRUniversal:UI:'+id,s=JSON.parse(sessionStorage.getItem(storageKey)||'null');
   if(s&&!s.saved&&!/Authentication|Blocking dialog|tenant|origin/i.test(String(e.message))){
    const editors=scan(document,'[data-test="sq-question-editor-dialog"]').filter(e=>e.open===true);
    if(editors.length===1){const ed=editors[0],names=scan(ed,'[data-test="sq-question-title"]'),name=names.length===1?names[0].value:null;const owned=request.body.operation==='CREATE'?String(ed.title||'').trim().toLowerCase()==='create new question'&&(name===''||name===request.body.question.name):/edit/i.test(String(ed.title||''))&&name===request.body.question.name;const cancels=owned?scan(ed,'[data-test="sq-cancel-question"]').filter(visible):[];if(cancels.length===1){s.failure=String(e.message||e);sessionStorage.setItem(storageKey,JSON.stringify(s));try{click(cancels[0]);return {status:102,body:{message:'Waiting for pre-save cleanup.'}};}catch(_){}}}
   }
  }
  return {status:request.method==='UI'?409:403,body:{message:String(e.message||e),preSave:false}};
 }
}
const api={scan,guard,dispatch,uiStep};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.SRBrowser=api;
})(typeof globalThis!=='undefined'?globalThis:this);

function decode(s){return JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(s),c=>c.charCodeAt(0))));}function encode(v){return btoa(unescape(encodeURIComponent(JSON.stringify(v))));}
const frame=decode('__SR_FRAME_PACKET__');try{if(frame.settings.modules.some(m=>!['offer_templates','job_specific_sets'].includes(m)&&!(m==='access_groups'&&frame.settings.publicApi===true)))SRBrowser.guard(frame.settings.tenantId,frame.settings.target);return encode(SRBridge.tick(frame));}catch(e){return encode({kind:'ERROR',frame,error:{code:'BROWSER_GUARD',message:String(e.message||e)}});}
}