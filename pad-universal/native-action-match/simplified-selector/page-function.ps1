# Use the already verified source for shared styling and the eight module definitions.
function Get-SRDirectWebPage([string]$Path) {
    $html=[IO.File]::ReadAllText($Path,[Text.Encoding]::UTF8)
    $bodyIndex=$html.IndexOf('<body>',[StringComparison]::Ordinal)
    $listIndex=$html.IndexOf('const modules=[',[StringComparison]::Ordinal)
    $listEnd=$html.IndexOf('const $=id=>',[StringComparison]::Ordinal)
    if($bodyIndex -lt 0 -or $listIndex -lt 0 -or $listEnd -le $listIndex){throw 'Verified operation page format differs.'}
    $head=$html.Substring(0,$bodyIndex)
    $spec=$html.Substring($listIndex,$listEnd-$listIndex)
    $head=$head.Replace('</style>','header{padding-block:14px}main{margin:14px auto;gap:14px;grid-template-columns:1.2fr 1fr}section,footer{padding:16px}#modules{display:grid;gap:6px}.module{color:#142537;background:white;border:1px solid #d4dfe6!important;border-radius:8px;text-align:left;width:100%;padding:8px 12px;align-items:center;font-weight:500}.module[aria-pressed=true],.mode[aria-pressed=true]{background:#e2f1f4;border-color:#336b87!important;box-shadow:inset 3px 0 #336b87}.module:hover,.mode:hover{border-color:#336b87!important}.mode{color:#142537;background:white;border:1px solid #c3d0d9;padding:9px 16px}.module small{display:block;font-weight:400;font-size:12px}.module .tag{font-weight:500}.actions{display:flex;gap:10px}#cancel{color:#334155;background:#e2e8f0}#download{min-width:140px}footer{position:sticky;bottom:10px;z-index:2}#tenant{margin-bottom:7px}#feedback{min-height:18px}@media(max-width:760px){main{grid-template-columns:1fr}footer{position:static}.module .tag{white-space:normal}}</style>')
    $body=@'
<body><header><h1>SR Complete Automation</h1></header><main>
<section><h2>Select modules</h2><div id="modules" aria-label="Configuration modules"></div></section>
<section><h2>Run settings</h2><label class="field">Operation</label>
<div class="mode-grid" role="group" aria-label="Operation"><button class="mode" type="button" aria-pressed="true" data-mode="Analyze">Analyze</button><button class="mode" type="button" aria-pressed="false" data-mode="Create">Create</button><button class="mode" type="button" aria-pressed="false" data-mode="Update">Update</button></div>
<label class="field" for="tenant" id="targetLabel">Target tenant</label><input id="tenant" type="text" maxlength="350" autocomplete="off" spellcheck="false" placeholder="Paste the tenant ID or exact tenant banner">
<p class="hint">Check the detected banner or paste the full banner ending in (ID). For test tenants you can also use the ID or, where allowed, the exact test label.</p>
<p id="modehelp">Analyze prepares the plan without saving.</p>
<p class="hint">By clicking OK, you confirm that this is your authorized tenant and you may use this integration. Create and Update require separate approval before saving.</p></section>
<footer><div><div id="count">0 modules selected</div><div id="feedback" role="status" aria-live="polite"></div></div><div class="actions"><button id="cancel" type="button">Cancel</button><button id="download" type="button">OK - Continue</button></div></footer></main>
<script>
'use strict';
'@
    $js=@'
const $=id=>document.getElementById(id),norm=x=>x.normalize('NFKC').replace(/\s+/g,' ').trim();
const chosen=new Set();let mode='Analyze',busy=false,finished=false;
modules.forEach(([id,name,description,capability])=>{const row=document.createElement('button');row.type='button';row.className='module';row.setAttribute('aria-pressed','false');row.setAttribute('data-module',id);const words=document.createElement('span'),strong=document.createElement('strong'),small=document.createElement('small');strong.textContent=name;small.textContent=description;words.append(strong,small);const tag=document.createElement('span');tag.className='tag'+(capability!=='Supported'?' gate':'');tag.textContent=capability;row.append(words,tag);row.addEventListener('click',()=>{if(busy||finished)return;chosen.has(id)?chosen.delete(id):chosen.add(id);row.setAttribute('aria-pressed',String(chosen.has(id)));update()});$('modules').append(row)});
const modeButtons=[...document.querySelectorAll('[data-mode]')];modeButtons.forEach(b=>b.addEventListener('click',()=>{if(busy||finished)return;mode=b.getAttribute('data-mode');modeButtons.forEach(x=>x.setAttribute('aria-pressed',String(x===b)));update()}));
function parseTarget(value){const v=norm(value),id=/^[A-Za-z0-9_-]{3,100}$/,m=v.match(/\(([A-Za-z0-9_-]{3,100})\)$/);if(m&&v.length<=350)return {id:m[1]};if(id.test(v))return {id:v};if(v.length<=180&&/\b(dev|test|demo|sandbox)\b/i.test(v))return {id:''};return null}
function selection(){return {schema:'SR_SIMPLE_SELECTION_V2',modules:modules.filter(m=>chosen.has(m[0])).map(m=>m[0]),mode,tenant:norm($('tenant').value),intent:'AUTHORIZED_TARGET_AND_INTEGRATION'}}
function group(s){return s.modules.includes('access_groups')}
function validate(s){if(!s.modules.length)return 'Select at least one module.';const t=parseTarget(s.tenant);if(group(s)&&!t?.id)return 'Access Groups require the tenant ID in every mode.';if(!t)return 'Enter the tenant ID or exact visible tenant banner.';if(s.mode!=='Analyze'&&!t.id&&s.modules.includes('communication_templates'))return 'Template saves need a banner containing the ID.';return ''}
const detected='__AUTO__';
if(detected[0]!=='_'&&detected)$('tenant').value=new TextDecoder().decode(Uint8Array.from(atob(detected),c=>c.charCodeAt(0)));
function update(){const s=selection();$('targetLabel').textContent=group(s)?'Tenant ID required for Access Groups':'Target tenant';$('count').textContent=s.modules.length+' module'+(s.modules.length===1?'':'s')+' selected';$('modehelp').textContent=mode==='Analyze'?'Analyze prepares the plan without saving.':mode==='Create'?'Create new supported configurations after plan approval.':'Update supported existing configurations after plan approval.';$('feedback').textContent='';$('feedback').className='';$('download').disabled=busy||finished}
async function sendSelection(cancel){
 if(busy||finished)return;
 const s=selection(),err=cancel?'':validate(s);if(err){$('feedback').textContent=err;return}
 busy=true;update();$('cancel').disabled=true;$('feedback').textContent=cancel?'Cancelling...':'Sending selection to PAD...';
 try{
  const response=await fetch(location.pathname,{method:'POST',headers:{'Content-Type':'application/json'},credentials:'omit',cache:'no-store',redirect:'error',body:JSON.stringify(cancel?{cancel:true}:s)});
  const result=await response.json();
  if(!response.ok||!result.ok)throw new Error(result.message||'Selection not accepted.');
  finished=true;document.querySelectorAll('input,button').forEach(x=>x.disabled=true);
  $('feedback').textContent=cancel?'Run cancelled. You can close this tab.':'Selection accepted. PAD is preparing the plan.';$('feedback').className='good';
 }catch(e){busy=false;update();$('cancel').disabled=false;$('feedback').textContent=e.message||'PAD did not receive the selection. Try again.';$('feedback').className=''}
}
$('tenant').addEventListener('input',update);$('download').addEventListener('click',()=>sendSelection(false));$('cancel').addEventListener('click',()=>sendSelection(true));update();
</script></body></html>
'@
    return $head+$body+$spec+$js
}
