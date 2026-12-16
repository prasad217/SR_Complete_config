/* Paste into the existing authorized test tab's DevTools Console. Read-only DOM snapshot.
   No requests, clicks, form changes, cookies, storage, authentication headers or tokens.
   Review output locally. It can contain configuration labels: do not commit the output. */
(function () {
 'use strict';
 if(location.protocol!=='https:'||!['www.smartrecruiters.com','smartrecruiters.com'].includes(location.hostname)||!location.pathname.startsWith('/settings/'))throw Error('Open the Settings page in the authorized SmartRecruiters test session.');
 const nodes=[],seen=new Set();function walk(root){if(seen.has(root))return;seen.add(root);for(const e of root.querySelectorAll('*')){if(nodes.length>=15000)throw Error('Page exceeds bounded diagnostic size.');nodes.push(e);if(e.shadowRoot)walk(e.shadowRoot);}}walk(document);
 const visible=e=>e.getClientRects().length>0&&!e.hidden&&getComputedStyle(e).display!=='none';
 const clean=x=>String(x||'').replace(/[a-f0-9]{24}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}/gi,'{redacted-id}').replace(/[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/g,'{redacted-email}').slice(0,240);
 const sensitive=/password|secret|token|credential|authorization|cookie|session/i;
 if(nodes.some(e=>visible(e)&&e.matches('input[type=password]')))throw Error('Authentication screen: no diagnostic collected.');
 const label=e=>e.getAttribute('aria-label')||e.labels?.[0]?.textContent||e.getAttribute('label')||e.getAttribute('data-test')||'';
 const relevant=/reject|knock|delay|email|organi[sz]|criteria|branch|required|visib|language|template|upload|availability|country|department/i;
 const controls=nodes.filter(e=>visible(e)&&e.matches('input,select,textarea,[role=combobox],spl-select')&&relevant.test(label(e))&&!sensitive.test(label(e))).map(e=>{const l=label(e),out={tag:e.tagName,label:clean(l),type:e.type||null,disabled:e.disabled===true,required:e.required===true,dataTest:clean(e.getAttribute('data-test'))};
 // Values are collected only for documented delay/language option enums, never entered text or filenames.
 if(e.tagName==='SELECT'&&/delay|language/i.test(l))out.options=[...e.options].map(o=>({label:clean(o.textContent),value:clean(o.value),disabled:o.disabled}));
 if(e.type==='file')out.accept=e.getAttribute('accept');return out;});
 const messages=nodes.filter(e=>visible(e)&&e.matches('[role=alert],[role=status],[data-test*=error]')&&/duplicate|already|overlap|cannot|must|required|invalid|restrict|reject|knock/i.test(e.textContent||'')&&!sensitive.test(e.textContent||'')).map(e=>clean(e.textContent));
 const report={kind:'READ_ONLY_DOM_DIAGNOSTIC',schemaVersion:1,at:new Date().toISOString(),origin:location.origin,route:clean(location.pathname),controls,messages:[...new Set(messages)],evidenceBoundary:'Visible DOM only; network contracts, upload bodies and persisted record verification NOT_CAPTURED. No writes performed.'};
 console.log(JSON.stringify(report,null,2));return report;
})();
