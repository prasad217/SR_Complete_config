'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'direct-selector-test.html'),'utf8');
const js=html.match(/<script>([\s\S]+)<\/script>/)[1];
// Execute the generated page's actual script with a minimal DOM/fetch harness.
// This tests its event and payload contracts, not visual layout or native PAD.
function fixture(handler){
 const calls=[],elements={},all=[],events={};
 function element(id){let e={id,checked:false,disabled:false,value:'',textContent:'',children:[],attrs:{},listeners:{},append(...children){this.children.push(...children)},addEventListener(n,f){this.listeners[n]=f},click(){if(!this.disabled)return this.listeners.click?.()}};all.push(e);if(id)elements[id]=e;return e}
 for(const id of ['modules','tenantId','visibleLabel','confirmed','authorized','discovery','hidden','diversity','count','summary','feedback','download','cancel'])element(id);
 elements.discovery.value='AUTO';elements.diversity.value='0';elements.download.textContent='OK - Continue';
 const mode=element();mode.value='Analyze';mode.name='mode';mode.checked=true;
 const doc={getElementById:id=>elements[id],createElement:()=>element(),querySelector:s=>s==='input[name=mode]:checked'?mode:null,querySelectorAll:s=>s==='input[name=module]:checked'?all.filter(x=>x.name==='module'&&x.checked):all,addEventListener(n,f){events[n]=f}};
 vm.runInNewContext(js,{document:doc,location:{pathname:'/run/abc'},fetch:async(url,opts)=>{calls.push({url,opts});return handler(url,opts)},Error,JSON,Number});
 function ready(){all.find(x=>x.name==='module'&&x.value==='job_specific_questions').checked=true;elements.tenantId.value='tenant123';elements.visibleLabel.value='Example - Test (tenant123)';elements.confirmed.checked=true;elements.authorized.checked=true;events.change()}
 return {elements,calls,ready,all,ok:elements.download,cancel:elements.cancel};
}
test('starts empty, blocks invalid selection and has inline OK',()=>{const f=fixture(async()=>({ok:true,json:async()=>({ok:true})}));assert.match(html,/>OK - Continue<\/button>/);assert.equal(f.ok.disabled,true);assert.equal(f.all.filter(x=>x.name==='module'&&x.checked).length,0);f.ready();assert.equal(f.ok.disabled,false)});
test('OK posts exactly selected module and mode to this local run, prevents duplicate clicks',async()=>{const f=fixture(async()=>({ok:true,json:async()=>({ok:true})}));f.ready();const p=f.ok.click();f.ok.click();await p;assert.equal(f.calls.length,1);assert.equal(f.calls[0].url,'/run/abc');assert.equal(f.calls[0].opts.credentials,'omit');const body=JSON.parse(f.calls[0].opts.body);assert.deepEqual(body.modules,['job_specific_questions']);assert.equal(body.mode,'Analyze');assert.equal(body.tenantId,'tenant123');assert.equal(f.ok.disabled,true);assert.match(f.elements.feedback.textContent,/Selection accepted/)});
test('cancel posts cancellation',async()=>{const f=fixture(async()=>({ok:true,json:async()=>({ok:true})}));await f.cancel.click();assert.deepEqual(JSON.parse(f.calls[0].opts.body),{cancel:true});assert.match(f.elements.feedback.textContent,/Run cancelled/)});
test('server rejection permits correction and retry',async()=>{let reject=true;const f=fixture(async()=>({ok:!reject,json:async()=>({ok:!reject,message:'Invalid settings'})}));f.ready();await f.ok.click();assert.equal(f.ok.disabled,false);assert.match(f.elements.feedback.textContent,/Invalid settings/);reject=false;await f.ok.click();assert.match(f.elements.feedback.textContent,/Selection accepted/);assert.equal(f.calls.length,2)});
