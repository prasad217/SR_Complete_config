/* Manually invoked in an authorized SmartRecruiters demo browser only. No cookie export. */
(function () {
'use strict';
const PLAN = /*__SR_REVIEWED_PLAN__*/null;
const BASE='/settings/api/screening-questions/';
const SCOPES={library:'ORG_SPECIFIC',job_specific:'JOB_SPECIFIC'};
const ROUTES={library:'org-questions',job_specific:'jssq'};
const TYPES={library:new Set(['radio','select:single','select:multiple','info','checkbox','currency']),job_specific:new Set(['radio','select:single','info','checkbox','currency'])};
const tidy=v=>typeof v==='string'?v.replace(/\r\n?/g,'\n').trim():'';
const titleKey=v=>tidy(v).normalize('NFKC').replace(/\s+/g,' ').toLowerCase();
const compare=new Intl.Collator('en',{usage:'search',sensitivity:'base'});
const equalTitle=(a,b)=>!!titleKey(a)&&!!titleKey(b)&&compare.compare(titleKey(a),titleKey(b))===0;
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const assert=(test,message)=>{if(!test)throw Error(message);};
const uuid=v=>typeof v==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(v);
function validate(row){
 const p=row.request,s=row.scope;
 assert(TYPES[s]?.has(row.variant)&&p&&row.endpoint===BASE+ROUTES[s],'Unverified request contract.');
 assert(typeof p.title==='string'&&p.title===row.title&&tidy(p.title)&&p.title.length<=100,'Invalid title.');
 assert(typeof p.label==='string'&&tidy(p.label)&&p.label.length<=1440,'Invalid question text.');
 assert(row.variant===(p.type==='select'?'select:'+(p.selectQuestionField?.multipleChoice?'multiple':'single'):p.type),'Type mismatch.');
 const keys=['label','title','type'];
 if(s==='library'){keys.push('diversity');assert(typeof p.diversity==='boolean','Invalid diversity.');}
 if(p.type==='currency'){keys.push('currency');assert(typeof p.currency==='string'&&/^[A-Z]{3}$/.test(p.currency),'Invalid currency.');}
 if(p.type==='select'){
  keys.push('selectQuestionField');const f=p.selectQuestionField;
  assert(f&&same(Object.keys(f).sort(),['multipleChoice','values'])&&typeof f.multipleChoice==='boolean'&&Array.isArray(f.values)&&f.values.length>=2,'Invalid dropdown.');
  assert(f.values.every(v=>v&&same(Object.keys(v),['label'])&&typeof v.label==='string'&&tidy(v.label)&&v.label.length<=300&&!/[\r\n]/.test(v.label)),'Invalid dropdown answer.');
  const labels=f.values.map(v=>titleKey(v.label));assert(new Set(labels).size===labels.length,'Duplicate answer labels.');
 }
 assert(same(Object.keys(p).sort(),keys.sort()),'Unexpected payload fields.');
}
function checkRecord(row,saved,ack){
 const p=row.request;
 const fields=saved?.fields;
 const field=Array.isArray(fields)&&fields.length===1?fields[0]:null;
 const checks={record:uuid(saved?.id)&&(!ack||saved.id===ack.id),canonical:uuid(saved?.canonicalId)&&(!ack||saved.canonicalId===ack.canonicalQuestionId),
  scope:saved?.scope===SCOPES[row.scope],title:saved?.name===p.title,label:tidy(saved?.label)===tidy(p.label),type:saved?.type===p.type,
  activeCustom:saved?.custom===true&&saved?.deleted===false,diversity:saved?.diversity===(p.diversity??false)};
 if(p.type==='info'){checks.fields=fields===null;return checks;}
 checks.field=field?.type===(p.type==='currency'?'text':p.type)&&field?.required===false;
 if(p.type==='select'){
  checks.multiple=field?.multipleChoice===p.selectQuestionField.multipleChoice;
  checks.answers=Array.isArray(field?.values)&&same(field.values.map(v=>v.label),p.selectQuestionField.values.map(v=>v.label));
 }
 if(p.type==='radio'||p.type==='checkbox') checks.answers=Array.isArray(field?.values)&&same(field.values.map(v=>v.label),p.type==='radio'?['Yes','No']:['Confirmed']);
 if(p.type==='currency')checks.currency=saved?.metadata?.currency===p.currency;
 return checks;
}
async function enumerate(scope,request){
 const pageSize=20,records=[],ids=new Set();let total=null,pages=null,actualSize=null;
 for(let page=0;page<2000;page++){
  const r=await request('GET',BASE+'library-questions?scope='+SCOPES[scope]+'&page='+page+'&size='+pageSize);
  assert(r&&Array.isArray(r.content)&&r.page===page&&Number.isInteger(r.totalElements)&&r.totalElements>=0&&Number.isInteger(r.size)&&r.size>0&&Number.isInteger(r.totalPages)&&r.totalPages>=0,'Invalid library pagination.');
  if(page===0){total=r.totalElements;pages=r.totalPages;actualSize=r.size;assert(total<=100000&&pages<=2000&&pages===Math.ceil(total/actualSize),'Inconsistent library count.');}
  assert(r.totalElements===total&&r.totalPages===pages&&r.size===actualSize,'Library changed during lookup.');
  assert(r.content.length===Math.min(actualSize,total-records.length)&&r.elements===r.content.length,'Incomplete library page.');
  for(const item of r.content){
   assert(item&&uuid(item.id)&&!ids.has(item.id)&&item.scope===SCOPES[scope]&&typeof item.deleted==='boolean'&&(titleKey(item.name)||titleKey(item.displayName)||titleKey(item.label)),'Unrecognised or repeated library record.');
   ids.add(item.id);records.push(item);
  }
  if(page+1>=pages){assert(records.length===total,'Incomplete library.');return records;}
 }
 throw Error('Library page limit exceeded.');
}
const matches=(records,title)=>records.filter(r=>[r.name,r.displayName,r.name?null:r.label].some(value=>equalTitle(value,title)));
function httpMessage(code){return ({400:'Request rejected: check the captured schema and workbook fields.',401:'Authentication expired. Stop.',403:'Permission denied. Do not bypass restrictions.',404:'Endpoint or resource unavailable.',409:'Conflict: inspect existing records.',422:'Request rejected: inspect vendor validation.',429:'Rate limited. Stop without retrying.'})[code]||'Unexpected HTTP response. Reconcile before retrying.';}
async function run(plan, env){
 const rows=plan.rows.map(r=>({index:r.index,sheet:r.sheet,row:r.row,title:r.title,scope:r.scope,status:r.state==='BROWSER_SCHEMA_READY'?'NOT_RUN':r.state,diagnostic:r.reason,attempts:0}));
 const receipt={mode:'AUTHENTICATED_BROWSER_API',planFingerprint:plan.fingerprint,tenantLabel:env.tenantLabel||null,startedAt:env.now(),rows,stopReason:null};
 const ready=plan.rows.filter(r=>r.state==='BROWSER_SCHEMA_READY');
 const indexes=new Map();
 try{
  assert(plan.mode==='BROWSER_API_PLAN'&&plan.version===1&&/^[a-f0-9]{64}$/.test(plan.fingerprint),'Invalid plan.');
  assert(new Set(plan.rows.map(r=>r.index)).size===plan.rows.length&&ready.length>0,'Invalid or empty execution plan.');
  for(const row of ready)validate(row);
  const ordered=[...ready].sort((a,b)=>a.scope.localeCompare(b.scope)||compare.compare(titleKey(a.title),titleKey(b.title)));
  for(let i=1;i<ordered.length;i++)assert(ordered[i].scope!==ordered[i-1].scope||!equalTitle(ordered[i].title,ordered[i-1].title),'Duplicate title in approved plan.');
  // Probe persistent storage before any write; the journal records only scoped hashes and record identifiers.
  env.storage.setItem('sr-question-api-journal-probe','1');env.storage.removeItem('sr-question-api-journal-probe');
  for(const scope of new Set(ready.map(r=>r.scope))) indexes.set(scope,await enumerate(scope,env.request));
  for(let i=0;i<plan.rows.length;i++){
   const row=plan.rows[i],out=rows[i];if(row.state!=='BROWSER_SCHEMA_READY')continue;
   const started=env.now();let intent=false;
   try{
    env.guard();
    const key='sr-question-api-v1:'+await env.hash(SCOPES[row.scope]+'|'+titleKey(row.title));
    const previous=env.storage.getItem(key);
    const index=indexes.get(row.scope),found=matches(index,row.title);
    if(found.length>1){out.status='DUPLICATE_CONFLICT';out.diagnostic='Multiple title matches; nothing submitted.';continue;}
    if(found.length===1){
     const saved=await env.request('GET',BASE+encodeURIComponent(found[0].id));
     const checks=checkRecord(row,saved,null);checks.lookupId=saved?.id===found[0].id;
     out.checks=checks;out.recordId=found[0].id;
     out.status=Object.values(checks).every(Boolean)?'EXISTING_FULL_MATCH':'DUPLICATE_CONFLICT';
     out.diagnostic='Existing title; no create request.';continue;
    }
    if(previous){out.status='SAVE_UNCONFIRMED';out.diagnostic='A previous save intent exists for this scoped title. Reconcile manually; no retry.';receipt.stopReason=out.diagnostic;break;}
    // A browser journal survives a refresh. Other browsers/admins can still race; do not run concurrently.
    env.guard();env.storage.setItem(key,JSON.stringify({state:'SAVE_INTENT',plan:plan.fingerprint,at:env.now()}));
    intent=true;out.attempts=1;out.status='SAVE_INTENT';
    const ack=await env.request('POST',row.endpoint,row.request);
    out.httpStatus=env.lastStatus?.()??null;
    assert(uuid(ack?.id)&&uuid(ack?.canonicalQuestionId),'Missing or invalid creation identifiers.');
    out.recordId=ack.id;out.canonicalId=ack.canonicalQuestionId;
    const saved=await env.request('GET',BASE+encodeURIComponent(ack.id));
    out.readbackHttpStatus=env.lastStatus?.()??null;
    const checks=checkRecord(row,saved,ack);out.checks=checks;
    assert(Object.values(checks).every(Boolean),'Saved configuration differs from reviewed values.');
    env.storage.setItem(key,JSON.stringify({state:'CREATED_VERIFIED',id:ack.id,at:env.now()}));
    out.status='CREATED_VERIFIED';out.diagnostic='Direct POST and separate GET matched.';index.push(saved);
   }catch(e){out.status=intent?'SAVE_UNCONFIRMED':'FAILED_PRE_SAVE';out.httpStatus=out.httpStatus||e.httpStatus||null;out.diagnostic=String(e.message||e).slice(0,300);receipt.stopReason=out.diagnostic;break;}
   finally{out.elapsedMs=Math.max(0,env.now()-started);env.progress(out);}
  }
 }catch(e){receipt.stopReason=String(e.message||e).slice(0,300);}
 receipt.finishedAt=env.now();receipt.counts=rows.reduce((a,r)=>(a[r.status]=(a[r.status]||0)+1,a),{});return receipt;
}
async function launch(){
 const guard=()=>assert(location.origin==='https://www.smartrecruiters.com'&&location.pathname.replace(/\/$/,'')==='/settings/screening-questions/library','Open the authorized SmartRecruiters Question Library.');
 guard();assert(navigator.locks&&crypto.subtle,'Required browser locking or hashing is unavailable.');
 const ready=PLAN.counts.BROWSER_SCHEMA_READY||0;
 console.warn('Reviewed plan',PLAN.fingerprint,'Ready:',ready,'Other rows:',PLAN.rows.length-ready);
 const tenantLabel=prompt('Enter the demo tenant name you can see in SmartRecruiters. This is a manual confirmation, not automatic tenant verification.');
 if(!tenantLabel||!tenantLabel.trim())return;
 const approval=prompt('Tenant: '+tenantLabel+'. Only use with explicit permission to use the captured browser API. Ensure nobody else edits the question library. '+ready+' questions may be created. Type CREATE '+PLAN.fingerprint.slice(0,12)+' to proceed.');
 if(approval!=='CREATE '+PLAN.fingerprint.slice(0,12))return;
 let lastStatus=null;
 const request=async(method,path,body)=>{
  guard();const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),20000);
  try{
   const response=await fetch(path,{method,credentials:'same-origin',redirect:'error',cache:'no-store',signal:controller.signal,headers:{Accept:'application/json',...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{})});
   lastStatus=response.status;
   if(!response.ok){const error=Error(httpMessage(response.status));error.httpStatus=response.status;throw error;}
   assert((response.headers.get('content-type')||'').includes('application/json'),'Non-JSON response; stop.');return await response.json();
  }finally{clearTimeout(timer);}
 };
 await navigator.locks.request('sr-question-api-single-writer',{ifAvailable:true},async lock=>{
  assert(lock,'Another question runner is active in this browser.');
  const receipt=await run(PLAN,{request,tenantLabel,lastStatus:()=>lastStatus,storage:localStorage,guard,now:Date.now,hash:async text=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),n=>n.toString(16).padStart(2,'0')).join(''),progress:r=>console.warn(r.status,'Excel row',r.row)});
  window.__SRQuestionApiReceipt=receipt;
  const url=URL.createObjectURL(new Blob([JSON.stringify(receipt,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='sr-question-api-receipt.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
  console.warn('Question API receipt:',receipt.counts,'Stop:',receipt.stopReason||'none');
 });
}
if(typeof module!=='undefined'&&module.exports)module.exports={run,enumerate,checkRecord,validate};
else if(PLAN)launch().catch(e=>console.error('Question API runner stopped:',e.message));
})();
