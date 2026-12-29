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
function masterCase(names){
 const header=['Screening Question Name','Screening Question','SAP SF App Field Equivalent','Order','Field Type','Values (if applicable)','Diversity Question?','Decisions & Notes'];
 const master=F.table('Screening Questions',header,names.map(n=>[n,'Eligible?','','','Drop Down','','No','Read only']));
 const model=U.parseWorkbook(F.workbook([master,set(['Eligible?'])]));
 const inv={questions:['One','Two'].map(name=>({id:name+'-id',scope:'ORG_SPECIFIC',name,label:'Eligible?'})),sets:[]};
 const page=U.resolutionPlan(model,inv,settings);
 return {page,assignment:model.objects.find(o=>o.module==='question_sets').assignments[0].data};
}
test('sheet name disambiguates identical library labels without prompting',()=>{
 const {page,assignment}=masterCase(['Two']);
 assert.equal(page.tasks.length,0);assert.equal(assignment.title,'Two');assert.equal(assignment.recordId,'Two-id');
});
test('blank, missing or ambiguous master names keep the manual picker',()=>{
 for(const rows of [[''],['Missing'],['One','Two']])assert.equal(masterCase(rows).page.tasks.length,1);
});
test('picker can search outside suggestions and preserves selection',()=>{
 const data=masterCase(['One','Two']).page;
 data.catalog.push({id:'id3',name:'Unlisted'});
 const {d,submit}=page(data);const search=d.querySelector('input'),s=d.querySelector('select');
 assert.equal(s.options.length,5);assert.equal(s.options[1].value,'omit');search.value='Unlisted';search.oninput();s.value='live:2';assert.deepEqual([...submit()],['live:2']);
});
test('same technical name and wording picks the displayed ID even after inventory reorder',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 s.state.questions[1].name=s.state.questions[0].name;
 const {frame}=await F.drive(U,F.frame(F.workbook([set(['Same wording?'])]),structuredClone(settings)),s,{planOnly:true});
 const {d,submit}=page(frame.resolution);
 d.querySelector('select').value='live:1';frame.choices=submit();
 const expected=frame.resolution.catalog[1].id;
 frame.inventory.questions.reverse();
 const result=await F.drive(U,JSON.parse(JSON.stringify(frame)),s);
 assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
 assert.equal(result.frame.plan.ops[0].expected.questionAssignments[0].id,expected);
}));
test('unique wording among repeated names binds without opening the picker',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 const [a,b]=s.state.questions;b.name=a.name;b.label=b.defaultLabel='Specific wording?';
 const result=await F.drive(U,F.frame(F.workbook([set([b.label])]),structuredClone(settings)),s);
 assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
 assert.equal(result.frame.plan.ops[0].expected.questionAssignments[0].id,b.id);
}));
test('skip unanswered questions retains the other assignments, including required ones',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 const {frame}=await F.drive(U,F.frame(F.workbook([set(['One','Unknown','Two'])]),structuredClone(settings)),s,{planOnly:true});
 const ui=page(frame.resolution);ui.d.querySelector('#skip').click();frame.choices=ui.submit();
 assert.deepEqual([...frame.choices],['omit']);
 const result=await F.drive(U,JSON.parse(JSON.stringify(frame)),s);
 assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
 const op=result.frame.plan.ops[0];
 assert.deepEqual(op.expected.questionAssignments.map(q=>q.id),s.state.questions.map(q=>q.id));
 assert.equal(op.notices[0].questionTitle,'Unknown');
}));
test('distinct identities sharing a name coexist in one set, including after readback',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 s.state.questions[1].name=s.state.questions[0].name;
 const {frame}=await F.drive(U,F.frame(F.workbook([set(['Same wording?','Same wording?'])]),structuredClone(settings)),s,{planOnly:true});
 frame.choices=['live:0','live:1'];
 const result=await F.drive(U,JSON.parse(JSON.stringify(frame)),s);
 assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
 assert.deepEqual(result.frame.plan.ops[0].expected.questionAssignments.map(q=>q.id),s.state.questions.map(q=>q.id));
}));
test('explicit whole-set skip remains separate',()=>run(async s=>{
 const {frame}=await F.drive(U,F.frame(F.workbook([set(['Unknown'])]),structuredClone(settings)),s,{planOnly:true});
 const ui=page(frame.resolution);ui.d.querySelector('select').value='skip';frame.choices=ui.submit();
 assert.equal(U.tick(frame).frame.plan.ops[0].code,'USER_SKIPPED');
}));
test('remaining branch cannot reference a skipped question',()=>{
 const model=U.parseWorkbook(F.workbook([set(['Unknown','Known'])]));
 const o=model.objects.find(x=>x.module==='question_sets');
 Object.assign(o.assignments[1].data,{branch:'Yes',parent:'Unknown',child:'Known',trigger:'Yes'});
 const inv={questions:[{id:'id1',name:'Known',scope:'ORG_SPECIFIC'}],sets:[],org:[]};
 U.resolutionPlan(model,inv,settings,['omit']);
 assert.equal(U.plan(model,inv,settings).ops[0].code,'SKIPPED_BRANCH_REFERENCE');
});
test('repair one brand in a list and default only missing and blank criteria to All',()=>{
 const field=(label,id)=>({id,criteriaKey:id,label,active:true});
 const brands={...field('Brands','B'),values:[{id:'a',label:'Market'},{id:'b',label:'Townshop'},{id:'c',label:'Town Shop',available:false}]};
 const org=[brands,field('Employee Sub Group','E'),field('Segment','S'),field('Screening Question Set','Q')];
 const inv={org,sets:[],questions:[{id:'1',name:'One',scope:'ORG_SPECIFIC'}]};
 const model=U.parseWorkbook(F.workbook([set(['One'])]));
 const o=model.objects.find(o=>o.module==='question_sets');
 o.data={'org:Brands':'Market, Town Shop','org:Segment':''};
 const data=U.resolutionPlan(model,inv,settings);
 assert.equal(data.tasks.length,1);assert.equal(data.tasks[0].options.length,2);
 const ui=page(data),brand=ui.d.querySelector('select');
 brand.value='org:1';
 U.resolutionPlan(model,inv,settings,[...ui.submit()],data);
 const c=U.resolveCriteria(o.data,org);
 assert.deepEqual(c.B.ids,['a','b']);for(const k of ['E','S','Q'])assert.equal(c[k].everyValueSupported,true);
});
test('do not broaden existing criteria or replace an explicit bad ID',()=>{
 const org=[{id:'e',criteriaKey:'E',label:'Segment',values:[{id:'one',label:'East'}]}];
 const o={name:'Example',data:{},module:'question_sets',assignments:[],source:{row:1}};
 const inv={questions:[],org,sets:[{name:o.name,orgFieldCriteriaConfiguration:{matchingCriteria:{E:{ids:['one'],everyValueSupported:false}}}}]};
 assert.equal(U.resolutionPlan({objects:[o]},inv,settings).tasks.length,0);
 o.data['org:Segment']='id:missing';assert.equal(U.resolutionPlan({objects:[o]},inv,settings).tasks.length,0);
 assert.throws(()=>U.resolveCriteria(o.data,org),{code:'ORG_VALUE_REVIEW'});
});
test('repair typo via live selector, retain valid second value, save and verify',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 const sheet=F.table('Screening Question Sets',['Screening Question Set Name','Screening Question Name','Job Ad Type','Org Field: Country'],[['Bundle','One','Public','Fixtreland, Example Isles']]);
 const {frame}=await F.drive(U,F.frame(F.workbook([sheet]),structuredClone(settings)),s,{planOnly:true});
 assert.equal(frame.resolution.tasks[0].title,'Fixtreland');frame.choices=['org:0'];
 const result=await F.drive(U,JSON.parse(JSON.stringify(frame)),s);
 assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
 assert.deepEqual(result.frame.plan.ops[0].expected.orgFieldCriteriaConfiguration.matchingCriteria.COUNTRY.ids,['v1','v2']);
}));

test('missing, empty and whitespace org criteria save as All without a picker',()=>run(async s=>{
 await F.drive(U,F.frame(F.workbook([questions()]),{...settings,modules:['screening_questions']}),s);
 for(const value of [undefined,'','   ']){
  const header=['Screening Question Set Name','Screening Question Name','Job Ad Type'],row=['Demo','One','Public'];
  if(value!==undefined){header.push('Org Field: Country');row.push(value);}
  const book=F.workbook([F.table('Screening Question Sets',header,[row])]);
  const {frame}=await F.drive(U,F.frame(book,structuredClone(settings)),s,{planOnly:true});
  assert.equal(frame.phase,'APPROVAL');
  const op=frame.plan.ops[0];assert.equal(op.status,'READY');
  assert.deepEqual(op.expected.orgFieldCriteriaConfiguration.matchingCriteria.COUNTRY,{everyValueSupported:true,ids:[]});
  assert.equal(op.object.decisions.filter(d=>d.action==='DEFAULT_ALL').length,1);
  if(value==='   '){
   const result=await F.drive(U,frame,s);assert.equal(result.outcomes[0].status,'CREATED_VERIFIED');
  }
 }
}));
test('blank organization field on existing set retains exact scope',()=>{
 const o={name:'A',module:'question_sets',data:{'org:Company':' '},assignments:[],source:{row:1}};
 const org=[{id:'c',label:'Company',criteriaKey:'C'}],matchingCriteria={C:{everyValueSupported:false,ids:['a']}};
 U.resolutionPlan({objects:[o]},{org,questions:[],sets:[{name:'A',orgFieldCriteriaConfiguration:{matchingCriteria}}]},{...settings,mode:'Update'});
 assert.deepEqual(U.resolveCriteria(o.data,org,matchingCriteria),matchingCriteria);
});
