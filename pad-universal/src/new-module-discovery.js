/* Read-only authorized Settings editor diagnostic. Open each editor/dropdown manually.
   No click, network call, cookies/session storage, entered field value, editor body, or raw DOM export.
   Review output for confidential configuration labels before sharing. */
(function(){
 'use strict';
 if(location.protocol!=='https:'||!['www.smartrecruiters.com','smartrecruiters.com'].includes(location.hostname)||!location.pathname.startsWith('/settings/')) throw Error('Open authorized test tenant Settings first.');
 const nodes=[],seen=new Set();
 function walk(r){if(seen.has(r))return;seen.add(r);for(const e of r.querySelectorAll('*')){if(nodes.length>=15000)throw Error('Bounded diagnostic limit.');nodes.push(e);if(e.shadowRoot)walk(e.shadowRoot);}}
 walk(document);
 const visible=e=>e.isConnected&&e.getClientRects().length>0&&!e.hidden&&getComputedStyle(e).display!=='none'&&getComputedStyle(e).visibility!=='hidden';
 if(nodes.some(e=>visible(e)&&e.matches('input[type=password]')))throw Error('Authentication screen; no output.');
 const secret=/password|credential|authorization|cookie|session|secret|token/i;
 const clean=x=>String(x||'').replace(/[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/g,'[redacted email]').replace(/[a-f0-9]{24}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}/gi,'[redacted id]').replace(/\s+/g,' ').trim().slice(0,200);
 const label=e=>e.getAttribute('aria-label')||e.getAttribute('label')||e.labels?.[0]?.textContent||e.getAttribute('data-test')||'';
 const selectors='input,textarea,select,button,[role=combobox],[role=checkbox],[role=radio],[role=switch],[contenteditable=true],spl-select,spl-input,spl-checkbox,spl-radio';
 const controls=nodes.filter(e=>visible(e)&&e.matches(selectors)&&!secret.test(label(e))&&e.type!=='password').map(e=>{
  const out={tag:e.tagName,role:e.getAttribute('role'),label:clean(label(e)),dataTest:clean(e.getAttribute('data-test')),type:e.type||null,disabled:e.disabled===true||e.getAttribute('aria-disabled')==='true',required:e.required===true||e.getAttribute('aria-required')==='true'};
  // Labels only, not selected/entered values. Only options of relevant type/validation/visibility/placement controls.
  if(e.tagName==='SELECT'&&/type|validation|visibility|placement|required|language|channel/i.test(label(e)))out.optionLabels=[...e.options].map(v=>clean(v.textContent));
  return out;
 });
 const report={kind:'READ_ONLY_MODULE_CONTROL_METADATA',version:1,route:clean(location.pathname),controls,scope:'Visible controls; no entered values or editor content; no requests or writes.'};
 console.log(JSON.stringify(report,null,2));return report;
})();
