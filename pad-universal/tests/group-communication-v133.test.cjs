'use strict';
const test=require('node:test'),a=require('node:assert/strict'),fs=require('node:fs'),{JSDOM}=require('jsdom'),U=require('../src/universal.js'),F=require('./synthetic-server.cjs');
const groupBase='/settings/api/permissions/access-groups',commBase='/settings/api/communication-templates',tenant='tenant-fixture';
const copy=x=>JSON.parse(JSON.stringify(x));
const org=()=>[{id:'company-field',criteriaKey:'COMPANY',label:'Company',active:true,values:[{id:'first',label:'Fictional Ltd',crossSystemDataCode:'0010',available:true},{id:'second',label:'Fictional Ltd',crossSystemDataCode:'0020',available:true}]},{id:'country-field',criteriaKey:'COUNTRY',label:'Country',active:true,values:[]}];
const groupBook=F.workbook([F.table('Access Groups',['Group Name','Description','Org Field: Company [Label]','Org Field: Company [Code]','Country'],[['Fixture Access','Updated description','Fictional Ltd','0020','All']])]);
const groupModel=U.parseWorkbook(groupBook);
const groupRecord=()=>({id:'group-old',name:'Fixture Access',description:'Old description',companyId:tenant,modifiedOn:123,criteria:{id:'criterion-old',active:true,companyId:tenant,refId:'group-old',refType:'EMPLOYEE_ORG_FIELDS',createDate:123,include:[{COMPANY:{all:true,values:[]},COUNTRY:{all:true,values:[]}}],exclude:[]}});
const groupSettings=()=>({...F.settings(),modules:['access_groups'],mode:'Update'});
function groupFixture(opt={}){
 const settings={...groupSettings(),...opt.settings},saved0=opt.baseline||groupRecord(),inv={groups:[copy(saved0)],questions:[],sets:[],org:org()},op=U.plan(groupModel,inv,settings).ops[0],calls=[];let saved=copy(saved0);
 function r(method,path,body,tag){calls.push({method,path,body,tag});
  if(path.includes('/criteria/fields'))return org().map(({values,...x})=>x);
  if(path.includes('/company-field/values'))return {values:org()[0].values,nextChunkId:null};
  if(method==='GET'&&path===groupBase)return [{id:saved.id,name:saved.name,description:saved.description}];
  if(method==='GET'&&path===groupBase+'/'+saved.id){if(tag==='group-fresh-detail'&&opt.drift)return opt.drift(copy(saved));if(tag==='group-verify-detail'&&opt.detail)return opt.detail(copy(saved));return copy(saved);}
  if(method==='PUT'&&path===groupBase+'/'+saved.id){saved={...saved,...copy(body),modifiedOn:456};return opt.ack?opt.ack(copy(saved)):copy(saved);}
  throw Error('Unexpected '+method+' '+path);}
 return {settings,inv,op,calls,r,exec:(reconcile=false)=>U.execute(op,inv,settings,r,reconcile),saved:()=>copy(saved)};
}
const writes=f=>f.calls.filter(x=>x.method==='POST'||x.method==='PUT');
test('DEF-013: update existing group preserves exact criteria metadata and independently verifies changed restricted code',()=>{const f=groupFixture(),v=f.exec();a.equal(f.op.operation,'UPDATE');a.equal(v.status,'UPDATED_VERIFIED');a.equal(v.recordId,'group-old');a.equal(writes(f).length,1);const p=writes(f)[0];a.equal(p.method,'PUT');a.equal(p.path,groupBase+'/group-old');a.deepEqual(p.body.criteria,{...groupRecord().criteria,include:[{COMPANY:{all:false,values:['second']},COUNTRY:{all:true,values:[]}}]});a.equal(f.calls.at(-1).tag,'group-verify-detail')});
test('DEF-013: discovery obtains selected group full detail without loading unrelated details',()=>{const calls=[];const baseline=groupRecord();const inv=U.discover(groupModel,groupSettings(),(m,p,b,t)=>{calls.push(t);if(p===groupBase)return [{id:baseline.id,name:baseline.name,description:baseline.description},{id:'unrelated',name:'Other',description:'Other'}];if(p===groupBase+'/'+baseline.id)return baseline;if(p.includes('/criteria/fields'))return org().map(({values,...x})=>x);if(p.includes('/company-field/values'))return {values:org()[0].values,nextChunkId:null};throw Error(p)});a.equal(inv.groups[0].criteria.id,'criterion-old');a.equal(U.plan(groupModel,inv,groupSettings()).ops[0].status,'READY');a.equal(calls.filter(x=>x.startsWith('group-detail:')).length,1)});
test('DEF-013: wrong tenant detail cannot become approved update',()=>{const b=groupRecord();b.companyId='different';a.equal(groupFixture({baseline:b}).op.code,'GROUP_RECEIPT_SCOPE')});
test('DEF-013: group exclusion rules cannot be silently removed',()=>{const b=groupRecord();b.criteria.exclude=[{}];a.equal(groupFixture({baseline:b}).op.code,'GROUP_RECEIPT_SCOPE')});
test('DEF-013: existing differing group is not updated in Create mode',()=>a.equal(groupFixture({settings:{mode:'Create'}}).op.status,'DUPLICATE_SKIPPED'));
test('DEF-013: out of date approved baseline blocks before PUT',()=>{const f=groupFixture({drift:x=>({...x,modifiedOn:222})});a.throws(()=>f.exec(),e=>e.code==='STALE_BASELINE');a.equal(writes(f).length,0)});
test('DEF-013: update receipt wrong criteria ID is uncertain, not success',()=>{const f=groupFixture({ack:x=>({...x,criteria:{...x.criteria,id:'changed'}})});a.throws(()=>f.exec(),e=>e.code==='GROUP_RECEIPT_SCOPE');a.equal(writes(f).length,1)});
test('DEF-013: independent detail differing even though receipt exact blocks success',()=>{const f=groupFixture({detail:x=>({...x,criteria:{...x.criteria,include:groupRecord().criteria.include}})});a.throws(()=>f.exec(),e=>e.code==='GROUP_CRITERIA_READBACK');a.equal(writes(f).length,1)});
test('DEF-013: re-analysis of identical group is existing verified, no duplicate',()=>{const f=groupFixture();f.exec();const p=U.plan(groupModel,{...f.inv,groups:[f.saved()]},groupSettings()).ops[0];a.equal(p.status,'EXISTING_VERIFIED')});
test('DEF-013: reconciliation verifies saved group detail without a second write',()=>{const f=groupFixture();f.exec();const res=f.exec(true);a.equal(res.status,'RECONCILED_VERIFIED');a.equal(writes(f).length,1)});
test('DEF-013: unreconciled group does not retry mismatching criteria',()=>{const f=groupFixture(),res=f.exec(true);a.equal(res.status,'WRITE_UNCONFIRMED');a.equal(writes(f).length,0)});
const ch=['Communication Template Name','Template Type','Locale','Default Language','Email Subject','Email Body','Body Format','Apply to all org fields','Other org fields','Org Field: Company [Label]','Org Field: Company [Code]'];
const row=['Fixture Email','NORMAL_MESSAGE','en','Yes','Welcome [m_applicant_first_name]','Hello [m_applicant_first_name],\nThank you & welcome.','Plain text','No','All','Fictional Ltd','0020'];
const change=(i,v)=>row.map((x,j)=>i===j?v:x);
const commModel=(rows=[row])=>U.parseWorkbook(F.workbook([F.table('Communication Templates',ch,rows)]));
const sample={template:{id:'other-email',name:'Existing Fixture',type:'NORMAL_MESSAGE',companyId:tenant,channelContent:{EMAIL:{subject:'Existing',content:'<p>[m_applicant_first_name]</p>'}}},availableLocales:['en']};
function emailSaved(payload,id='email-created'){const {deletedLocales,...t}=payload.template;return {template:{id,companyId:tenant,...copy(t),createDate:123,updateDate:123},criteria:{id:'comm-criteria',active:true,companyId:tenant,refId:id,refType:t.type,createDate:123,include:copy(payload.criteria.include),exclude:[]},availableLocales:[t.defaultLocale],localesInReview:[]};}
function emailFixture(opt={}){
 const settings={...F.settings(),modules:['communication_templates'],...opt.settings},model=commModel(opt.rows||[row]),inv={questions:[],sets:[],groups:[],org:org(),communicationTypes:['NORMAL_MESSAGE','REJECTION'],communicationTemplates:opt.templates||[],communicationLanguages:['en','en-GB'],communicationRequiredMerge:{NORMAL_MESSAGE:[],REJECTION:[]},communicationMergeTokens:{NORMAL_MESSAGE:['[m_applicant_first_name]']}},op=U.plan(model,inv,settings).ops[0],calls=[];let saved=null;
 function r(method,path,body,tag){calls.push({method,path,body,tag});
  if(path.includes('/criteria/fields'))return org().map(({values,...x})=>x);
  if(path.includes('/company-field/values'))return {values:org()[0].values,nextChunkId:null};
  if(path===commBase+'/types')return opt.types||inv.communicationTypes;
  if(path===commBase+'/languages')return inv.communicationLanguages.map(locale=>({locale}));
  if(path==='/settings/api/required-merge-fields')return opt.required||inv.communicationRequiredMerge;
  if(method==='GET'&&path===commBase){if(tag==='communication-fresh-duplicate')return opt.before||[sample];if(tag==='communication-reconcile'&&opt.reconciled)return opt.reconciled;return [sample,...(saved?[opt.detail?opt.detail(copy(saved)):copy(saved)]:[])];}
  if(method==='POST'&&path===commBase){saved=emailSaved(body);return null;}
  throw Error('Unexpected '+method+' '+path);}
 return {settings,model,inv,op,calls,r,exec:(reconcile=false)=>U.execute(op,inv,settings,r,reconcile),saved:()=>copy(saved)};
}
test('DEF-014: verified empty-body 201 create with exact company code, merge token, multiline and subject',()=>{const f=emailFixture(),v=f.exec();a.equal(v.status,'CREATED_VERIFIED');a.equal(v.recordId,'email-created');a.equal(writes(f).length,1);const p=writes(f)[0].body;a.deepEqual(p.template.channelContent.EMAIL,{subject:row[4],content:'<p>Hello [m_applicant_first_name],<br>Thank you &amp; welcome.</p>'});a.deepEqual(p.criteria.include,[{COMPANY:{all:false,values:['second']},COUNTRY:{all:true,values:[]}}]);a.equal(f.calls.at(-1).tag,'communication-verify')});
test('DEF-014: discovery learns merge token names without retaining unrelated email bodies',()=>{const f=emailFixture();const i=U.discover(f.model,f.settings,(m,p,b,t)=>p===commBase?[sample]:f.r(m,p,b,t));a.deepEqual(i.communicationMergeTokens,{NORMAL_MESSAGE:['[m_applicant_first_name]']});a.equal(i.communicationTemplates[0].configuration,undefined);a.equal(U.plan(f.model,i,f.settings).ops[0].status,'READY')});
test('DEF-014: known observed template with exact persisted content skips duplicate',()=>{const f=emailFixture();f.exec();const saved=f.saved();const op=U.plan(f.model,{...f.inv,communicationTemplates:[{id:saved.template.id,name:saved.template.name,type:saved.template.type,configuration:saved}]},f.settings).ops[0];a.equal(op.status,'EXISTING_VERIFIED')});
test('DEF-014: existing mismatching template not updated',()=>{const f=emailFixture({templates:[{id:'existing',name:row[0],type:'NORMAL_MESSAGE'}]});a.equal(f.op.code,'COMMUNICATION_UPDATE_CONTRACT')});
test('DEF-014: new template Update mode cannot create',()=>a.equal(emailFixture({settings:{mode:'Update'}}).op.code,'COMMUNICATION_UPDATE_CONTRACT'));
test('DEF-014: missing tenant ID blocks creation',()=>a.equal(emailFixture({settings:{tenantId:''}}).op.code,'COMMUNICATION_TENANT_ID'));
test('DEF-014: only captured generic template create is enabled',()=>a.equal(emailFixture({rows:[change(1,'REJECTION')]}).op.code,'COMMUNICATION_TYPE_SAVE_CONTRACT'));
test('DEF-014: unobserved locale cannot create',()=>a.equal(emailFixture({rows:[change(2,'fr')]}).op.code,'COMMUNICATION_LOCALE_SAVE_CONTRACT'));
test('DEF-014: multilingual rows do not silently drop translated content',()=>{const second=row.map((x,i)=>i===2?'en-GB':i===3?'No':x);a.equal(emailFixture({rows:[row,second]}).op.code,'COMMUNICATION_MULTILINGUAL_SAVE_CONTRACT')});
test('DEF-014: unknown merge token blocked',()=>a.equal(emailFixture({rows:[change(5,'Unknown [m_not_observed]')]}).op.code,'COMMUNICATION_MERGE_REVIEW'));
test('DEF-014: unsupported rich HTML blocked without executing script',()=>{const x=row.map((v,i)=>i===5?'<img src=x onerror=alert(1)>':i===6?'HTML':v);a.equal(emailFixture({rows:[x]}).op.code,'COMMUNICATION_HTML_REVIEW')});
test('DEF-014: basic safe HTML formatting is preserved exactly',()=>{const x=row.map((v,i)=>i===5?'<p>Hello <b>[m_applicant_first_name]</b></p>':i===6?'HTML':v);const f=emailFixture({rows:[x]});a.equal(f.exec().status,'CREATED_VERIFIED');a.equal(writes(f)[0].body.template.channelContent.EMAIL.content,x[5])});
test('DEF-014: changed type dictionary fails before POST',()=>{const f=emailFixture({types:[]});a.throws(()=>f.exec(),e=>e.code==='COMMUNICATION_DICTIONARY_CHANGED');a.equal(writes(f).length,0)});
test('DEF-014: disappearing merge token evidence fails before POST',()=>{const f=emailFixture({before:[]});a.throws(()=>f.exec(),e=>e.code==='COMMUNICATION_MERGE_REVIEW');a.equal(writes(f).length,0)});
test('DEF-014: new duplicate before POST blocked',()=>{const f=emailFixture({before:[{...sample,template:{...sample.template,name:row[0]}}]});a.throws(()=>f.exec(),e=>e.code==='DUPLICATE_CONFLICT');a.equal(writes(f).length,0)});
for(const [label,detail] of [
 ['changed content',x=>{x.template.channelContent.EMAIL.content='changed';return x}],
 ['changed subject',x=>{x.template.channelContent.EMAIL.subject='changed';return x}],
 ['wrong locale',x=>{x.template.defaultLocale='en-GB';return x}],
 ['wrong tenant',x=>{x.template.companyId='other';return x}],
 ['wrong linked criteria identity',x=>{x.criteria.refId='other';return x}],
 ['wrong criteria',x=>{x.criteria.include[0].COMPANY.values=['first'];return x}],
 ['unconfirmed review',x=>{x.localesInReview=['en'];return x}],
 ['different channel',x=>{x.template.channelContent.SMS={content:'x'};return x}]
])test('DEF-014: '+label+' in fresh list cannot receive success',()=>{const f=emailFixture({detail});a.throws(()=>f.exec(),e=>e.code==='COMMUNICATION_READBACK');a.equal(writes(f).length,1)});
test('DEF-014: uncertain email POST independently reconciles and never resends',()=>{const f=emailFixture();f.exec();const res=f.exec(true);a.equal(res.status,'RECONCILED_VERIFIED');a.equal(writes(f).length,1)});
test('DEF-014: missing email during reconciliation halts without write',()=>{const f=emailFixture(),res=f.exec(true);a.equal(res.status,'WRITE_UNCONFIRMED');a.equal(writes(f).length,0)});
function browser(){const d=new JSDOM('<div>Fictional Production (tenant-fixture)</div>',{url:'https://smartrecruiters.com/settings/permissions/access-groups',runScripts:'outside-only'});d.window.HTMLElement.prototype.getClientRects=()=>[{width:1,height:1}];d.window.eval(fs.readFileSync(require.resolve('../src/browser-adapter.js'),'utf8'));let sent=0,headers={};d.window.XMLHttpRequest=function(){this.open=()=>{};this.setRequestHeader=(k,v)=>headers[k]=v;this.getResponseHeader=()=>null;this.send=()=>{sent++;this.responseURL=d.window.location.href;this.status=201;this.responseText='';this.onload()}};return {d,headers,get sent(){return sent}}}
const req=(method,path,body)=>({method,path,body,transport:'browser',write:method!=='GET',tag:'op',tenantId:tenant,internalApproved:true,target:{kind:'VISIBLE_TENANT_ID',confirmed:true,label:'Fictional Production (tenant-fixture)'}});
test('DEF-013: browser scoped PUT and GET detail carry exact tenant header',()=>{const f=groupFixture();f.exec();const b=browser(),w=writes(f)[0];a.equal(b.d.window.SRBrowser.dispatch(req('PUT',w.path,w.body),'run','a').status,201);a.equal(b.headers['X-Caller-Company-Id'],tenant);a.equal(b.d.window.SRBrowser.dispatch(req('GET',w.path,null),'run','b').status,201);a.equal(b.sent,2)});
test('DEF-013: adapter rejects group PUT refId mismatch',()=>{const f=groupFixture();f.exec();const b=browser(),w=writes(f)[0];w.body.criteria.refId='wrong';a.equal(b.d.window.SRBrowser.dispatch(req('PUT',w.path,w.body),'run','a').status,403);a.equal(b.sent,0)});
test('DEF-014: browser accepts evidenced communication POST 201 with empty response',()=>{const b=browser(),p=emailFixture().op.payload;const v=b.d.window.SRBrowser.dispatch(req('POST',commBase,p),'run','a');a.equal(v.status,201);a.equal(v.body,null);a.equal(b.sent,1);a.equal(b.headers['X-Caller-Company-Id'],tenant)});
test('DEF-014: adapter blocks unapproved communication PUT and unsafe HTML POST',()=>{const b=browser(),p=emailFixture().op.payload;a.equal(b.d.window.SRBrowser.dispatch(req('PUT',commBase+'/some-id',p),'run','a').status,403);p.template.channelContent.EMAIL.content='<script>evil</script>';a.equal(b.d.window.SRBrowser.dispatch(req('POST',commBase,p),'run','b').status,403);a.equal(b.sent,0)});
