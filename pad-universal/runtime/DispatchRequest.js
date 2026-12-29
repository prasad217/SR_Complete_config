function ExecuteScript() {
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
const f=decode('__SR_FRAME_PACKET__');const request=decode('__SR_REQUEST_PACKET__');if(request.transport==='public')throw Error('Public requests must be dispatched in the Windows runtime.');const response=SRBrowser.dispatch(request,f.runId,(f.objectKey||f.plan?.ops?.[f.cursor]?.key||'discovery')+':'+(f.trace?.[f.trace.length-1]?.nonce||f.workerId||'legacy'));return JSON.stringify({pending:response.status===102,responseB64:encode(response)});
}