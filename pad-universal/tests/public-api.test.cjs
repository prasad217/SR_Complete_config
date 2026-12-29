'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),U=require('../src/universal.js');
const target='sandbox-company',settings={modules:['access_groups'],mode:'Create',tenantId:target,publicApi:true,apiAuthorized:true,internalApproved:false,target:{kind:'PUBLIC_API_COMPANY',label:'Sandbox (sandbox-company)'}};
const fields=[{id:'country',category:'organization',active:true,label:'Country',key:'Country'},{id:'brand',category:'organization',active:true,label:'Brand',key:'Brand'}];
const values={country:[{id:'IN',label:'India',archived:false,externalCode:'IND'},{id:'AU',label:'Australia',archived:false}],brand:[{id:'A',label:'Alpha',archived:false},{id:'B',label:'Beta',archived:true}]};
const group=(name='India Group')=>({module:'access_groups',name,key:'g:'+name,source:{sheet:'Access Groups',row:2},data:{groupName:name,description:'India restricted','org:Country [Code]':'IND','org:Brand':'All'}});
function fixture(initial=[]){
 const groups=structuredClone(initial),calls=[];let behavior={};
 const r=(method,path,body,tag,transport='browser',write=false)=>{
   calls.push({method,path,tag,transport,write});assert.equal(transport,'public');assert.equal(write,method!=='GET');
   let parsed=new URL('https://api.smartrecruiters.com'+path),p=parsed.pathname;
   if(p==='/configuration/company')return {identifier:behavior.wrongTenant?'other':target,name:'Sandbox'};
   if(p==='/configuration/job-properties')return {content:fields,totalFound:fields.length};
   if(p.includes('/job-properties/')&&p.endsWith('/values')){
     const id=p.split('/')[3],a=values[id];return {content:a,totalFound:a.length,nextPageId:null};
   }
   if(p==='/configuration/access-groups'&&method==='GET'){
    return {content:groups.map(({id,name,description})=>({id,name,description})),nextPageId:null};
   }
   if(p.startsWith('/configuration/access-groups/')&&method==='GET'){
    let a=structuredClone(groups.find(g=>g.id===p.split('/').at(-1)));if(behavior.readMismatch&&tag==='public-after-detail')a.description='wrong';return a;
   }
   if(method==='POST'||method==='PUT'){
    const g={id:method==='PUT'?p.split('/').at(-1):'created-'+(groups.length+1),...structuredClone(body)};
    if(method==='POST')groups.push(g);else groups[groups.findIndex(x=>x.id===g.id)]=g;
    if(behavior.uncertain)throw new Error('lost response');return structuredClone(g);
   }
   throw Error('Unexpected route '+path);
 };
 return {r,groups,calls,behavior};
}
const model=o=>({objects:[o],source:'synthetic.xlsx',fingerprint:'abc',issues:[]});
function planned(f,o=group(),s=settings){let inv=U.discover(model(o),s,f.r);let p=U.plan(model(o),inv,s);return {inv,op:p.ops[0],p};}
test('public Access Group selects public transport without internal authorization',()=>{
 const f=fixture(),{inv,op}=planned(f);assert.equal(op.status,'READY');assert.equal(op.verificationContract,'PUBLIC_INDEPENDENT_DETAIL');assert.deepEqual(op.expected.criteria.include,[{country:{all:false,values:['IN']},brand:{all:true,values:[]}}]);assert.ok(inv.publicGroupOrg.length===2);
 let result=U.execute(op,inv,settings,f.r);assert.equal(result.status,'CREATED_VERIFIED');assert.equal(f.calls.filter(x=>x.write).length,1);assert.ok(f.calls.every(x=>x.transport==='public'));
});
test('Analyze planning never writes and existing group verifies independently',()=>{
 const f=fixture(),{op}=planned(f);f.groups.push({id:'1',...op.expected});const s={...settings,mode:'Analyze'};const res=planned(f,group(),s);assert.equal(res.op.status,'EXISTING_VERIFIED');assert.equal(f.calls.filter(x=>x.write).length,0);
});
test('Update performs PUT only and independently verifies full criteria',()=>{
 const f=fixture();const {op}=planned(f);f.groups.push({id:'1',...op.expected,description:'old'});const s={...settings,mode:'Update'};const a=planned(f,group(),s);assert.equal(a.op.operation,'UPDATE');assert.equal(U.execute(a.op,a.inv,s,f.r).status,'UPDATED_VERIFIED');assert.equal(f.calls.filter(x=>x.write)[0].method,'PUT');
});
test('Existing different group cannot be overwritten in Create mode',()=>{
 const f=fixture();const {op}=planned(f);f.groups.push({id:'1',...op.expected,description:'different'});assert.notEqual(planned(f).op.status,'READY');assert.equal(f.calls.filter(x=>x.write).length,0);
});
test('Update never creates missing group',()=>{const f=fixture();assert.notEqual(planned(f,group(),{...settings,mode:'Update'}).op.status,'READY');});
test('Wrong tenant blocks public inventory',()=>{const f=fixture();f.behavior.wrongTenant=true;assert.throws(()=>planned(f),e=>e.code==='PUBLIC_TENANT_MISMATCH');assert.equal(f.calls.filter(x=>x.write).length,0);});
test('Blank criterion and unrestricted group remain blocked',()=>{for(const input of ['', 'All']){const f=fixture(),o=group();o.data['org:Country [Code]']=input;assert.notEqual(planned(f,o).op.status,'READY');}});
test('Invalid public API group names blocked rather than modified',()=>{const f=fixture();assert.notEqual(planned(f,group('invalid_name')).op.status,'READY');});
test('Archived value excluded from planning',()=>{const f=fixture(),o=group();o.data['org:Brand']='Beta';assert.notEqual(planned(f,o).op.status,'READY');});
test('Baseline drift before update fails without write',()=>{const f=fixture();const a=planned(f);f.groups.push({id:'1',...a.op.expected,description:'old'});const s={...settings,mode:'Update'},b=planned(f,group(),s);f.groups[0].description='changed';assert.throws(()=>U.execute(b.op,b.inv,s,f.r),e=>e.code==='BASELINE_DRIFT');assert.equal(f.calls.filter(x=>x.write).length,0);});
test('Duplicate created after approval is not replayed',()=>{const f=fixture(),a=planned(f);f.groups.push({id:'1',...a.op.expected});assert.throws(()=>U.execute(a.op,a.inv,settings,f.r),e=>e.code==='DUPLICATE_CONFLICT');});
test('Lost write response reconciles independently without retry',()=>{const f=fixture(),a=planned(f);f.behavior.uncertain=true;assert.throws(()=>U.execute(a.op,a.inv,settings,f.r));let res=U.execute(a.op,a.inv,settings,f.r,true);assert.equal(res.status,'RECONCILED_VERIFIED');assert.equal(f.calls.filter(x=>x.write).length,1);});
test('Uncertain absent write halts, no replay',()=>{const f=fixture(),a=planned(f);assert.equal(U.execute(a.op,a.inv,settings,f.r,true).status,'WRITE_UNCONFIRMED');assert.equal(f.calls.filter(x=>x.write).length,0);});
test('Independent detail mismatch does not report success',()=>{const f=fixture(),a=planned(f);f.behavior.readMismatch=true;assert.throws(()=>U.execute(a.op,a.inv,settings,f.r),e=>e.code==='PUBLIC_GROUP_READBACK');});
test('Public pagination follows nextPageId and catches duplicate IDs',()=>{let calls=0;const ok=U.publicPages((m,path)=>{calls++;return calls===1?{content:[{id:'a'}],nextPageId:'cursor'}:{content:[{id:'b'}],nextPageId:null}},'/configuration/access-groups','list');assert.equal(ok.length,2);calls=0;assert.throws(()=>U.publicPages(()=>({content:[{id:'a'}],nextPageId:'cursor'}),'/configuration/access-groups','list'),e=>e.code==='PUBLIC_PAGE_IDENTITY');});
test('Public pagination rejects incomplete total and repeated cursor',()=>{assert.throws(()=>U.publicPages(()=>({content:[{id:'1'}],totalFound:2,nextPageId:null}),'/configuration/access-groups','list'),e=>e.code==='PUBLIC_PAGE_INCOMPLETE');let i=0;assert.throws(()=>U.publicPages(()=>({content:[{id:String(i++)}],nextPageId:'same'}),'/configuration/access-groups','list'),e=>e.code==='PUBLIC_PAGE_CURSOR');});
test('API authorization and route must be approved',()=>{const f=fixture(),a=planned(f);assert.throws(()=>U.execute(a.op,a.inv,{...settings,apiAuthorized:false},f.r),e=>e.code==='PUBLIC_GROUP_APPROVAL');});
