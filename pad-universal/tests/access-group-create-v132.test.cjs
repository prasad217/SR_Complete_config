'use strict';
const test=require('node:test'),a=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),{JSDOM}=require('jsdom'),U=require('../src/universal.js'),F=require('./synthetic-server.cjs');
const base='/settings/api/permissions/access-groups';
const org=()=>[{id:'company-field',criteriaKey:'COMPANY',label:'Company',active:true,values:[{id:'first',label:'Fictional Ltd',crossSystemDataCode:'0010',available:true},{id:'second',label:'Fictional Ltd',crossSystemDataCode:'0020',available:true}]},{id:'country-field',criteriaKey:'COUNTRY',label:'Country',active:true,values:[]}];
const book=F.workbook([F.table('Access Groups',['Group Name','Description','Org Field: Company [Label]','Org Field: Company [Code]','Country'],[['Fixture Group','Fixture description','Fictional Ltd','0020','All']])]);
const model=U.parseWorkbook(book);
function fixture(options={}){
 const settings={...F.settings(),modules:['access_groups'],...options.settings},inv={groups:options.groups||[],org:org(),questions:[],sets:[]},op=U.plan(model,inv,settings).ops[0],calls=[];let saved=null;
 function request(method,path,body,tag){calls.push({method,path,body,tag});
  if(path.includes('/criteria/fields'))return (options.activeFields||org()).map(({values,...f})=>f);
  if(path.includes('/company-field/values'))return {values:options.values||org()[0].values,nextChunkId:null};
  if(method==='GET'&&path===base){if(tag==='group-reconcile-identity')return options.reconcile||[];if(tag==='group-fresh-duplicates')return options.before||[];return options.after?options.after(saved):saved?[{id:saved.id,name:saved.name,description:saved.description}]:[];}
  if(method==='GET'&&path.startsWith(base+'/'))return options.detail?options.detail(saved):saved;
  if(method==='POST'&&path===base){saved={id:'created-id',name:body.name,description:body.description,companyId:settings.tenantId,criteria:{id:'criteria-id',active:true,createDate:123,companyId:settings.tenantId,refId:'created-id',refType:'EMPLOYEE_ORG_FIELDS',include:JSON.parse(JSON.stringify(body.criteria.include)),exclude:[]}};return options.ack?options.ack(saved):saved;}
  throw Error('Unexpected '+method+' '+path);}
 return {settings,inv,op,calls,request,exec:(reconcile=false)=>U.execute(op,inv,settings,request,reconcile)};
}
const writes=f=>f.calls.filter(c=>c.method==='POST');
function rejected(options,code,n){const f=fixture(options);a.throws(()=>f.exec(),e=>e.code===code);a.equal(writes(f).length,n);}
test('DEF-012: actual restricted create, exact duplicate-label code and independent identity',()=>{const f=fixture(),v=f.exec();a.equal(v.status,'CREATED_VERIFIED');a.equal(v.verificationStatus,'VERIFIED');a.equal(v.recordId,'created-id');a.equal(writes(f).length,1);a.deepEqual(writes(f)[0].body.criteria.include,[{COMPANY:{all:false,values:['second']},COUNTRY:{all:true,values:[]}}]);a.equal(f.calls.at(-1).tag,'group-verify-detail');});
test('DEF-012: existing name remains gated for update',()=>{const f=fixture({groups:[{id:'old',name:'Fixture Group'}]});a.equal(f.op.code,'ACCESS_GROUP_UPDATE_CONTRACT');a.equal(f.op.status,'REVIEW_REQUIRED');a.equal(writes(f).length,0)});
test('DEF-012: Create mode requires tenant ID',()=>{const f=fixture({settings:{tenantId:''}});a.equal(f.op.code,'ACCESS_GROUP_TENANT_ID');a.equal(writes(f).length,0)});
test('DEF-012: Update does not silently create a group',()=>{const f=fixture({settings:{mode:'Update'}});a.equal(f.op.code,'ACCESS_GROUP_CREATE_MODE');a.equal(writes(f).length,0)});
test('DEF-012: Analyze cannot directly execute',()=>{const f=fixture({settings:{mode:'Analyze'}});a.equal(f.op.status,'READY');a.throws(()=>f.exec(),e=>e.code==='ACCESS_GROUP_TENANT_ID');a.equal(writes(f).length,0)});
test('DEF-012: fresh duplicate blocks write',()=>rejected({before:[{id:'other',name:'fixture group'}]},'DUPLICATE_CONFLICT',0));
test('DEF-012: fresh criterion code changed before write',()=>{const values=org()[0].values;values[1].crossSystemDataCode='changed';rejected({values},'STALE_ORG_VALUE',0)});
test('DEF-012: new active criterion requires replan',()=>rejected({activeFields:[...org(),{id:'extra',criteriaKey:'NEW',label:'New',active:true}]},'STALE_ORG_METADATA',0));
for(const [label,mutate,code] of [
 ['wrong receipt tenant',x=>{x.companyId='other';return x},'GROUP_RECEIPT_SCOPE'],
 ['wrong criteria tenant',x=>{x.criteria.companyId='other';return x},'GROUP_RECEIPT_SCOPE'],
 ['wrong criteria ref',x=>{x.criteria.refId='other';return x},'GROUP_RECEIPT_SCOPE'],
 ['inactive criteria',x=>{x.criteria.active=false;return x},'GROUP_RECEIPT_SCOPE'],
 ['unexpected exclude',x=>{x.criteria.exclude=[{}];return x},'GROUP_RECEIPT_SCOPE'],
 ['wrong ID selected',x=>{x.criteria.include[0].COMPANY.values=['first'];return x},'GROUP_RECEIPT_CRITERIA'],
 ['unrestricted receipt',x=>{x.criteria.include[0].COMPANY={all:true,values:[]};return x},'GROUP_RECEIPT_CRITERIA'],
 ['duplicate values',x=>{x.criteria.include[0].COMPANY.values=['second','second'];return x},'GROUP_RECEIPT_CRITERIA'],
 ['missing criterion',x=>{delete x.criteria.include[0].COUNTRY;return x},'GROUP_RECEIPT_CRITERIA'],
 ['wrong description',x=>{x.description='other';return x},'GROUP_RECEIPT_IDENTITY'],
 ['existing returned ID',x=>{x.id='preexisting';return x},'GROUP_RECEIPT_IDENTITY']
])test('DEF-012: '+label+' cannot receive success',()=>rejected({ack:mutate,before:label==='existing returned ID'?[{id:'preexisting',name:'Other'}]:[]},code,1));
test('DEF-012: missing independent identity is not success',()=>rejected({after:()=>[]},'GROUP_IDENTITY_READBACK',1));
test('DEF-012: duplicate independent name is not success',()=>rejected({after:x=>[{id:x.id,name:x.name,description:x.description},{id:'extra',name:x.name,description:x.description}]},'GROUP_IDENTITY_READBACK',1));
test('DEF-012: independent description mismatch is not success',()=>rejected({after:x=>[{id:x.id,name:x.name,description:'changed'}]},'GROUP_IDENTITY_READBACK',1));
test('DEF-012: uncertain save reconciliation never retries even with exact identity',()=>{const f=fixture({reconcile:[{id:'created-id',name:'Fixture Group',description:'Fixture description'}]});const v=f.exec(true);a.equal(v.status,'WRITE_UNCONFIRMED');a.equal(v.recordId,undefined);a.equal(v.halt,true);a.equal(writes(f).length,0)});
test('DEF-012: forged operation cannot issue group POST',()=>{const f=fixture();a.throws(()=>U.execute({module:'access_groups'},f.inv,f.settings,f.request),e=>e.code==='ACCESS_GROUP_CREATE_CONTRACT');a.equal(writes(f).length,0)});
function tickRun(options={}){const f=fixture(options),plan=U.plan(model,f.inv,f.settings),frame={phase:'EXECUTE',settings:f.settings,inventory:f.inv,plan,cursor:0,approvedFingerprint:plan.fingerprint,trace:[]};let v;for(let i=0;i<20;i++){v=U.tick(frame);if(v.kind!=='REQUEST')return {v,f};let response;try{const r=v.request;response={status:200,body:f.request(r.method,r.path,r.body,r.tag)};if(r.write&&options.lost)response={status:0,body:null};}catch(e){throw e;}frame.trace.push({request:v.request,response});}throw Error('Unexpected loop')}
test('DEF-012: execution report confirms independent criteria verification',()=>{const {v}=tickRun();a.equal(v.outcome.status,'CREATED_VERIFIED');a.equal(v.outcome.details.independentCriteriaReadback,true);a.equal(v.outcome.details.creationStatus,'CREATED');a.equal(v.outcome.details.capabilityGate,false);});
test('DEF-012: receipt mismatch after dispatch halts batch, no repeat',()=>{const {v,f}=tickRun({ack:x=>({...x,companyId:'wrong'})});a.equal(v.outcome.status,'WRITE_UNCONFIRMED');a.equal(v.outcome.halt,true);a.equal(v.outcome.details.creationStatus,'UNCERTAIN');a.equal(writes(f).length,1)});
test('DEF-012: lost POST response halts and does not automatically repeat',()=>{const {v,f}=tickRun({lost:true});a.equal(v.outcome.status,'WRITE_UNCONFIRMED');a.equal(v.outcome.halt,true);a.equal(writes(f).length,1)});
function browser(){const d=new JSDOM('<div>Fictional Production (tenant-fixture)</div>',{url:'https://smartrecruiters.com/settings/permissions/access-groups',runScripts:'outside-only'});d.window.HTMLElement.prototype.getClientRects=function(){return [{width:1,height:1}]};d.window.eval(fs.readFileSync(require.resolve('../src/browser-adapter.js'),'utf8'));let sent=0,headers={},body;d.window.XMLHttpRequest=function(){this.open=()=>{};this.setRequestHeader=(k,v)=>headers[k]=v;this.getResponseHeader=()=>null;this.send=b=>{sent++;body=JSON.parse(b);this.responseURL='https://smartrecruiters.com'+base;this.status=200;this.responseText='{}';this.onload()}};return {d,headers,get sent(){return sent},get body(){return body}}}
function browserRequest(){return {method:'POST',path:base,transport:'browser',write:true,tag:'group-create',body:fixture().op.expected,tenantId:'tenant-fixture',internalApproved:true,target:{kind:'VISIBLE_TENANT_ID',confirmed:true,label:'Fictional Production (tenant-fixture)'}}}
test('DEF-012: exact non-test banner and authorized tenant ID allow scoped group POST',()=>{const b=browser(),q=browserRequest();a.equal(b.d.window.SRBrowser.dispatch(q,'run','group').status,200);a.equal(b.sent,1);a.equal(b.headers['X-Caller-Company-Id'],'tenant-fixture');a.equal(b.body.criteria.include[0].COMPANY.values[0],'second');});
for(const [label,mutate] of [['no ID',q=>{q.tenantId='';q.target=null}],['non-matching banner',q=>q.target.label='Other (tenant-fixture)'],['no authorization',q=>q.internalApproved=false],['unrestricted criteria',q=>q.body.criteria.include[0].COMPANY={all:true,values:[]}],['not marked write',q=>q.write=false],['PUT update',q=>q.method='PUT'],['POST query',q=>q.path+='?extra=true']])test('DEF-012: browser rejects '+label,()=>{const b=browser(),q=browserRequest();mutate(q);a.equal(b.d.window.SRBrowser.dispatch(q,'run','group').status,403);a.equal(b.sent,0)});
