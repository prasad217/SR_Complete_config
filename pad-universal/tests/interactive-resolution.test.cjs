'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('fs'),os=require('os'),path=require('path');
const U=require('../src/universal'),F=require('./synthetic-server.cjs'),{JSDOM}=require('jsdom');
const set=(titles)=>F.table('Screening Question Sets',['Screening Question Set Name','Screening Question Name','Job Ad Type','Org Field: Country','Allow Pictures','Active','Required','Which User Can See It?'],titles.map(title=>['Bundle',title,'Public','Fixtureland','No','No','Yes','Users with full access']));
const questions=()=>F.table('Screening Questions',F.QHEAD,['One','Two'].map(n=>[n,'Same wording?','Information Text','No','Custom','','','']));
const settings={...F.settings(),mode:'Create',interactiveResolution:true,modules:['question_sets']};
async function run(fn){
 const dir=fs.mkdtempSync(path.join(os.tmpdir(),'sr-test-')),s=await new F.SyntheticServer(dir).start();
 try{await fn(s)}finally{await s.close();fs.rmSync(dir,{recursive:true,force:true})}
}
function page(data){
 const html=fs.readFileSync(path.join(__dirname,'../src/windows.ps1'),'utf8').match(/<!doctype html>[\s\S]*?<\/html>/i)[0];
 let submitted;
 const dom=new JSDOM(html.replace('__DATA__',Buffer.from(JSON.stringify(data)).toString('base64')),{runScripts:'dangerously',beforeParse(w){w.TextDecoder=TextDecoder;w.fetch=async(url,opts)=>{submitted=JSON.parse(opts.body);return {ok:true}}}});
 const d=dom.window.document;
 return {d,submit(){d.querySelector('#apply').click();return submitted.choices}};
}
test('duplicate labels resolved by operator through actual embedded page and verified after save',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 const {frame}=await F.drive(U,F.frame(F.workbook([set(['Same wording?'])]),structuredClone(settings)),s,{planOnly:true});
 assert.equal(frame.phase,'RESOLVE');assert.equal(frame.resolution.tasks[0].suggestions.length,2);
 const {d,submit}=page(frame.resolution);
 d.querySelector('select').value='live:1';frame.choices=submit();
 const result=await F.drive(U,JSON.parse(JSON.stringify(frame)),s);
 assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
 assert.equal(result.frame.plan.ops[0].expected.questionAssignments[0].id,frame.resolution.catalog[1].id);
}));
test('only explicitly requested missing workbook definition is created before set',()=>run(async s=>{
 const {frame}=await F.drive(U,F.frame(F.workbook([questions(),set(['One'])]),structuredClone(settings)),s,{planOnly:true});
 assert.equal(frame.phase,'RESOLVE');frame.choices=['new:0'];
 const result=await F.drive(U,frame,s);
 assert.deepEqual(result.outcomes.map(x=>x.status),['CREATED_VERIFIED','CREATED_VERIFIED']);
 assert.equal(s.state.questions.length,1);
}));
test('skip set without writes',()=>run(async s=>{
 const {frame}=await F.drive(U,F.frame(F.workbook([set(['Unknown'])]),structuredClone(settings)),s,{planOnly:true});
 const ui=page(frame.resolution);ui.d.querySelector('#skip').click();frame.choices=ui.submit();
 assert.equal(U.tick(frame).frame.plan.ops[0].code,'USER_SKIPPED');assert.equal(s.state.sets.length,0);
}));
test('strike excludes assignment, retaining merged set identity',()=>{
 const a=set(['Removed','Kept']);a.rows[1].cells.B.strike=true;
 assert.deepEqual(U.parseWorkbook(F.workbook([a])).objects[0].assignments.map(a=>a.data.title),['Kept']);
});
test('brand delimiters and literal commas',()=>{
 const f={criteriaKey:'BRANDS',label:'Brands',id:'brand',active:true,values:['A','B','C, D'].map(label=>({label,id:label}))};
 const ids=v=>U.resolveCriteria({'org:Brands':v},[f]).BRANDS.ids;
 for(const v of ['A, B','A;B','A\nB'])assert.deepEqual(ids(v),['A','B']);
 assert.deepEqual(ids('C, D'),['C, D']);assert.deepEqual(ids('"C, D","B"'),['C, D','B']);
 f.values.push({label:'A, B',id:'both'});assert.throws(()=>ids('A, B'));
});
test('choose explicit code among duplicate company names',()=>{
 const org=[{criteriaKey:'COMPANY',id:'c',label:'Company',active:true,values:['001','002'].map(id=>({label:'Shared',id,crossSystemDataCode:id}))}];
 const o={module:'access_groups',name:'Test',source:{row:2},data:{'org:Company':'Shared'}};
 U.resolutionPlan({objects:[o]},{org,questions:[]},{modules:['access_groups']},['org:1']);
 assert.deepEqual(U.resolveCriteria(o.data,org).COMPANY.ids,['002']);
});
test('normalized wording is suggested and prior set identity is highlighted without auto-select',()=>{
 const ob={module:'question_sets',name:'A',data:{},assignments:[{data:{title:'  ELIGIBLE ?'},source:{row:5}}]};
 const inv={questions:[{id:'abc',name:'Allowed',label:'Eligible',scope:'ORG_SPECIFIC'}],sets:[{name:'A',questions:[{id:'abc'}]}]};
 const data=U.resolutionPlan({objects:[ob]},inv,settings);
 assert.deepEqual(data.tasks[0].existing,[0]);assert.deepEqual(data.tasks[0].suggestions,[0]);
 assert.equal(page(data).d.querySelector('select').value,'');
 assert.throws(()=>U.resolutionPlan({objects:[ob]},inv,settings,['live:50']),{code:'RESOLUTION_INVALID'});
});
test('remembered selection, repeated questions and cancellation',()=>{
 const task={title:'Which?',sheet:'Sets',set:'First',row:8,kind:'Question',suggestions:[0],existing:[],allowCreate:[]};
 const p=page({tasks:[task,{...task,set:'Second'}],catalog:[{id:'id1',name:'Choice'}],saved:['live:0','']});
 p.d.querySelector('#repeat').click();assert.deepEqual([...p.submit()],['live:0','live:0']);
 const c=page({tasks:[task],catalog:[{id:'id1',name:'Choice'}]});c.d.querySelector('#cancel').click();assert.ok(c.d.querySelector('#cancel').disabled);
});
