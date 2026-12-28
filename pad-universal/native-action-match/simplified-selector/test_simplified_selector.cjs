'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'operation-selector.html'),'utf8');
const js=html.match(/<script>([\s\S]+)<\/script>/)[1];
function fixture(handler=async()=>({ok:true,json:async()=>({ok:true})})){
 const calls=[],elements={},all=[];
 function element(id){let e={id,disabled:false,value:'',textContent:'',children:[],attrs:{},listeners:{},append(...children){this.children.push(...children)},setAttribute(k,v){this.attrs[k]=String(v)},getAttribute(k){return this.attrs[k]},addEventListener(n,f){this.listeners[n]=f},click(){if(!this.disabled)return this.listeners.click?.()}};all.push(e);if(id)elements[id]=e;return e}
 for(const id of ['modules','tenant','targetLabel','modehelp','count','feedback','download','cancel'])element(id);
 const modes=['Analyze','Create','Update'].map(m=>{const e=element();e.setAttribute('data-mode',m);return e});
 const doc={getElementById:id=>elements[id],createElement:()=>element(),querySelectorAll:s=>s==='[data-mode]'?modes:all};
 vm.runInNewContext(js,{document:doc,location:{pathname:'/run/abc'},fetch:async(url,opts)=>{calls.push({url,opts});return handler(url,opts)},Error,JSON,Number,Set});
 function mod(id){return all.find(x=>x.getAttribute('data-module')===id)}
 function target(v){elements.tenant.value=v;elements.tenant.listeners.input()}
 return {elements,calls,mod,target,modes,ok:elements.download,cancel:elements.cancel};
}
const photoEquivalent='0123456789abcdeffedcba98'; // 24-hex shape, synthetic only
test('initially no modules, OK clickable with inline error, no POST',async()=>{const f=fixture();assert.equal(f.elements.count.textContent,'0 modules selected');assert.equal(f.ok.disabled,false);await f.ok.click();assert.match(f.elements.feedback.textContent,/Select at least one/);assert.equal(f.calls.length,0)});
test('bare tenant ID (reported screenshot case) accepts Analyze, exact selected modules',async()=>{const f=fixture();for(const id of ['screening_questions','job_specific_questions','question_sets','access_groups'])f.mod(id).click();f.target(photoEquivalent);const p=f.ok.click();f.ok.click();await p;assert.equal(f.calls.length,1);const body=JSON.parse(f.calls[0].opts.body);assert.deepEqual(body.modules,['screening_questions','job_specific_questions','question_sets','access_groups']);assert.equal(body.tenant,photoEquivalent);assert.equal(body.mode,'Analyze');assert.equal(body.intent,'AUTHORIZED_TARGET_AND_INTEGRATION');assert.equal(f.calls[0].url,'/run/abc');assert.match(f.elements.feedback.textContent,/Selection accepted/);assert.equal(f.ok.disabled,true)});
test('production exact banner accepted, Create mode explicit',async()=>{const f=fixture();f.mod('access_groups').click();f.modes[1].click();f.target('Example Production ('+photoEquivalent+')');await f.ok.click();const body=JSON.parse(f.calls[0].opts.body);assert.equal(body.mode,'Create');assert.equal(body.tenant,'Example Production ('+photoEquivalent+')')});
test('no-ID test label accepts screening Create; restricted writes require ID',async()=>{const f=fixture();f.mod('screening_questions').click();f.modes[1].click();f.target('Example - Test 2');await f.ok.click();assert.equal(f.calls.length,1);const g=fixture();g.mod('access_groups').click();g.modes[1].click();g.target('Example - Test 2');await g.ok.click();assert.equal(g.calls.length,0);assert.match(g.elements.feedback.textContent,/require the tenant ID/)});
test('invalid arbitrary banner errors and remains clickable',async()=>{const f=fixture();f.mod('screening_questions').click();f.target('Example Production');await f.ok.click();assert.equal(f.calls.length,0);assert.match(f.elements.feedback.textContent,/Enter the tenant ID/);assert.equal(f.ok.disabled,false)});
test('module toggles deselect without sending',async()=>{const f=fixture();const b=f.mod('job_specific_questions');b.click();assert.equal(b.getAttribute('aria-pressed'),'true');b.click();assert.equal(b.getAttribute('aria-pressed'),'false');assert.equal(f.elements.count.textContent,'0 modules selected');assert.equal(f.calls.length,0)});
test('cancel submits without valid inputs',async()=>{const f=fixture();await f.cancel.click();assert.deepEqual(JSON.parse(f.calls[0].opts.body),{cancel:true});assert.match(f.elements.feedback.textContent,/Run cancelled/)});
test('server validation error stays visible and retry works',async()=>{let reject=true;const f=fixture(async()=>({ok:!reject,json:async()=>({ok:!reject,message:'Rejected'})}));f.mod('screening_questions').click();f.target(photoEquivalent);await f.ok.click();assert.match(f.elements.feedback.textContent,/Rejected/);assert.equal(f.ok.disabled,false);reject=false;await f.ok.click();assert.match(f.elements.feedback.textContent,/Selection accepted/);assert.equal(f.calls.length,2)});
for(const m of [0,1,2])test('mixed group selection '+m,async()=>{
 const f=fixture();f.mod('screening_questions').click();f.mod('access_groups').click();f.modes[m].click();
 for(const t of ['','Company Test 2']){f.target(t);await f.ok.click();assert.equal(f.calls.length,0);assert.match(f.elements.feedback.textContent,/require the tenant ID/)}
 f.mod('access_groups').click();await f.ok.click();assert.equal(f.calls.length,1)
});
test('detect only one visible banner on SR',()=>{
 const src=fs.readFileSync(path.join(__dirname,'detect.js'),'utf8');
 const node=textContent=>({children:[],getClientRects:()=>[1],textContent});
 const run=(nodes,origin='https://www.smartrecruiters.com')=>vm.runInNewContext(src+';ExecuteScript()',{document:{querySelectorAll:()=>nodes},location:{origin},getComputedStyle:()=>({visibility:'visible'}),TextEncoder,btoa});
 const t='Équipe Test ('+photoEquivalent+')';
 assert.equal(run([node(t)]),Buffer.from(t).toString('base64'));
 assert.equal(run([node(t),node('Other ('+photoEquivalent+')')]),'');
 assert.equal(run([node(t)],'https://example.org'),'');
 assert.equal(run([]),'');
});
