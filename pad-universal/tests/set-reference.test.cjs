'use strict';
const U=require('../src/universal.js'),test=require('node:test'),assert=require('node:assert/strict');
const q={id:'a',scope:'ORG_SPECIFIC',name:'A',label:'Eligible?',type:'text'};
const b={...q,id:'b',name:'B',type:'radio'};
const row=(title,more={},n=4)=>({source:{row:n},data:{title,...more}});
function run(questions,...assignments){return U.resolveSetReferences({assignments},{questions}).assignments}
test('name collision requires a decision and input is unchanged',()=>{
 const a=row('Eligible?');
 assert.throws(()=>run([q,{...b,name:'Eligible?'}],a));
 assert.equal(run([q],a)[0].data.title,'A');assert.equal(a.data.title,'Eligible?');
});
test('explicit ID and metadata disambiguate',()=>{
 assert.equal(run([q,b],row(q.label,{recordId:'b'}))[0].data.title,'B');
 assert.equal(run([q,b],row(q.label,{type:'Yes/No'}))[0].data.title,'B');
 assert.throws(()=>run([q],row(q.label,{recordId:'x'})),{code:'ASSIGNMENT_ID_MISMATCH'});
});
test('all unresolved rows include candidate names and IDs',()=>{
 assert.throws(()=>run([q,b],row(q.label),row('Missing',{},9)),e=>e.message.includes('A [a]')&&e.message.includes('B [b]')&&e.message.includes('Row 9'));
});
test('exclude deleted and other scopes, no partial matches',()=>{
 assert.throws(()=>run([{...q,deleted:true},{...b,scope:'JOB_SPECIFIC'}],row(q.label)));
 assert.throws(()=>run([q],row('Elig')));
});
test('branch references follow exact label matches',()=>{
 assert.equal(run([q],row(q.label,{parent:q.label}))[0].data.parent,'A');
});
