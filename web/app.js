"use strict";
const $=id=>document.getElementById(id);
const S={session:null,features:[],operations:[],feature:null,op:null,group:"read",bodyMode:"form",params:{},body:null,files:{},plan:null,result:null,chat:[],category:"all",epoch:0,sequence:0,lastRequest:null};
const groupFor=m=>["GET","HEAD","OPTIONS"].includes(m)?"read":m==="POST"?"create":["PUT","PATCH"].includes(m)?"update":"delete";
const groupNames={read:"View & find",create:"Create / send",update:"Update",delete:"Delete / deactivate"};
const fieldKinds={job_fields:"job",application_fields:"application",offer_fields:"offer"};
const icons={fields:['M4 4h16v16H4z','M8 8h8M8 12h8M8 16h4'],briefcase:['M4 7h16v13H4z','M9 7V4h6v3M4 12h16M10 12v3h4v-3'],people:['M16 20v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M16 5a4 4 0 0 1 0 8M22 20v-2a4 4 0 0 0-3-3.9','M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0'],calendar:['M4 5h16v16H4zM8 3v4M16 3v4M4 10h16M8 14h3M14 14h2M8 17h3'],document:['M6 3h8l4 4v14H6zM14 3v5h5M9 12h6M9 16h6'],building:['M5 21V4h14v17M2 21h20M9 8h1M14 8h1M9 12h1M14 12h1M10 21v-5h4v5'],pin:['M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 0 1 16 0z','M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0'],shield:['M12 3 3 7v6c0 5 9 9 9 9s9-4 9-9V7zM8 12l3 3 5-6'],flow:['M3 3h6v5H3zM15 16h6v5h-6zM3 16h6v5H3zM6 8v4h12v4M6 12v4'],globe:['M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M3 12h18M12 3a18 18 0 0 1 0 18 18 18 0 0 1 0-18'],chat:['M21 12a8 8 0 0 1-8 8H7l-4 3v-7a8 8 0 1 1 18-4zM7 10h10M7 14h6'],bell:['M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M9 21h6'],check:['M20 6 9 17l-5-5'],star:['m12 3 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z'],activity:['M2 12h5l3-8 4 16 3-8h5'],chart:['M4 20V4M4 20h17M8 16v-5M13 16V7M18 16v-9'],plug:['M8 3v5M16 3v5M5 8h14v4a7 7 0 0 1-14 0zM12 19v3'],link:['m9 15 6-6M8 17l-2 2a4 4 0 0 1-6-6l4-4a4 4 0 0 1 6 0M16 7l2-2a4 4 0 0 1 6 6l-4 4a4 4 0 0 1-6 0'],list:['M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1']};
function el(tag,attrs={},...children){const n=document.createElement(tag);for(const[k,v]of Object.entries(attrs)){if(v===undefined||v===null)continue;if(k==='class')n.className=v;else if(k==='text')n.textContent=v;else n.setAttribute(k,v);}for(const x of children.flat()){if(x===null||x===undefined)continue;n.append(x instanceof Node?x:document.createTextNode(String(x)));}return n;}
function icon(name){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');for(const d of icons[name]||icons.plug){const p=document.createElementNS(svg.namespaceURI,'path');p.setAttribute('d',d);svg.append(p);}return svg;}
function toast(message){$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,7000);}
async function api(path,data){const epoch=S.epoch;const opts=data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json','X-SR-CSRF':S.session?.csrf||''},body:JSON.stringify(data)};let response;try{response=await fetch(path,opts);}catch(_){throw Error('The app is not responding. If the free server is waking up, wait a moment and retry.');}let value;try{value=await response.json();}catch(_){throw Error('The server returned an unreadable response. Please retry.');}if(!response.ok){const e=Error(value.error||'Request failed.');e.details=value.details;e.code=value.code;e.status=response.status;throw e;}if(epoch!==S.epoch&&path!='/api/session')throw Error('Connection changed. Run this request again.');return value;}
async function busy(button,task,area){if(button?.disabled)return;const was=button?.disabled;if(button)button.disabled=true;try{return await task();}catch(e){if(area){area.hidden=false;area.replaceChildren(el('strong',{},e.message),...(e.details||[]).map(d=>el('div',{},d.field+': '+d.message)));}else toast(e.message);}finally{if(button)button.disabled=!!was;if(button?.id==='run-action')button.disabled=!S.op?.executable;if(button?.id==='apply-plan')updateApply();}}
function save(name,value,type='application/json'){const content=type==='application/json'?JSON.stringify(value,null,2):value,url=URL.createObjectURL(new Blob([content],{type}));const a=el('a',{href:url,download:name});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
function featureName(id){return S.features.find(f=>f.id===id)?.name||id;}
function short(value){if(value===undefined||value===null)return '—';if(typeof value==='object')return JSON.stringify(value);return String(value);}
function fieldLabel(f){return typeof f.label==='object'?f.label.en||Object.values(f.label)[0]:f.label||f.name||f.title||f.key||f.id||'Unnamed';}
function fieldType(f){return f.type&&typeof f.type==='object'?f.type.id||f.type.name||'':f.type||'—';}
// Field definitions are presented as business data. Vendor action URLs are never followed.
function humanLabel(value){return String(value).replace(/_/g,' ').toLowerCase().replace(/\b\w/g,c=>c.toUpperCase());}
function fieldStatus(field){return field.active===true?'Active':field.active===false?'Inactive':'Status not provided';}
function availabilityView(value){
 const box=el('div',{class:'field-availability'});
 if(!value||typeof value!=='object')return box;
 if(value.toUsers)box.append(el('p',{},el('strong',{},'Users: '),value.toUsers==='ALL'?'All users':humanLabel(value.toUsers)));
 const contexts=value.context||value.contexts;
 if(Array.isArray(contexts)&&contexts.length)box.append(el('p',{},el('strong',{},'Used in: '),contexts.map(humanLabel).join(' · ')));
 const rules=value.forOrgFields;
 if(Array.isArray(rules)&&rules.length){
  const details=el('details',{class:'field-scope'},el('summary',{},'Organization field rules ('+rules.length+')'));
  const list=el('ul');
  for(const rule of rules.slice(0,20)){
   const values=rule.values||{},items=collection(values)||[];
   const summary=values.all===true?'All values':items.length?items.map(x=>typeof x==='object'?fieldLabel(x):String(x)).slice(0,8).join(', '):'No specific values returned';
   list.append(el('li',{},el('strong',{},rule.label||rule.key||'Field '+(rule.id||'not specified')),el('span',{},summary)));
  }
  if(rules.length>20)list.append(el('li',{},'Showing 20 rules. The full response contains '+rules.length+'.'));
  details.append(list);box.append(details);
 }
 return box;
}
function fieldCard(field,kind,detail=false){
 const card=el('article',{class:'field-card','data-field-id':field.id,'data-field-active':field.active===true?'true':field.active===false?'false':'unknown'});
 card.append(el('div',{class:'field-card-heading'},el('h3',{},fieldLabel(field)),el('span',{class:'field-status '+(field.active===false?'is-inactive':field.active===true?'is-active':'is-unknown')},fieldStatus(field))));
 const tags=el('div',{class:'field-tags'});
 if(field.category)tags.append(el('span',{},humanLabel(field.category)+' field'));
 if(field.type)tags.append(el('span',{},humanLabel(fieldType(field))));
 for(const [key,yes,no] of [['visible','Visible','Hidden'],['required','Required','Optional']])if(typeof field[key]==='boolean')tags.append(el('span',{},field[key]?yes:no));
 if(tags.children.length)card.append(tags);
 if(!field.type)card.append(el('p',{class:'field-note'},'Field type is not supplied by this API.'));
 const identifiers=el('details',{class:'field-identifiers'},el('summary',{},'Field identifiers'));
 const pairs=el('dl');for(const [key,value] of [['ID',field.id],['Key',field.key]])if(value!==undefined)pairs.append(el('dt',{},key),el('dd',{},value));identifiers.append(pairs);card.append(identifiers);
 if(field.availability)card.append(availabilityView(field.availability));
 else if(Array.isArray(field.contexts))card.append(availabilityView({context:field.contexts}));
 const actions=el('div',{class:'field-card-actions'});
 if(!detail&&kind!=='offer')actions.append(el('button',{class:'button secondary small','data-view-field':field.id,'data-field-kind':kind},'View details'));
 if(kind!=='offer'&&field.actions?.values?.method==='GET')actions.append(el('button',{class:'button secondary small','data-field-values':field.id,'data-field-kind':kind},'View choices'));
 if(kind==='job'&&!S.session?.read_only)actions.append(el('button',{class:'text-button','data-edit-field':field.id},'Update'));
 if(actions.children.length)card.append(actions);
 return card;
}
function fieldCards(fields,kind,limit=15,detail=false){
 const box=el('div',{class:'field-card-list'}),grid=el('div',{class:'field-card-grid'});
 for(const field of fields.slice(0,limit))if(field&&typeof field==='object')grid.append(fieldCard(field,kind,detail));
 if(!fields.length)box.append(el('p',{class:'empty'},'No fields match the requested selection.'));
 else box.append(grid);
 if(fields.length>limit)box.append(el('p',{class:'field-note'},'Showing '+limit+' of '+fields.length+' matching fields. Use the full API response for all returned records.'));
 return box;
}
function fieldDefinitionView(result){
 if(result.operation?.method!=='GET')return null;
 const match=/^\/configuration\/(job|candidate|offer)-properties(\/\{id\})?$/.exec(result.operation.path||'');
 if(!match)return null;
 const kind=match[1]==='candidate'?'application':match[1],list=collection(result.data);
 if(list)return fieldCards(list,kind,15);
 if(result.data&&typeof result.data==='object'&&result.data.id)return fieldCards([result.data],kind,1,true);
 return null;
}

function collection(data){if(Array.isArray(data))return data;if(data&&typeof data==='object'){if(data.id!==undefined&&!['content','items','results'].some(k=>Array.isArray(data[k])))return null;for(const k of ['content','items','properties','data','results','candidates','jobs','users','groups','approvals','careerSites','sites','offers','interviews','values','elements'])if(Array.isArray(data[k]))return data[k];}return null;}
function displayLabel(key){return humanLabel(String(key).replace(/([a-z0-9])([A-Z])/g,'$1 $2').replace(/[-.]/g,' '));}
const technicalKeys=new Set(['actions','_links','links']);
function valueView(value,depth=0){
 if(value===null||value===undefined)return el('span',{class:'result-muted'},'Not provided');
 if(typeof value==='boolean')return el('span',{class:'result-status'},value?'Yes':'No');
 if(typeof value!=='object')return el('span',{class:'result-value'},String(value));
 if(depth>=4)return el('span',{class:'result-muted'},'More detail is available in the full API response.');
 if(Array.isArray(value)){
  if(!value.length)return el('span',{class:'result-muted'},'None returned');
  const simple=value.every(x=>x===null||typeof x!=='object');
  if(simple)return el('span',{class:'result-value'},value.slice(0,8).map(x=>x===null?'Not provided':String(x)).join(' · ')+(value.length>8?' · +'+(value.length-8)+' more in full response':''));
  const details=el('details',{class:'result-nested'},el('summary',{},value.length+' '+(value.length===1?'item':'items'))),list=el('ol');
  for(const item of value.slice(0,20))list.append(el('li',{},valueView(item,depth+1)));
  if(value.length>20)list.append(el('li',{class:'result-muted'},'Showing 20 items; all items are in the full API response.'));
  details.append(list);return details;
 }
 const entries=Object.entries(value);if(!entries.length)return el('span',{class:'result-muted'},'No details returned');
 const title=value.label||value.name||value.title||value.displayName||value.id;
 const details=el('details',{class:'result-nested'},el('summary',{},typeof title==='string'?title:'View details ('+entries.length+')'));
 details.append(recordView(value,depth+1));return details;
}
function recordView(record,depth=0){
 const box=el('dl',{class:'result-record'}),technical=[];
 for(const [key,value] of Object.entries(record)){
  if(technicalKeys.has(key)){technical.push([key,value]);continue;}
  box.append(el('dt',{},displayLabel(key)),el('dd',{},valueView(value,depth)));
 }
 if(technical.length){const details=el('details',{class:'result-nested result-technical'},el('summary',{},'API links'));for(const [key,value] of technical)details.append(el('div',{},displayLabel(key),valueView(value,depth)));box.append(el('dt',{},'Technical details'),el('dd',{},details));}
 return box;
}
function genericResultView(result,limit=100){
 const list=collection(result.data);
 if(!list){if(result.data&&typeof result.data==='object')return recordView(result.data);return el('p',{class:'helper'},result.data===null?'The API returned no response body.':short(result.data));}
 if(!list.length)return el('div',{class:'empty'},el('strong',{},'No records returned'),el('p',{},'The API request succeeded, but returned no matching records. Check the selected IDs and filters. This result alone does not tell us whether the feature is configured.'));
 const objects=list.some(x=>x&&typeof x==='object'&&!Array.isArray(x));
 if(!objects)return valueView(list);
 const priority=['label','name','title','firstName','lastName','refNumber','status','type','id'];
 const found=[...new Set(list.flatMap(x=>x&&typeof x==='object'?Object.keys(x):['value']))].filter(k=>!technicalKeys.has(k));
 const sorted=[...priority.filter(k=>found.includes(k)),...found.filter(k=>!priority.includes(k))],keys=sorted.slice(0,5);
 const extra=found.some(k=>!keys.includes(k))||list.some(x=>x&&Object.keys(x).some(k=>technicalKeys.has(k)));
 const table=el('table',{},el('thead',{},el('tr',{},...keys.map(k=>el('th',{},displayLabel(k))),extra?el('th',{},'Details'):null)),el('tbody',{},...list.slice(0,limit).map(row=>{const item=row&&typeof row==='object'?row:{value:row};return el('tr',{},...keys.map(k=>el('td',{},valueView(item[k]))),extra?el('td',{},el('details',{class:'result-nested'},el('summary',{},'All details'),recordView(item))):null);}))); 
 const box=el('div',{class:'readable-result'},el('div',{class:'table-wrap'},table));
 if(list.length>limit)box.append(el('p',{class:'field-note'},'Showing '+limit+' of '+list.length+' returned records. Open the full API response or download for every record.'));
 if(result.data?.totalFound>list.length)box.append(el('p',{class:'field-note'},'The API returned '+list.length+' of '+result.data.totalFound+' matching records. More pages exist; this is not the complete list.'));
 return box;
}
async function refresh(){const generation=S.chatGeneration;const d=await api('/api/session');S.session=d;S.features=d.features;if(generation===S.chatGeneration)S.chat=d.assistant.messages;renderStatus();renderCards();renderActivity();return d;}
function renderStatus(){
 const live=S.session.mode==='live';
 const demoOnly=S.session.preview;
 const auth=$('auth-type');
 const oauth=auth.querySelector('[value="oauth_client"]');
 oauth.disabled=S.session.read_only;
 if(oauth.disabled&&auth.value===oauth.value){
  auth.value='api_key';
  auth.dispatchEvent(new Event('change'));
 }$('mode-badge').textContent=live?'Live instance':'Demo data';$('mode-badge').classList.toggle('live',live);$('connection-button').textContent=live?(S.session.company.name||'Connected instance'):demoOnly?'Demo mode':'Connect instance';$('mode-notice').textContent=demoOnly?'This preview uses sample data. Use the hosted Workbench or start the local server without --demo-only to connect.':S.session.read_only?(live?'Connected to '+(S.session.company.name||'your instance')+' · READ-ONLY LOCK: viewing and searching only.':'READ-ONLY LOCK · sample data until connected.'):live?'Connected to '+(S.session.company.name||'your instance')+' · '+(S.session.writes?(S.session.review_live_writes?'Live changes enabled for this session. Review and approve each change before sending.':'Chat field creation and updates are enabled; other actions ask for confirmation.'):'Read access active. Enable live changes in Connection to submit approved writes.'):'You’re exploring sample data. Connect your instance to read your actual SmartRecruiters configuration.';$('connected-company').textContent=S.session.company.name||'Company identity unavailable';$('connection-state').textContent=live?(S.session.verified?'Company ID verified · '+S.session.company.id:'Company identity was not verified; changes are blocked.'):'Sample data only';$('write-policy').textContent=S.session.read_only?'Read-only lock: changes are blocked by the server and cannot be enabled here.':S.session.review_live_writes?'Every live change requires a reviewed request and typed confirmation.':'Completed job-field create/update requests can run from chat. Other changes ask for confirmation in the conversation.';$('enable-writes').checked=S.session.writes;$('enable-writes').disabled=!!S.session.read_only||!live||!S.session.verified;$('coverage-pill').textContent=S.session.summary.total+' documented operations';$('footer-coverage').textContent=S.session.summary.available+' current customer operations · snapshot 3 Dec 2026';$('chat-context').textContent=S.feature?featureName(S.feature):live?(S.session.company.name||'Connected instance'):'Demo workspace';$('chat-engine').textContent=S.session.model?'Local AI · '+S.session.model:'Guided API chat · no model required';}
function resetConnection(){S.epoch++;S.sequence++;S.feature=null;S.op=null;S.result=null;S.plan=null;S.lastRequest=null;S.chat=[];S.chatData={};S.choices=null;S.operations=[];$('home-view').hidden=false;$('feature-view').hidden=true;$('result-table').replaceChildren();$('result-summary').textContent='Run a read or ask a question to see the answer here.';$('chat-thread').replaceChildren();if($('plan-dialog').open)$('plan-dialog').close();const demo=S.session.mode==='demo';$('enrich-job').value=demo?'demo-job-001':'';$('salary-candidate').value=demo?'demo-candidate-001':'';$('salary-job').value=demo?'demo-job-001':'';$('salary-basic').value=demo?'40':'';$('salary-hra').value=demo?'50':'';$('salary-period').value=demo?'ANNUAL':'';$('salary-currency').value=demo?'INR':'';for(const id of['salary-ctc','salary-basic-field','salary-hra-field','salary-special-field'])$(id).replaceChildren(el('option',{value:''},'Load application fields'));$('enrich-choices').replaceChildren();renderChat();}
function showPage(name){if(!['features','inventory','workflows','activity','questions','configure'].includes(name))name='features';for(const p of document.querySelectorAll('.page'))p.hidden=p.id!=='page-'+name;for(const b of document.querySelectorAll('nav .nav'))b.classList.toggle('active',b.dataset.page===name);history.replaceState(null,'','#'+name);document.title=(name==='features'&&S.feature?featureName(S.feature):name.charAt(0).toUpperCase()+name.slice(1))+' · SR Workbench';window.scrollTo({top:0,behavior:'instant'});if(name==='inventory')busy(null,loadInventory);if(name==='activity')busy(null,refresh);if(name==='questions')busy(null,loadQuestionWorkspace);if(name==='configure')busy(null,loadConfigurationProjects);}
function renderCards(){const query=$('feature-search').value.toLowerCase();const config=new Set(['job_fields','application_fields','offer_fields','departments','locations','hiring_processes','access_groups','sources','career_sites','job_ad_fields','custom_scopes','company','common_elements']);const list=S.features.filter(f=>(f.name+' '+f.description).toLowerCase().includes(query)&&(S.category==='all'?!f.reference_only:S.category==='reference'?f.reference_only:S.category==='fields'?config.has(f.id):!config.has(f.id)&&!f.reference_only));$('feature-grid').replaceChildren(...(list.length?list.map(f=>el('button',{class:'feature-card'+(f.reference_only?' reference':''),'data-feature':f.id},el('div',{class:'feature-top'},el('span',{class:'feature-icon'},icon(f.icon)),el('span',{class:'feature-op-count'},f.available?f.available+' actions':f.count+' documented')),el('h2',{},f.name),el('p',{},f.description),el('div',{class:'method-row'},...(f.reference_only?[el('span',{class:'reference-chip'},'Reference only')]:f.methods.map(m=>el('span',{class:'method '+m},m)))))):[el('p',{class:'empty'},'No features match. Try another word.')]));}
function showHome(){S.chatLocation='home';S.feature=null;S.op=null;$('home-view').hidden=false;$('feature-view').hidden=true;renderStatus();showPage('features');}
async function clearActionConversation(){S.chatGeneration=(S.chatGeneration||0)+1;S.chat=[];S.chatData={};S.result=null;S.plan=null;$('result-table').replaceChildren();$('result-summary').textContent='Choose an action to load its result.';$('raw-response').hidden=true;$('download-result').hidden=true;$('pagination').hidden=true;renderChat();await api('/api/assistant/clear',{});}
async function openFeature(id,options={}){const seq=++S.sequence;if(!options.preserveConversation)await clearActionConversation();const data=await api('/api/catalog',{feature:id});if(seq!==S.sequence)return;S.feature=id;S.chatLocation='feature';S.operations=data.operations;S.group=options.method?groupFor(options.method):'read';if(!S.operations.some(o=>groupFor(o.method)===S.group&&o.executable))S.group=groupFor(S.operations.find(o=>o.executable)?.method||S.operations[0]?.method||'GET');$('home-view').hidden=true;$('feature-view').hidden=false;$('feature-title').textContent=featureName(id);$('feature-description').textContent=S.features.find(f=>f.id===id)?.description||'';$('feature-count').textContent=S.operations.length+' documented operations';$('feature-reference').hidden=!S.features.find(f=>f.id===id)?.reference_only;$('feature-reference').textContent='This is a published partner or legacy contract. Its operations are listed for reference; the customer API executor cannot run them.';$('field-find-form').hidden=!fieldKinds[id];$('field-find').value='';S.result=null;$('result-title').textContent='Results';$('result-summary').textContent='Run a read or ask a question to see the answer here.';$('result-table').replaceChildren();$('raw-response').hidden=true;$('download-result').hidden=true;$('pagination').hidden=true;renderMethods();renderStatus();showPage('features');inlineConversation();renderChat();renderActionChoices();await chooseDefaultOperation(options.operationId,options.prefill);}
function renderMethods(){const groups=['read','create','update','delete'].filter(g=>S.operations.some(o=>groupFor(o.method)===g&&(o.executable||S.features.find(f=>f.id===S.feature)?.reference_only)));$('method-tabs').replaceChildren(...groups.map(g=>{const ops=S.operations.filter(o=>groupFor(o.method)===g&&o.executable),methods=[...new Set(ops.map(o=>o.method))];return el('button',{class:'action-tab'+(S.group===g?' active':''),'data-method-group':g},groupNames[g],el('span',{class:'pill-count'},methods.join(' / ')));}));}
async function chooseDefaultOperation(id,prefill){let list=S.operations.filter(o=>groupFor(o.method)===S.group&&(o.executable||S.features.find(f=>f.id===S.feature)?.reference_only||o.id===id));list.sort((a,b)=>(a.path.includes('{')?1:0)-(b.path.includes('{')?1:0)||a.path.length-b.path.length||a.title.localeCompare(b.title));$('operation-select').replaceChildren(...list.map(o=>el('option',{value:o.id},o.title+(o.executable?'':' · reference only'))));$('operation-count').textContent=list.length+' '+(list.length===1?'action':'actions');if(id&&list.some(o=>o.id===id))$('operation-select').value=id;const selected=$('operation-select').value;if(selected)await selectOperation(selected,prefill);else{$('action-empty').hidden=false;$('operation-detail').hidden=true;}}
async function openReferenceOperation(id,prefill){const op=S.operations.find(o=>o.id===id)||await api('/api/operation',{id});if(S.feature!==op.feature||$('page-features').hidden)await openFeature(op.feature,{skipRead:true,method:op.method,operationId:id,prefill});else{S.group=groupFor(op.method);renderMethods();await chooseDefaultOperation(id,prefill);}showPage('features');}
async function openOperation(id,prefill={}){return startAction(id,prefill);}
function flatten(schema){if(!schema||typeof schema!=='object')return {};if(!schema.allOf)return schema;const out={...schema,properties:{...(schema.properties||{})},required:[...(schema.required||[])]};for(const x of schema.allOf){const c=flatten(x);Object.assign(out.properties,c.properties||{});out.required.push(...(c.required||[]));out.type=out.type||c.type;}delete out.allOf;out.required=[...new Set(out.required)];return out;}
function field(schema,name,required,seed,depth=0){schema=flatten(schema);const box=el('div',{class:'field-wrap'}),body=el('div',{class:required?'':'optional-content'});let include=required||seed!==undefined,control,get;const title=el('span',{},name,required?el('span',{class:'required'},' *'):null);if(!required){const toggle=el('input',{type:'checkbox','aria-label':'Include '+name});toggle.checked=include;body.hidden=!include;box.append(el('label',{class:'optional-label'},toggle,title,el('small',{},'optional')));toggle.addEventListener('change',()=>{include=toggle.checked;body.hidden=!include;syncInputs();});}
 if(depth<6&&(schema.type==='object'||schema.properties)&&schema.properties&&!schema.oneOf&&!schema.anyOf){const children=[],set=el('fieldset',{class:'object-fields'},el('legend',{},name));for(const[k,v]of Object.entries(schema.properties)){if(v.readOnly||v.format==='binary')continue;const child=field(v,k,(schema.required||[]).includes(k),seed?.[k],depth+1);children.push([k,child]);set.append(child.node);}body.append(set);get=()=>Object.fromEntries(children.map(([k,c])=>[k,c.get()]).filter(([,v])=>v!==undefined));}
 else if(schema.enum){control=el('select',{'aria-label':name},el('option',{value:''},'Choose a value'),...schema.enum.map(v=>el('option',{value:JSON.stringify(v)},v===null?'null':String(v))));if(seed!==undefined)control.value=JSON.stringify(seed);get=()=>control.value===''?undefined:JSON.parse(control.value);}
 else if(schema.type==='boolean'){control=el('select',{'aria-label':name},el('option',{value:''},'Choose yes or no'),el('option',{value:'true'},'Yes'),el('option',{value:'false'},'No'));if(seed!==undefined)control.value=String(seed);get=()=>control.value===''?undefined:control.value==='true';}
 else if(schema.type==='array'&&schema.items?.type==='object'&&!schema.items.oneOf&&!schema.items.anyOf&&depth<5){const items=[],list=el('div'),add=el('button',{type:'button',class:'button secondary small'},'Add item');const append=value=>{const c=field(schema.items,'Item '+(items.length+1),true,value,depth+1),wrap=el('div',{class:'array-item'}),remove=el('button',{class:'text-button',type:'button'},'Remove item');const entry={c,wrap};remove.addEventListener('click',()=>{items.splice(items.indexOf(entry),1);wrap.remove();});items.push(entry);wrap.append(c.node,remove);list.append(wrap);syncInputs();};add.addEventListener('click',()=>append());body.append(el('p',{class:'helper'},name),list,add);if(Array.isArray(seed))for(const v of seed)append(v);get=()=>items.map(x=>x.c.get());}
 else if(schema.type==='array'&&['string','number','integer'].includes(schema.items?.type)&&!schema.items.enum){control=el('textarea',{'aria-label':name,rows:3,placeholder:'One value per line'});if(Array.isArray(seed))control.value=seed.join('\n');get=()=>control.value.trim()?control.value.split('\n').filter(x=>x.trim()).map(v=>schema.items.type==='string'?v.trim():Number(v)):[];}
 else if(schema.type==='array'||schema.type==='object'||schema.oneOf||schema.anyOf||!schema.type){control=el('textarea',{'aria-label':name,rows:4,class:'code',spellcheck:'false',placeholder:schema.type==='array'?'Enter a JSON array, e.g. ["value"]':'Enter a JSON value, e.g. "Salary", 100, true, or {"key":"value"}'});if(seed!==undefined)control.value=JSON.stringify(seed,null,2);get=()=>{if(!control.value.trim())return undefined;try{return JSON.parse(control.value);}catch(_){throw Error(name+' must contain a valid JSON value.');}};}
 else{const numeric=['number','integer'].includes(schema.type);control=el('input',{type:numeric?'number':'text','aria-label':name,step:schema.type==='integer'?'1':numeric?'any':null,placeholder:schema.format||'Enter '+name,min:numeric?schema.minimum:null,max:numeric?schema.maximum:null,minlength:!numeric?schema.minLength:null,maxlength:!numeric?schema.maxLength:null});if(seed!==undefined&&seed!==null)control.value=String(seed);get=()=>control.value===''?undefined:numeric?Number(control.value):control.value;}
 if(control){control.required=!!required;body.append(el('label',{},required?title:el('span',{class:'sr-only'},name),control));}if(schema.description)body.append(el('span',{class:'field-description'},String(schema.description).slice(0,300)));box.append(body);return {node:box,get:()=>include?get():undefined};}
function seedParameter(p,prefill){if(prefill!==undefined)return prefill;const raw=p.schema?.default;const safeDefault=(p.schema?.type==='array'&&!Array.isArray(raw))||(p.schema?.type==='object'&&(raw===null||Array.isArray(raw)||typeof raw!=='object'))?undefined:raw;if(S.session.mode!=='demo')return safeDefault;if(p.name==='jobId'||p.name==='job_id')return 'demo-job-001';if(p.name==='candidateId'||p.name==='candidate_id')return 'demo-candidate-001';if(p.name==='id'&&S.feature==='job_fields')return 'salary';if(p.schema?.format==='uuid')return '00000000-0000-4000-8000-000000000001';if(p.name==='limit')return Math.min(20,p.schema?.maximum||20);return safeDefault;}
async function selectOperation(id,prefill={}){const seq=++S.sequence;const op=await api('/api/operation',{id});if(seq!==S.sequence)return;S.op=op;S.params={};S.bodyMode='form';$('action-empty').hidden=true;$('operation-detail').hidden=false;$('operation-description').textContent=op.description;$('operation-method').textContent=op.method;$('operation-method').className='method '+op.method;$('operation-path').textContent=op.path;$('operation-blocked').hidden=op.executable;$('operation-blocked').textContent=op.blocked.join(' ');$('run-action').textContent=op.write?'Preview change':'Run read';$('run-action').disabled=!op.executable||!!(S.session.read_only&&op.write);$('sensitive-control').hidden=!op.sensitive||op.write;$('allow-sensitive').checked=false;$('form-error').hidden=true;$('full-schema').textContent='';$('operation-scopes').textContent='Published OAuth scopes: '+(op.scopes.join(', ')||'No scope declared in this operation.');$('operation-id').textContent=op.id;$('parameter-fields').replaceChildren();$('optional-fields').replaceChildren();let optional=0;for(const p of op.parameters){const group={path:'path_params',query:'query',header:'headers'}[p.in];if(!group)continue;const seed=seedParameter(p,prefill[group]?.[p.name]);const c=field(p.schema,p.name,!!p.required,seed);(S.params[group]??=[]).push([p.name,c]);(p.required?$('parameter-fields'):$('optional-fields')).append(c.node);if(!p.required)optional++;}$('optional-parameters').hidden=!optional;$('optional-parameters').open=false;$('request-media').replaceChildren(...op.media.map(m=>el('option',{value:m},m)));if(prefill.content_type&&op.media.includes(prefill.content_type))$('request-media').value=prefill.content_type;renderBody(prefill.body);syncInputs();}
function renderBody(seed){S.files={};$('body-fields').replaceChildren();$('file-fields').replaceChildren();$('body-json').value=seed===undefined?'':JSON.stringify(seed,null,2);$('body-section').hidden=!S.op.media.length;if(!S.op.media.length){S.body=null;return;}const media=$('request-media').value,schema=flatten(S.op.schemas[media]||{});$('media-label').hidden=S.op.media.length<2;const addFile=(key,description)=>{const input=el('input',{type:'file','aria-label':description});S.files[key]=input;$('file-fields').append(el('label',{},description,input),el('p',{class:'helper'},'10 MB per file; 18 MB total request.'));};if(media==='multipart/form-data')for(const[k,v]of Object.entries(schema.properties||{}))if(v.format==='binary')addFile(k,v.description||k);if(['application/octet-stream','application/pdf'].includes(media)){addFile('file','File to upload');S.body=null;}else if(media==='application/json-patch+json')S.body=patchEditor(seed);else S.body=field(schema,'Request values',true,seed);if(S.body)$('body-fields').append(S.body.node);setBodyMode(S.bodyMode);}
function patchEditor(seed){const box=el('div'),items=[],list=el('div'),add=el('button',{class:'button secondary small',type:'button'},'Add another change');const paths=S.feature==='job_fields'?['/label','/key','/active','/visible','/required']:S.feature==='jobs'?['/title','/industry','/function','/experienceLevel','/typeOfEmployment','/location','/compensation']:[];const append=(value={})=>{const entry={};const op=el('select',{'aria-label':'Change operation'},...['add','replace','remove','test','copy','move'].map(x=>el('option',{value:x},{add:'Set value',replace:'Replace existing value',remove:'Remove value',test:'Test current value',copy:'Copy value',move:'Move value'}[x])));op.value=value.op||'add';const path=el('input',{'aria-label':'Field path',placeholder:paths.join(', ')||'/fieldName'});path.value=value.path||'';path.required=true;const typ=el('select',{'aria-label':'Value type'},...['text','number','boolean','json','null'].map(x=>el('option',{value:x},x==='json'?'Object / array (JSON)':x.charAt(0).toUpperCase()+x.slice(1))));const input=el('textarea',{'aria-label':'New value',rows:2,placeholder:'Enter the new value'}),from=el('input',{'aria-label':'Source field path',placeholder:'/sourceField'}),wrap=el('div',{class:'patch-row'}),remove=el('button',{class:'icon-button',type:'button','aria-label':'Remove this change'},'×');if(value.value!==undefined){typ.value=value.value===null?'null':typeof value.value==='object'?'json':typeof value.value;input.value=typeof value.value==='object'?JSON.stringify(value.value):String(value.value);}if(value.from)from.value=value.from;const inputLabel=el('label',{},'New value',input),typeLabel=el('label',{},'Value type',typ),fromLabel=el('label',{},'Source path',from);const update=()=>{const needs=!['remove','copy','move'].includes(op.value);inputLabel.hidden=!needs||typ.value==='null';typeLabel.hidden=!needs;fromLabel.hidden=!['copy','move'].includes(op.value);input.required=needs&&typ.value!=='null';from.required=!fromLabel.hidden;syncInputs();};op.addEventListener('change',update);typ.addEventListener('change',update);remove.addEventListener('click',()=>{items.splice(items.indexOf(entry),1);wrap.remove();});entry.get=()=>{const result={op:op.value,path:path.value.trim()};if(['copy','move'].includes(op.value))result.from=from.value.trim();else if(op.value!=='remove'){if(typ.value==='text')result.value=input.value;else if(typ.value==='number'){if(!input.value.trim()||!Number.isFinite(Number(input.value)))throw Error('Enter a valid number for '+path.value);result.value=Number(input.value);}else if(typ.value==='boolean'){if(!['true','false','yes','no'].includes(input.value.toLowerCase().trim()))throw Error('Boolean values must be yes/no or true/false.');result.value=['true','yes'].includes(input.value.toLowerCase().trim());}else if(typ.value==='null')result.value=null;else{try{result.value=JSON.parse(input.value);}catch(_){throw Error('Enter valid JSON for '+path.value);}}}return result;};items.push(entry);wrap.append(el('div',{class:'patch-top'},el('label',{},'Change',op),remove),el('label',{},'Field path',path),typeLabel,inputLabel,fromLabel);list.append(wrap);update();};box.append(el('p',{class:'helper'},'Choose what to change. A path such as /label identifies a field in the record.'),list,add);add.addEventListener('click',()=>append());if(Array.isArray(seed)&&seed.length)seed.forEach(append);else append();return {node:box,get:()=>items.map(x=>x.get())};}
function setBodyMode(mode){S.bodyMode=mode;$('body-fields').hidden=mode!=='form';$('body-json-wrap').hidden=mode!=='json';$('form-mode').classList.toggle('active',mode==='form');$('json-mode').classList.toggle('active',mode==='json');syncInputs();}
function syncInputs(){const form=$('operation-form');if(!form)return;for(const input of form.querySelectorAll('input,select,textarea')){let hidden=false;for(let p=input.parentElement;p&&p!==form;p=p.parentElement)if(p.hidden)hidden=true;input.disabled=hidden;}}
async function collect(){const data={operation_id:S.op.id};for(const group of['path_params','query','headers'])data[group]=Object.fromEntries((S.params[group]||[]).map(([k,c])=>[k,c.get()]).filter(([,v])=>v!==undefined));if(S.op.media.length){data.content_type=$('request-media').value;if(S.bodyMode==='json'){if($('body-json').value.trim()){try{data.body=JSON.parse($('body-json').value);}catch(_){throw Error('The request body must contain valid JSON.');}}}else if(S.body)data.body=S.body.get();data.files={};for(const[k,input]of Object.entries(S.files)){const f=input.files[0];if(!f)continue;if(f.size>10*1024*1024)throw Error('Each upload must be 10 MB or smaller.');const bytes=new Uint8Array(await f.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));data.files[k]={name:f.name,type:f.type||'application/octet-stream',data:btoa(binary)};}}data.allow_sensitive=$('allow-sensitive').checked;return data;}
function renderFieldResult(r){S.result=r;$('result-title').textContent=r.query?'Field search':'Available fields';let text=r.query?(r.exact_matches.length?'Found '+r.exact_matches.length+' exact '+(r.exact_matches.length===1?'match':'matches')+' for “'+r.query+'”.':r.related_matches.length?'No exact match. These field names contain “'+r.query+'”.':'No matching field was returned.'):'Showing '+r.matches.length+' field definitions.';text+=' '+(r.mode==='demo'?'Demo data.':'Read from your connected instance.')+' Checked '+r.scanned+' definitions.';if(!r.complete)text+=' The API indicates more records; absence is not conclusive.';$('result-summary').textContent=text;const table=el('table',{},el('thead',{},el('tr',{},...['Field','Type','Status',''].map(x=>el('th',{},x)))));const body=el('tbody');for(const f of r.matches)body.append(el('tr',{},el('td',{},el('strong',{},fieldLabel(f)),el('small',{},'Key: '+(f.key||'—')),el('small',{},'ID: '+f.id)),el('td',{},fieldType(f)),el('td',{},el('span',{class:'status'+(f.active===false?' inactive':'')},f.active===false?'Inactive':f.active===true?'Active':'Not specified')),el('td',{},el('button',{class:'text-button','data-view-field':f.id,'data-field-kind':r.field_kind},'View'),r.field_kind==='job'&&!S.session.read_only?el('button',{class:'text-button','data-edit-field':f.id},'Update'):null)));table.append(body);$('result-table').replaceChildren(fieldCards(r.matches,r.field_kind,100));$('download-result').hidden=false;$('raw-response').hidden=false;$('raw-response').open=false;$('result-json').textContent=JSON.stringify(r.data,null,2);$('pagination').hidden=true;}
function renderResult(r){S.result=r;$('result-title').textContent=r.operation?.title||'API response';$('result-summary').textContent='HTTP '+r.status+' · '+(r.mode==='demo'?'Demo response':'Connected instance')+(r.verification?' · '+r.verification:'');$('download-result').hidden=false;$('raw-response').hidden=false;$('raw-response').open=false;$('result-json').textContent=r.format==='binary'?'Download '+r.filename+' · '+r.bytes+' bytes':typeof r.data==='string'?r.data:JSON.stringify(r.data,null,2);if(r.format==='binary')$('result-table').replaceChildren(el('p',{class:'notice neutral'},'A file is ready to download.'));else $('result-table').replaceChildren(genericResultView(r));const cursor=r.data&&typeof r.data==='object'&&!Array.isArray(r.data)?r.data.nextPageId||r.data.nextPage||r.data.next:null;const op=S.op;const cursorParam=op?.parameters.find(p=>p.in==='query'&&['pageId','page_id'].includes(p.name));S.next=cursor&&typeof cursor==='string'&&cursorParam?{cursor,param:cursorParam.name}:null;$('pagination').hidden=!S.next;$('pagination-note').textContent='More records are available.';const definitions=fieldDefinitionView(r);if(definitions)$('result-table').replaceChildren(definitions);}
function showPlan(p){S.plan={...p,used:false};$('plan-mode').textContent=p.mode==='demo'?'DEMO · REVIEW SIMULATION':'LIVE INSTANCE · REVIEW CHANGE';$('plan-title').textContent=p.operation.title;$('plan-company').textContent=(p.company.name||'Company')+' · '+(p.company.id||'ID unavailable');$('plan-method').textContent=p.method;$('plan-method').className='method '+p.method;$('plan-path').textContent=p.path;$('plan-before').textContent=p.before===null?'A matching pre-read snapshot is not available for this action.':JSON.stringify(p.before,null,2);$('plan-body').textContent=p.body===null?'No request body.':JSON.stringify(p.body,null,2);$('plan-files').textContent=p.files?.map(f=>f.name+' · '+f.bytes+' bytes · SHA-256 '+f.sha256).join('\n')||'';$('confirm-label').textContent='Type '+p.confirmation+' to confirm';$('confirm-word').value='';$('confirm-reviewed').checked=false;$('plan-outcome').hidden=true;$('salary-summary').hidden=!p.amounts;if(p.amounts)$('salary-summary').replaceChildren(...Object.entries(p.amounts).map(([k,v])=>el('div',{class:'salary-amount'},el('small',{},k.toUpperCase()),el('strong',{},Number(v).toLocaleString(undefined,{maximumFractionDigits:2})),el('small',{},p.currency+' · '+p.period.toLowerCase()))));updateApply();$('plan-dialog').showModal();}
function updateApply(){if(!S.plan)return;const live=S.session.mode==='live',allowed=!S.session.read_only&&(!live||S.session.writes&&S.session.verified);$('apply-plan').disabled=S.plan.used||!allowed||!$('confirm-reviewed').checked||$('confirm-word').value!==S.plan.confirmation;$('apply-plan').textContent=S.plan.used?'Submitted':live?'Apply change':'Apply demo change';if(!allowed){$('plan-outcome').hidden=false;$('plan-outcome').className='notice amber';$('plan-outcome').textContent='Enable live changes for the verified company in Connection before applying.';}}
async function loadInventory(){const data=await api('/api/catalog',{query:$('inventory-search').value.trim()});S.inventory=data.operations;renderInventory();}
function renderInventory(){const kind=$('inventory-kind').value,ops=(S.inventory||[]).filter(o=>kind==='all'||(kind==='current'?o.executable:!o.executable));$('inventory-count').textContent=ops.length+' operations';$('inventory-body').replaceChildren(...ops.map(o=>el('tr',{},el('td',{},featureName(o.feature)),el('td',{},el('span',{class:'method '+o.method},o.method)),el('td',{},el('strong',{},o.title),el('small',{},el('code',{},o.path))),el('td',{},el('span',{class:o.executable?'status':'reference-chip'},o.executable?'Current customer':o.deprecated?'Deprecated':'Partner / callback')),el('td',{},el('button',{class:'text-button','data-operation':o.id},'Open')))));}
function renderActivity(){const list=S.session.activity||[];$('activity-list').replaceChildren(...(list.length?list.map(x=>el('div',{class:'activity-row'},el('time',{},new Date(x.time).toLocaleString()),el('div',{},el('strong',{},x.operation),el('small',{},x.path)),el('div',{},x.outcome,el('small',{},x.mode)))):[el('p',{class:'empty'},'Your reads and reviewed changes will appear here.')]));}
function renderChat(){const target=$('chat-thread');if(!S.chat.length){const fields=!S.feature||S.feature==='job_fields';target.replaceChildren(el('div',{class:'chat-welcome'},el('span',{class:'spark large'},'✦'),el('h3',{},S.feature?featureName(S.feature):'Just ask.'),el('p',{},fields?'“Is there a job field named Salary?”':'Choose an action above. I’ll ask for the IDs, filters or other details it needs.'),fields?el('p',{},'I’ll check the configuration and show you what I find.'):null,fields?el('button',{class:'suggestion','data-prompt':'Is there a job field named Salary?'},'Find the Salary job field'):null));target.scrollTop=0;return;}target.replaceChildren(...S.chat.map(m=>{const div=el('div',{class:'chat-message '+m.role+(m.blocked?' blocked':'')},el('div',{class:'message-label'},m.role==='user'?'YOU':'WORKBENCH'),el('div',{class:'message-text'},m.text));if(Array.isArray(m.fields))div.append(fieldCards(m.fields,m.source_path?.includes('job-properties')?'job':m.source_path?.includes('offer-properties')?'offer':'application'));if(m.source_path)div.append(el('div',{class:'chat-source'},'Source: GET '+m.source_path));if(m.plan_id)div.append(el('button',{class:'button primary small','data-plan':m.plan_id},'Review change'));if(m.proposal_form)div.append(el('button',{class:'button secondary small','data-open-reference':m.proposal_form,'data-prefill':JSON.stringify(m.prefill||{})},'Review suggested inputs'));if(m.open_operation)div.append(el('button',{class:'text-button','data-operation':m.open_operation,'data-prefill':JSON.stringify(m.prefill||{})},'Open action form'));if(m.result&&S.chatData[m.result.receipt_id])div.append(miniResponse(S.chatData[m.result.receipt_id]));if(m.confirm_plan){div.append(el('div',{class:'chat-proposal'},el('strong',{},m.proposal?.action||'Confirm action'),el('p',{class:'helper'},m.proposal?.target||''),m.proposal?.values?el('pre',{class:'code'},JSON.stringify(m.proposal.values,null,2)):null),el('button',{class:'button primary small','data-confirm-chat':m.confirm_plan},'Confirm action'));}if(m.choices?.length)div.append(el('div',{class:'chat-answer-options'},...m.choices.map(v=>{const b=el('button',{class:'button secondary small','data-answer':v},v);b.disabled=m!==S.chat[S.chat.length-1];return b;})));if(m.open_reference)div.append(el('button',{class:'text-button','data-open-reference':m.open_reference},'Advanced API reference'));if(m.blocked&&m.code)div.append(el('p',{class:'helper'},'Request status: '+m.code+(m.status?' · HTTP '+m.status:'')));if(m.result)div.append(el('button',{class:'text-button','data-receipt':m.result.receipt_id},'View API response'));for(const op of m.operations||[])div.append(el('button',{class:'text-button','data-operation':op.id},op.title));for(const d of m.details||[])div.append(el('p',{class:'helper'},d.field+': '+d.message));return div;}));target.scrollTop=target.scrollHeight;}
async function ask(message){if(!message.trim())return;const generation=S.chatGeneration;$('chat-panel').classList.add('mobile-open');$('chat-input').value='';inlineConversation();const data=await api('/api/assistant',{message,feature:S.feature||''});if(generation!==S.chatGeneration)return;if(data.reply.result)S.chatData[data.reply.result.receipt_id]=data.reply.result;S.chat=data.messages;renderChat();if(data.reply.fields){const kind=data.reply.source_path.includes('job-properties')?'job_fields':data.reply.source_path.includes('offer-properties')?'offer_fields':'application_fields';if(S.feature!==kind)await openFeature(kind,{skipRead:true,preserveConversation:true});renderFieldResult({matches:data.reply.fields,exact_matches:[],related_matches:data.reply.fields,query:'',field_kind:fieldKinds[kind],mode:data.reply.mode,scanned:data.reply.scanned,complete:data.reply.complete,data:data.reply.fields});$('result-summary').textContent=data.reply.text;}else if(data.reply.result){const result=data.reply.result;if(S.feature!==result.operation.feature)await openFeature(result.operation.feature,{skipRead:true,preserveConversation:true});renderResult(result);}await refresh();}
async function loadChoices(){const choices=await api('/api/lookups',{});S.choices=choices;const names={industry:'Industry',function:'Function',experienceLevel:'Experience level',typeOfEmployment:'Employment type'};$('enrich-choices').replaceChildren(...Object.entries(names).map(([key,name])=>el('label',{},name,el('select',{'data-enrich-key':key,'aria-label':name},el('option',{value:''},'Keep current value'),...choices[key].map(x=>el('option',{value:x.id},fieldLabel(x)))))));}
async function loadSalaryFields(){const r=await api('/api/fields',{kind:'application'}),fields=r.matches.filter(f=>['NUMBER','CURRENCY'].includes(String(fieldType(f)).toUpperCase())&&f.active!==false);for(const[id,key]of [['salary-ctc','ctc'],['salary-basic-field','basic'],['salary-hra-field','hra'],['salary-special-field','special']]){const select=$(id),current=select.value;select.replaceChildren(el('option',{value:''},'Choose an application field'),...fields.map(f=>el('option',{value:f.id},fieldLabel(f)+' · '+fieldType(f))));if(fields.some(f=>f.id===current))select.value=current;else if(S.session.mode==='demo'&&fields.some(f=>f.id===key))select.value=key;}}
function salarySettings(){return {candidate_id:$('salary-candidate').value.trim(),job_id:$('salary-job').value.trim(),mapping:{ctc:$('salary-ctc').value,basic:$('salary-basic-field').value,hra:$('salary-hra-field').value,special:$('salary-special-field').value},basic_percent:$('salary-basic').value,hra_percent:$('salary-hra').value,period:$('salary-period').value,currency:$('salary-currency').value.trim()};}
function workflow(name){for(const n of ['job','salary','events'])$('workflow-'+n).hidden=name!==n;for(const b of document.querySelectorAll('[data-workflow]'))b.classList.toggle('active',b.dataset.workflow===name);if(name==='salary'&&!$('salary-ctc').value&&S.session.mode==='demo')busy(null,loadSalaryFields);if(name==='events'&&typeof loadAutomation==='function')busy(null,loadAutomation);}
document.addEventListener('click',event=>{const b=event.target.closest('button');if(!b)return;if(b.dataset.page){showPage(b.dataset.page);return;}if(b.dataset.feature||b.dataset.openFeature)busy(b,()=>openFeature(b.dataset.feature||b.dataset.openFeature));if(b.dataset.category){S.category=b.dataset.category;for(const x of $('feature-filters').children)x.classList.toggle('active',x===b);renderCards();}if(b.dataset.methodGroup)busy(b,async()=>{await clearActionConversation();S.group=b.dataset.methodGroup;renderMethods();renderActionChoices();await chooseDefaultOperation();});if(b.dataset.operation){let prefill={};try{prefill=JSON.parse(b.dataset.prefill||'{}');}catch(_){}busy(b,()=>openOperation(b.dataset.operation,prefill));}if(b.dataset.prompt)busy($('send-chat'),()=>ask(b.dataset.prompt));if(b.dataset.plan)busy(b,async()=>showPlan(await api('/api/plan',{id:b.dataset.plan})));if(b.dataset.close)$(b.dataset.close).close();if(b.dataset.workflow)workflow(b.dataset.workflow);if(b.dataset.viewField)busy(b,async()=>{const kind=b.dataset.fieldKind||'job',paths={job:'/configuration/job-properties/{id}',application:'/configuration/candidate-properties/{id}'};if(kind==='offer'){await openFeature('offer_fields');return;}const op=(await api('/api/catalog',{feature:kind==='job'?'job_fields':'application_fields'})).operations.find(o=>o.method==='GET'&&o.path===paths[kind]);await openOperation(op.id,{path_params:{id:b.dataset.viewField}});});if(b.dataset.fieldValues)busy(b,async()=>{const kind=b.dataset.fieldKind==='application'?'application':'job';const path=kind==='job'?'/configuration/job-properties/{id}/values':'/configuration/candidate-properties/{id}/values';const op=(await api('/api/catalog',{feature:kind==='job'?'job_fields':'application_fields'})).operations.find(o=>o.method==='GET'&&o.path===path);if(!op)throw Error('This field has no registered choices API.');await openOperation(op.id,{path_params:{id:b.dataset.fieldValues}});});if(b.dataset.editField)busy(b,()=>openOperation('configuration:configuration.job-properties.update',{path_params:{id:b.dataset.editField}}));if(b.dataset.receipt)busy(b,async()=>{const r=await api('/api/receipt',{id:b.dataset.receipt});if(r.operation?.feature&&S.feature!==r.operation.feature)await openFeature(r.operation.feature,{skipRead:true});renderResult(r);if($('advanced-api')){$('advanced-api').open=true;$('advanced-api').scrollIntoView({block:'start',behavior:'smooth'});}});});
$('feature-search').addEventListener('input',renderCards);$('back-features').addEventListener('click',showHome);$('operation-select').addEventListener('change',()=>busy(null,()=>selectOperation($('operation-select').value)));$('request-media').addEventListener('change',()=>renderBody());$('form-mode').addEventListener('click',()=>setBodyMode('form'));$('json-mode').addEventListener('click',()=>{if(!$('body-json').value.trim()){try{const value=S.body?.get();if(value!==undefined)$('body-json').value=JSON.stringify(value,null,2);}catch(_){}}setBodyMode('json');});$('operation-form').addEventListener('change',syncInputs);
$('operation-form').addEventListener('submit',event=>{event.preventDefault();$('form-error').hidden=true;busy(event.submitter,async()=>{const data=await collect();S.lastRequest=structuredClone(data);if(S.op.write)showPlan(await api('/api/prepare',data));else renderResult(await api('/api/read',data));await refresh();},$('form-error'));});
$('load-schema').addEventListener('click',event=>busy(event.currentTarget,async()=>{$('full-schema').textContent=JSON.stringify(await api('/api/schema',{id:S.op.id}),null,2);}));
$('field-find-form').addEventListener('submit',event=>{event.preventDefault();busy(event.submitter,async()=>{const r=await api('/api/fields',{kind:fieldKinds[S.feature],query:$('field-find').value.trim()});renderFieldResult(r);await refresh();});});$('all-fields').addEventListener('click',event=>busy(event.currentTarget,async()=>{$('field-find').value='';renderFieldResult(await api('/api/fields',{kind:fieldKinds[S.feature]}));await refresh();}));
$('download-result').addEventListener('click',()=>{const r=S.result;if(!r)return;if(r.format==='binary'){const bytes=Uint8Array.from(atob(r.data),c=>c.charCodeAt(0));save(r.filename||'api-file.bin',bytes,r.content_type||'application/octet-stream');}else save(r.filename||'api-response.json',r.data,r.format==='text'?r.content_type||'text/plain':'application/json');});$('next-page').addEventListener('click',event=>busy(event.currentTarget,async()=>{if(!S.next||!S.lastRequest)throw Error('Run the read form first to continue its pagination.');const request=structuredClone(S.lastRequest);request.query??={};request.query[S.next.param]=S.next.cursor;if(request.operation_id==='jobs:jobs.all')request.query.sort='job_id';S.lastRequest=request;renderResult(await api('/api/read',request));await refresh();}));
$('confirm-reviewed').addEventListener('change',updateApply);$('confirm-word').addEventListener('input',updateApply);$('export-plan').addEventListener('click',()=>save('change-preview.json',S.plan));$('apply-plan').addEventListener('click',event=>busy(event.currentTarget,async()=>{const result=await api('/api/apply',{plan_id:S.plan.id,confirmed:$('confirm-reviewed').checked,confirmation:$('confirm-word').value});S.plan.used=true;$('plan-outcome').hidden=false;$('plan-outcome').className='notice '+(result.verified?'':'amber');$('plan-outcome').textContent=(result.mode==='demo'?'Demo: ':'')+result.verification;renderResult(result);await refresh();updateApply();},$('plan-outcome')));
$('inventory-search').addEventListener('input',()=>{clearTimeout(loadInventory.timer);loadInventory.timer=setTimeout(()=>busy(null,loadInventory),180);});$('inventory-kind').addEventListener('change',renderInventory);$('export-activity').addEventListener('click',()=>save('workbench-activity.json',S.session.activity));
$('quick-ask').addEventListener('submit',event=>{event.preventDefault();const value=$('quick-question').value.trim();if(value)busy(event.submitter,()=>ask(value));});$('chat-form').addEventListener('submit',event=>{event.preventDefault();const message=$('chat-input').value.trim();if(message)busy(event.submitter,()=>ask(message));});$('chat-input').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();$('chat-form').requestSubmit();}});$('chat-toggle').addEventListener('click',()=>(inlineConversation(),showPage('features'),$('chat-panel').scrollIntoView({behavior:'smooth',block:'start'})));$('clear-chat').addEventListener('click',event=>busy(event.currentTarget,async()=>{const r=await api('/api/assistant/clear',{});S.chat=r.messages;renderChat();}));
$('connection-button').addEventListener('click',()=>{
 if(S.session?.preview){toast('This preview uses sample data. Use a connection-enabled Workbench to connect SmartRecruiters.');return;}
 $('connection-dialog').showModal();
});$('auth-type').addEventListener('change',()=>{$('client-id-wrap').hidden=$('auth-type').value!=='oauth_client';$('client-id').required=$('auth-type').value==='oauth_client';});$('connection-form').addEventListener('submit',event=>{event.preventDefault();busy(event.submitter,async()=>{const data={auth_type:$('auth-type').value,secret:$('credential').value,client_id:$('client-id').value,expected_company_id:$('expected-company').value};$('credential').value='';$('client-id').value='';const result=await api('/api/connect',data);S.session={...S.session,...result};resetConnection();await refresh();$('connection-dialog').close();showHome();toast('Connected. Your API permissions determine the actions you can use.');});});$('restore-demo').addEventListener('click',event=>busy(event.currentTarget,async()=>{const result=await api('/api/disconnect',{});S.session={...S.session,...result};resetConnection();await refresh();$('connection-dialog').close();showHome();}));$('enable-writes').addEventListener('change',event=>busy(null,async()=>{try{const r=await api('/api/writes',{enabled:event.target.checked});S.session={...S.session,...r};renderStatus();updateApply();}catch(e){event.target.checked=S.session.writes;throw e;}}));
function openProviderSettings(){
 const status=S.session?.assistant?.providers;
 const labels={available:'Available',discoverable:'Discover models',local_edition_only:'Local edition only',
  registration_required:'Local registration required',hosted_approval_required:'Program approval required',paid_disabled:'Disabled',unconfigured:'Unconfigured'};
 const providers=status?.providers||[];
 $('provider-status').replaceChildren(...providers.map(provider=>
  el('li',{},provider.label+' · '+(provider.id===status.selected?'Selected':labels[provider.state]))));
 const localAvailable=providers.some(provider=>provider.id==='ollama'&&provider.state==='discoverable');
 $('discover-models').hidden=!localAvailable;
 $('model-form').hidden=!localAvailable;
 const select=$('model-choice');
 if(status?.model&&!Array.from(select.options).some(option=>option.value===status.model)){
  select.append(el('option',{value:status.model},status.model));
 }
 select.value=status?.model||'';
 $('model-dialog').showModal();
}
$('assistant-settings').addEventListener('click',openProviderSettings);$('discover-models').addEventListener('click',event=>busy(event.currentTarget,async()=>{const r=await api('/api/models',{});$('model-choice').replaceChildren(el('option',{value:''},'Built-in field lookup'),...r.models.map(x=>el('option',{value:x},x)));$('model-choice').value=S.session.model||'';if(!r.models.length)toast('No local models found. Download a local chat model through Ollama first.');}));$('model-form').addEventListener('submit',event=>{event.preventDefault();busy(event.submitter,async()=>{await api('/api/model',{model:$('model-choice').value});await refresh();$('model-dialog').close();});});
$('load-choices').addEventListener('click',event=>busy(event.currentTarget,loadChoices));$('enrich-location-toggle').addEventListener('change',()=>$('enrich-location').hidden=!$('enrich-location-toggle').checked);$('enrich-form').addEventListener('submit',event=>{event.preventDefault();busy(event.submitter,async()=>{const fields={};for(const select of $('enrich-choices').querySelectorAll('select'))if(select.value)fields[select.dataset.enrichKey]=select.value;if($('enrich-location-toggle').checked)fields.location=$('enrich-location-id').value.trim()?{identifier:$('enrich-location-id').value.trim()}:{city:$('enrich-city').value.trim(),countryCode:$('enrich-country').value.trim()};showPlan(await api('/api/enrichment',{job_id:$('enrich-job').value.trim(),fields}));await refresh();});});$('load-salary-fields').addEventListener('click',event=>busy(event.currentTarget,loadSalaryFields));$('salary-form').addEventListener('submit',event=>{event.preventDefault();busy(event.submitter,async()=>{showPlan(await api('/api/salary',salarySettings()));await refresh();});});
// Business actions use a conversation. The schema editor is an optional reference.
S.chatData={};
function setupConversation(){
 const view=$('feature-view'),tabs=$('method-tabs'),grid=view.querySelector('.action-grid');
 const actions=el('div',{id:'action-choices',class:'action-choice-grid'}),host=el('div',{id:'feature-conversation'}),details=el('details',{id:'advanced-api',class:'technical advanced-api'},el('summary',{},'Advanced API tools & response details'));
 tabs.after(actions,host,details);details.append(grid);details.prepend($('field-find-form'));
 const home=el('div',{id:'home-conversation'});$('quick-ask').after(home);home.append($('chat-panel'));home.hidden=true;
 $('chat-panel').classList.add('inline-chat');
 $('run-action').textContent='Run API read';
 $('chat-form').querySelector('textarea').placeholder='Tell me what you want to do, or answer the question…';
 const upload=el('input',{id:'chat-file',type:'file','aria-label':'Attach a file for the current action',hidden:''});
 const attach=el('button',{id:'attach-chat',type:'button',class:'text-button'},'Attach file');attach.addEventListener('click',()=>upload.click());
 upload.addEventListener('change',()=>busy($('send-chat'),async()=>{const file=upload.files[0];if(!file)return;if(file.size>10*1024*1024)throw Error('Files must be 10 MB or smaller.');const bytes=new Uint8Array(await file.arrayBuffer());let binary='';for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));const result=await api('/api/assistant',{message:'Attached '+file.name,feature:S.feature||'',files:{file:{name:file.name,type:file.type||'application/octet-stream',data:btoa(binary)}}});upload.value='';acceptChat(result);await refresh();}));
 $('chat-form').after(attach,upload);
}
function inlineConversation(){const panel=$('chat-panel');const host=S.chatLocation==='workflow'?$('workflow-conversation'):S.feature?$('feature-conversation'):$('home-conversation');if(host){host.append(panel);host.hidden=false;}panel.classList.add('mobile-open');panel.hidden=false;}
function actionTitle(op){return op.title.replace(/job propert(?:ies|y)/gi,'job field').replace(/candidate propert(?:ies|y)/gi,'application field').replace(/a interview/g,'an interview');}
function renderActionChoices(){const active=S.features.find(f=>f.id===S.feature)?.reference_only;const list=S.operations.filter(o=>groupFor(o.method)===S.group&&(o.executable||active));$('action-choices').replaceChildren(...list.map(op=>el('button',{class:'chat-action','data-start-operation':op.id},el('span',{class:'method '+op.method},op.method),el('strong',{},actionTitle(op)),el('small',{},S.session.read_only&&op.write?'Read-only: blocked':op.executable?'Start conversation':'View reference'))));}
function acceptChat(data){if(data.reply?.result){S.chatData[data.reply.result.receipt_id]=data.reply.result;S.result=data.reply.result;}S.chat=data.messages||[];renderChat();inlineConversation();}
async function startAction(id,prefill={}){const op=await api('/api/operation',{id});await clearActionConversation();const generation=S.chatGeneration;if(S.feature!==op.feature)await openFeature(op.feature,{skipRead:true,method:op.method,preserveConversation:true});if(generation!==S.chatGeneration)return;inlineConversation();try{const data=await api('/api/chat/start',{id,prefill});if(generation!==S.chatGeneration)return;acceptChat(data);await refresh();}catch(e){if(generation!==S.chatGeneration)return;S.chat=[{role:'assistant',text:op.title+' could not complete: '+e.message,blocked:true,details:e.details,code:e.code,status:e.status}];renderChat();}$('chat-panel').scrollIntoView({block:'start',behavior:'smooth'});$('chat-input').focus({preventScroll:true});}
function miniResponse(r){const box=el('div',{class:'chat-api-result'});if(r.operation)box.append(el('div',{class:'chat-source'},r.operation.title+' · '+r.operation.method+' '+r.operation.path));if(r.format==='binary'){box.append(el('p',{class:'helper'},'File ready: '+r.filename+' · '+r.bytes+' bytes'));return box;}const definitions=fieldDefinitionView(r);box.append(definitions||genericResultView(r,12));const rows=collection(r.data);if(!definitions&&rows?.length>12){const remaining=el('details',{class:'result-nested result-more'},el('summary',{},'Show more returned records ('+(rows.length-12)+')'));remaining.append(genericResultView({data:rows.slice(12)},100));box.append(remaining);}return box;}
document.addEventListener('click',event=>{const b=event.target.closest('button');if(!b)return;if(b.dataset.startOperation)busy(b,()=>startAction(b.dataset.startOperation));if(b.dataset.answer)busy($('send-chat'),()=>ask(b.dataset.answer));if(b.dataset.confirmChat)busy(b,async()=>{const data=await api('/api/chat/confirm',{id:b.dataset.confirmChat});acceptChat(data);await refresh();});});

function setupChatWorkflows(){
 const page=$('page-workflows'),tabs=page.querySelector('.workflow-tabs');
 tabs.hidden=true;
 const advanced=el('details',{class:'technical'},el('summary',{},'Advanced workflow forms and event-receiver setup'));
 const boxes=el('div',{class:'workflow-chat-boxes'},el('button',{class:'card chat-workflow-card','data-start-workflow':'job'},el('span',{class:'feature-icon'},icon('briefcase')),el('h2',{},'Complete job fields'),el('p',{},'Tell the bot which job and which fields to enrich.'),el('span',{class:'text-button'},'Start conversation')),el('button',{class:'card chat-workflow-card','data-start-workflow':'salary'},el('span',{class:'feature-icon'},icon('chart')),el('h2',{},'Calculate salary'),el('p',{},'Give the candidate, job, mapped fields and your approved rules.'),el('span',{class:'text-button'},'Start conversation')));
 const host=el('div',{id:'workflow-conversation'});tabs.after(boxes,host,advanced);const info=$('automation-root');info.replaceChildren(el('p',{},'The package includes event_service.py, an authenticated webhook receiver for job.created, application.fields.updated and application.status.updated.'),el('ul',{},el('li',{},'Validates callback bodies against the published webhook schema.'),el('li',{},'Acknowledges accepted callbacks with HTTP 202 and processes them in a worker.'),el('li',{},'Supports activation handshake, optional HMAC signatures and event deduplication.'),el('li',{},'Reads the current job or CTC, validates configured rules, and skips unchanged values.')),el('p',{class:'helper'},'Follow AUTOMATION.md in the package. Start in dry-run mode. Public HTTPS hosting, your own field mapping and real tenant setup are required for live delivery. No public receiver is deployed by this build.'));
 for(const key of['job','salary','events']){const section=$('workflow-'+key);section.hidden=false;advanced.append(section);}
}
async function startWorkflow(name){await clearActionConversation();S.chatLocation='workflow';S.feature=null;showPage('workflows');inlineConversation();const data=await api('/api/workflow/start',{name});acceptChat(data);await refresh();$('chat-input').focus();}
document.addEventListener('click',event=>{const b=event.target.closest('button');if(b?.dataset.startWorkflow)busy(b,()=>startWorkflow(b.dataset.startWorkflow));if(b?.dataset.openReference)busy(b,async()=>{
  const prefill=b.dataset.prefill?JSON.parse(b.dataset.prefill):{};
  await openReferenceOperation(b.dataset.openReference,prefill);
  $('advanced-api').open=true;
 });});

setupConversation();setupChatWorkflows();


const Q={review:null,batch:null,payload:null,edits:{},version:0,page:0,results:new Map(),chat:[],pump:null,browserPlan:null,browserReceipt:null};
const questionLabels={library:'Screening',job_specific:'Job-specific',text:'Free text',radio:'Yes / No',select:'Dropdown',info:'Information',checkbox:'Checkbox',currency:'Currency',
 VALIDATED:'Validated',NEEDS_REVIEW:'Needs review',SKIPPED_STANDARD:'Standard · skipped',
 CREATED_FULLY_VERIFIED:'Created and verified',EXISTING_FULL_MATCH:'Existing · full match',EXISTING_TEXT_MATCH:'Existing · text match',
 SAVE_UNCONFIRMED:'Save unconfirmed',STANDARD_NOT_CREATED:'Standard · skipped',VALIDATION_FAILED:'Validation failed'};
const questionLabel=value=>questionLabels[value]||humanLabel(value);
const questionButton=(label,handler,style='secondary')=>{
 const button=el('button',{type:'button',class:'button '+style},label);
 button.addEventListener('click',()=>busy(button,handler));
 return button;
};
function openQuestionImport(kind='both'){
 $('question-import-kind').value=kind;
 showPage('questions');
}
function questionSelect(id,values){
 return el('select',{id},...values.map(([value,label])=>el('option',{value},label)));
}
function clearQuestionReview(){
 Q.version++;Q.review=null;Q.batch=null;Q.results.clear();Q.payload=null;Q.edits={};Q.page=0;Q.chat=[];Q.browserPlan=null;Q.browserReceipt=null;
 $('question-browser-plan').replaceChildren();
 clearTimeout(Q.pump);
 $('question-import-results').replaceChildren();
 $('question-dashboard').replaceChildren();
 $('question-chat-thread').replaceChildren();
}
function questionStats(pairs){
 return el('div',{class:'question-import-stats'},...pairs.map(([number,label])=>
  el('div',{},el('strong',{},number),el('span',{},label))));
}
function questionOptions(id,values){
 const select=$(id),current=select.value;
 select.replaceChildren(el('option',{value:''},select.dataset.empty),...values.sort().map(value=>
  el('option',{value},id==='question-sheet-filter'?value:questionLabel(value))));
 if([...select.options].some(option=>option.value===current))select.value=current;
}
function configureQuestionFilters(){
 const rows=Q.review.rows;
 questionOptions('question-sheet-filter',[...new Set(rows.map(row=>row.sheet))]);
 questionOptions('question-issue-filter',[...new Set(rows.flatMap(row=>row.diagnostics.map(issue=>issue.code)))]);
 questionOptions('question-outcome-filter',[...new Set([...Q.results.values()].map(row=>row.status))]);
}
function reviewQuestionRow(row){
 const q=row.question,result=Q.results.get(row.index);
 const provenance=row.answerProvenance;
 const displayedAnswers=el('div',{class:'question-answer-details'},
  q.answers.length?el('ol',{},...q.answers.map(answer=>el('li',{},answer))):null,
  provenance.external.length?el('ul',{},...provenance.external.map(answer=>el('li',{},
    answer.raw+' · '+answer.sheet+'!'+(answer.cell||answer.row)))):null,
  provenance.inlineCell?el('p',{class:'helper'},'Values cell '+row.sheet+'!'+provenance.inlineCell):null,
  provenance.status==='CONFLICT'?el('p',{class:'notice'},'Inline '+provenance.inlineAnswers.join(' | ')+' · External '+provenance.externalAnswers.join(' | ')):null);
 const detail=el('details',{class:'result-nested'},el('summary',{},'Review question'),
  displayedAnswers,recordView(q),
  ...row.diagnostics.map(issue=>el('p',{class:'question-issue'},questionLabel(issue.code)+' · '+issue.detail)),
  row.decision?el('p',{class:'helper'},'Decision note · '+row.decision):null,
  result?el('div',{class:'question-outcome'},el('h4',{},questionLabel(result.status)),
   result.recordId?el('code',{},result.recordId):null,
   el('p',{class:'helper'},'Create attempts '+result.attempts+(result.apiStatus?' · simulated status '+result.apiStatus:'')),
   result.diagnosis?el('p',{},result.diagnosis.detail+' '+result.diagnosis.suggestion):null,
   result.evidence?el('details',{},el('summary',{},'Recorded readback'),recordView(result.evidence)):null,
   result.status==='SAVE_UNCONFIRMED'?el('div',{class:'question-import-actions'},questionButton('Reconcile save',()=>questionCommand('reconcile',{index:row.index})),questionButton('Skip for this batch',()=>questionCommand('skip',{index:row.index}))):null):null,
  el('details',{},el('summary',{},'Original mapped cells'),recordView(row.rawCells)));
 if(!Q.batch||['REVIEW','PLANNED','APPROVED'].includes(Q.batch.stage)){
  detail.append(questionButton('Correct this row',()=>openQuestionCorrection(row)));
 }
 return el('tr',{},el('td',{},row.sheet,el('small',{},'Excel row '+row.row)),
  el('td',{},el('strong',{},q.title||'Missing title'),el('p',{},q.question)),
  el('td',{},questionLabel(row.scope),el('small',{},questionLabel(q.type||'Unknown'))),
  el('td',{},questionLabel(row.status),el('small',{},provenance.source==='none'?'':questionLabel(provenance.source)+' answers'),
   result&&result.status!=='PENDING'?el('small',{},questionLabel(result.status)):null),
  el('td',{},detail));
}
function browserInputs(scope='both'){
 return {...(Q.batch?{batch:Q.batch.id}:{...Q.payload,edits:Q.edits}),scope};
}
function renderBrowserPlan(){
 const host=$('question-browser-plan'),p=Q.browserPlan;
 if(!p){host.replaceChildren();return;}
 const ready=p.counts.BROWSER_SCHEMA_READY||0;
 const auth=el('input',{placeholder:'AUTHORIZED DEMO BROWSER API',autocomplete:'off'});
 const report=el('input',{type:'file',accept:'.json,application/json'});
 const download=questionButton('Download reviewed browser script',async()=>{
  const version=Q.version,fp=p.fingerprint;
  if(auth.value!=='AUTHORIZED DEMO BROWSER API')throw Error('Type the authorization phrase after confirming the demo tenant is authorized.');
  const result=await api('/api/questions/browser-script',{...browserInputs(p.scope),fingerprint:fp,authorization:auth.value});
  if(version!==Q.version||Q.browserPlan?.fingerprint!==fp)return;
  save('sr-question-browser.js',result.source,'text/javascript');
 },'primary');
 download.disabled=!ready||!!S.session?.read_only;
 const table=el('table',{},el('thead',{},el('tr',{},...['Source','Question','Scope','Contract status','Payload'].map(v=>el('th',{},v)))),
  el('tbody',{},...p.rows.slice(0,100).map(r=>el('tr',{},el('td',{},r.sheet+' · '+r.row),el('td',{},r.title),el('td',{},questionLabel(r.scope)),el('td',{},questionLabel(r.state),el('small',{},r.reason)),
    el('td',{},r.request?el('details',{},el('summary',{},'Request JSON'),el('pre',{class:'code'},JSON.stringify(r.request,null,2))):'Blocked')))));
 const receiptArea=el('div',{class:'notice neutral'},'No browser receipt imported.');
 report.addEventListener('change',()=>busy(null,async()=>{
  const file=report.files[0];if(!file||file.size>5*1024*1024)throw Error('Choose a receipt under 5 MB.');
  const r=JSON.parse(await file.text());if(r.mode!=='AUTHENTICATED_BROWSER_API'||r.planFingerprint!==p.fingerprint||!Array.isArray(r.rows)||r.rows.length!==p.rows.length)throw Error('Receipt does not match this reviewed plan.');
  const expected=new Map(p.rows.map(row=>[row.index,row])),seen=new Set();
  const counts={};
  for(const item of r.rows){
   const source=expected.get(item.index);
   if(!source||seen.has(item.index)||source.title!==item.title||source.scope!==item.scope||typeof item.status!=='string')throw Error('Receipt rows do not match the plan.');
   seen.add(item.index);counts[item.status]=(counts[item.status]||0)+1;
  }
  receiptArea.replaceChildren(el('strong',{},'Imported browser receipt · not independently authenticated by Workbench'),questionStats(Object.entries(counts).map(([k,v])=>[v,questionLabel(k)])),r.stopReason?el('p',{},String(r.stopReason).slice(0,300)):null,
    el('details',{},el('summary',{},'Receipt rows'),el('pre',{class:'code'},JSON.stringify(r.rows.slice(0,100),null,2))),questionButton('Download imported receipt',()=>save('sr-imported-browser-receipt.json',r)));
 }));
 host.replaceChildren(el('section',{class:'card question-dashboard-panel'},el('h2',{},'Browser API execution plan'),
  el('p',{class:'notice neutral'},'Observed SmartRecruiters application API contracts, not a supported external integration. This website will not submit questions. Only export and run in a specifically authorized demo tenant. Use local Workbench for customer data.'),
  questionStats(Object.entries(p.counts).map(([k,v])=>[v,questionLabel(k)])),
  el('p',{class:'helper'},'Plan '+p.fingerprint+' · Tenant duplicates have not been checked.'),
  el('div',{class:'table-wrap'},table),p.rows.length>100?el('p',{class:'helper'},'First 100 rows shown. Download the entire plan for all rows.'):null,
  el('div',{class:'question-import-actions'},questionButton('Download API plan JSON',()=>save('sr-question-api-plan.json',p))),
  el('p',{},'For authorized demo testing only: review every ready row, type the phrase, and download the script. Open the SmartRecruiters Question Library in the signed-in demo browser, inspect the script, and run it manually in DevTools. The script asks for a second approval, enumerates scoped duplicates, and stops on uncertain saves. No credentials are copied to this site. Do not run concurrently with other administrators.'),
  el('label',{},'Confirm authorization',auth),download,el('label',{},'Import browser execution receipt',report),receiptArea));
}
async function prepareBrowserPlan(scope='both'){
 if(!Q.review)throw Error('Read a workbook first.');
 const version=Q.version,review=Q.review;
 const p=await api('/api/questions/browser-plan',browserInputs(scope));
 if(version!==Q.version||review!==Q.review)return;
 Q.browserPlan=p;renderBrowserPlan();$('question-browser-plan').scrollIntoView({behavior:'smooth',block:'start'});
}
function renderQuestionImport(){
 const review=Q.review;if(!review)return;
 const search=$('question-search').value.trim().toLowerCase();
 const state=$('question-import-filter').value,scope=$('question-scope-filter').value;
 const type=$('question-type-filter').value,sheet=$('question-sheet-filter').value;
 const issue=$('question-issue-filter').value,outcome=$('question-outcome-filter').value;
 const rows=review.rows.filter(row=>(state==='all'||row.status===state)&&(!scope||row.scope===scope)&&
  (!type||row.question.type===type)&&(!sheet||row.sheet===sheet)&&
  (!issue||row.diagnostics.some(item=>item.code===issue))&&(!outcome||Q.results.get(row.index)?.status===outcome)&&
  (!search||(row.question.title+' '+row.question.question).toLowerCase().includes(search)));
 const size=50;
 Q.page=Math.min(Q.page,Math.max(0,Math.ceil(rows.length/size)-1));
 const offset=Q.page*size, visible=rows.slice(offset,offset+size);
 const counts=review.answerSources||{};
 const stats=questionStats([[review.total,'Question rows'],[review.valid,'Eligible'],[review.needsReview,'Need review'],
  [review.skippedStandard,'Standard · skipped'],[counts.inline||0,'Inline answers'],[counts.external||0,'External answers'],
  [counts.hybrid||0,'Hybrid answers'],[review.rows.filter(row=>row.scope==='library').length,'Screening'],
  [review.rows.filter(row=>row.scope==='job_specific').length,'Job-specific']]);
 const notes=el('div',{class:'notice neutral'},el('strong',{},review.format+' workbook'),
  el('p',{},review.message+' '+review.duplicateCheck),
  review.excludedOtherScope?el('p',{},review.excludedOtherScope+' rows belong to the other scope.'):null,
  review.hiddenSheets.length?el('p',{},'Hidden worksheets skipped · '+review.hiddenSheets.join(', ')):null,
  review.skippedSheets.length?el('p',{},'Reference or unrecognised sheets · '+review.skippedSheets.join(', ')):null,
  review.otherTables.length?el('p',{},'Planning-only tables · '+review.otherTables.join(', ')):null);
 const mapping=el('details',{class:'technical'},el('summary',{},'Detected workbook mapping'),
  ...review.mappings.map(map=>el('p',{},map.sheet+' · header row '+map.headerRow+' · '+map.kind+' · '+
   map.columns.filter(column=>column.field!=='unmapped').map(column=>column.source+' → '+column.field).join(' · '))),
  ...review.diagnostics.map(d=>el('p',{},questionLabel(d.code)+' · '+d.sheet+'!'+(d.cell||d.row)+' · '+d.detail)));
 const table=el('table',{},el('thead',{},el('tr',{},...['Source','Question','Type and scope','Status','Details'].map(label=>el('th',{},label)))),
  el('tbody',{},...visible.map(reviewQuestionRow)));
 const previous=questionButton('Previous',()=>{Q.page--;renderQuestionImport();});
 const next=questionButton('Next',()=>{Q.page++;renderQuestionImport();});
 previous.disabled=Q.page===0;next.disabled=offset+size>=rows.length;
 const reviewJson=questionButton('Download review JSON',()=>save('question-import-review.json',review));
 const automation=questionButton('Download automation JSON',()=>save('question-workbook-data.json',{
  version:'web-import-2',vendorWrites:false,executionAuthorized:false,
  questions:review.rows.map(row=>({...row.question,sourceSheet:row.sheet,sourceRow:row.row,sourceIndex:row.sourceIndex,status:row.status})),
  issues:review.rows.flatMap(row=>row.diagnostics.map(issue=>({...issue,sheet:row.sheet,row:row.row})))}));
 const browser=questionButton('Prepare browser API plan',()=>prepareBrowserPlan('both'),'primary');
 const corrected=Q.batch?el('a',{class:'button secondary',href:questionReportUrl('corrected')},'Download corrected workbook'):
  questionButton('Download corrected workbook',downloadPreviewWorkbook);
 $('question-import-results').replaceChildren(stats,notes,mapping,
  el('div',{class:'question-pagination'},el('p',{class:'helper'},rows.length?'Showing '+(offset+1)+'–'+Math.min(offset+size,rows.length)+' of '+rows.length+' filtered rows.':'No questions match these filters.'),previous,next),
  el('div',{class:'table-wrap'},table),el('div',{class:'question-import-actions'},reviewJson,automation,corrected,browser));
}
function questionReportUrl(kind){
 return '/api/questions/report?batch='+encodeURIComponent(Q.batch.id)+'&kind='+encodeURIComponent(kind);
}
async function downloadPreviewWorkbook(){
 const response=await fetch('/api/questions/preview-report',{method:'POST',headers:{
  'Content-Type':'application/json','X-SR-CSRF':S.session.csrf},body:JSON.stringify({...Q.payload,edits:Q.edits})});
 if(!response.ok)throw Error('The corrected workbook could not be generated.');
 const url=URL.createObjectURL(await response.blob());
 const link=el('a',{href:url,download:'question-corrected-workbook.xlsx'});
 document.body.append(link);link.click();link.remove();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function openQuestionCorrection(row){
 const form=$('question-correction-form'),q=row.question;
 const fields=[
  ['title','Title',q.title],['question','Question text',q.question],['type','Question type',row.corrections.type||row.sourceValues.type||q.type],
  ['inputSize','Input size',q.inputSize],['selectionType','Selection type',q.selectionType],
  ['answers','Options, one per line or JSON array',q.answers.length?q.answers.join('\n'):row.corrections.answers||row.sourceValues.answers||''],
  ['currency','Currency',q.currency],['category','Category (Standard or Custom)',q.category],['diversity','Diversity (Yes or No)',row.corrections.diversity??row.sourceValues.diversity??(q.diversity?'Yes':'No')]];
 const controls=fields.map(([key,label,value])=>{
  const control=el(['answers','question'].includes(key)?'textarea':'input',{name:key});
  control.value=value;
  return {key,label,control,value};
 });
 const scope=questionSelect('question-correction-scope',[['library','Screening'],['job_specific','Job-specific']]);
 if(row.diagnostics.some(issue=>['SCOPE_UNRESOLVED','SCOPE_UNKNOWN'].includes(issue.code))){
  scope.prepend(el('option',{value:''},'Choose a question scope'));scope.value='';
 }else scope.value=row.scope;
 scope.name='scope';
 controls.push({key:'scope',label:'Scope',control:scope,value:scope.value});
 const confirm=el('input',{type:'checkbox',name:'useDisplayedAnswers'});
 const status=el('p',{class:'helper','aria-live':'polite'});
 const submit=el('button',{type:'submit',class:'button primary'},'Apply to preview');
 form.replaceChildren(el('h2',{},'Correct workbook row'),el('p',{class:'helper'},row.sheet+' · Excel row '+row.row),
  ...controls.map(field=>el('label',{},field.label,field.control)),
  row.answerProvenance.source==='hybrid'||row.answerProvenance.status==='AMBIGUOUS'?
   el('label',{class:'question-check'},confirm,'Use the displayed options to resolve the source conflict'):null,
  el('div',{class:'question-import-actions'},submit,questionButton('Close',()=>$('question-correction').close())),status);
 form.onsubmit=event=>{
  event.preventDefault();
  busy(submit,async()=>{
   const correction=Object.fromEntries(controls.filter(f=>f.control.value!==f.value).map(f=>[f.key,f.control.value]));
   if(confirm.checked)correction.answers=controls.find(f=>f.key==='answers').control.value;
   if(!Object.keys(correction).length)throw Error('Change a value or choose the displayed options.');
   if(Q.batch)await questionCommand('correct',{edits:{[row.index]:correction}});
   else {
    const edits={...Q.edits,[row.index]:{...Q.edits[row.index],...correction}};
    Q.review=await api('/api/questions/preview-revise',{...Q.payload,edits});
    Q.edits=edits;Q.browserPlan=null;renderBrowserPlan();configureQuestionFilters();renderQuestionImport();
   }
   $('question-correction').close();
  },status);
 };
 $('question-correction').showModal();
}
function questionChart(label,counts){
 const pairs=Object.entries(counts).filter(([,count])=>count>0);
 if(!pairs.length)return el('div',{},el('h4',{},label),el('p',{class:'helper'},'No results yet.'));
 const max=Math.max(...pairs.map(([,number])=>number),1);
 return el('div',{},el('h4',{},label),...pairs.map(([key,number])=>el('div',{class:'question-meter-row'},
  el('span',{},questionLabel(key)),el('meter',{min:0,max,value:number,'aria-label':questionLabel(key)},number),el('strong',{},number))));
}
function renderQuestionDashboard(){
 const host=$('question-dashboard'),batch=Q.batch;
 if(!batch){host.replaceChildren();return;}
 const plan=batch.plan,counts=batch.counts,stage=batch.stage;
 const controls=el('div',{class:'question-import-actions'});
 if(['REVIEW','PLANNED','APPROVED'].includes(stage)){
  const mode=questionSelect('question-plan-mode',[['AUTO','Auto lookup'],['FULL','Full scoped index'],['FAST','Exact title lookup']]);
  const scope=questionSelect('question-plan-scope',[['both','Both scopes'],['library','Screening'],['job_specific','Job-specific']]);
  if(plan){mode.value=plan.mode;scope.value=plan.scope;}
  controls.append(mode,scope,questionButton('Prepare simulation plan',()=>questionCommand('plan',{mode:mode.value,scope:scope.value}),'primary'));
 }
 if(stage==='PLANNED'&&plan.create&&!plan.blocker){
  const approval=el('input',{id:'question-approval',placeholder:'RUN QUESTION SIMULATION',autocomplete:'off'});
  controls.append(el('label',{},'Type RUN QUESTION SIMULATION to approve',approval),
   questionButton('Approve this plan',()=>questionCommand('approve',{fingerprint:plan.fingerprint,approval:approval.value})));
 }
 if(stage==='APPROVED')controls.append(questionButton('Start simulation',()=>questionCommand('start'),'primary'));
 if(stage==='RUNNING')controls.append(questionButton('Pause',()=>questionCommand('pause')));
 if(stage==='PAUSED')controls.append(questionButton('Resume',()=>questionCommand('resume'),'primary'));
 if(!['COMPLETE','CANCELLED'].includes(stage))controls.append(questionButton('Stop batch',()=>questionCommand('cancel')));
 const planSummary=plan?el('div',{class:'notice neutral'},
  el('strong',{},plan.target+' · '+plan.create+' new · '+plan.excluded+' excluded'),
  el('p',{},questionLabel(plan.mode)+' · '+questionLabel(plan.scope)),
  plan.blocker?el('p',{},plan.blocker.detail):null,
  el('details',{},el('summary',{},'Plan fingerprint'),el('code',{},plan.fingerprint))):null;
 const stats=questionStats([[batch.remaining,'Remaining'],[counts.CREATED_FULLY_VERIFIED||0,'Fully verified'],[counts.CREATED_TEXT_VERIFIED||0,'Text only'],
  [(counts.EXISTING_FULL_MATCH||0)+(counts.EXISTING_TEXT_MATCH||0),'Existing'],[counts.CONFLICT||0,'Conflicts'],
  [counts.API_REJECTED||0,'API rejections'],[counts.SAVE_UNCONFIRMED||0,'Unconfirmed'],
  [counts.VALIDATION_FAILED||0,'Validation failures'],[batch.attempts,'Create attempts'],[batch.requests,'Create requests']]);
 const extra=el('p',{class:'helper'},[
  'Elapsed '+batch.elapsed.toFixed(1)+' s',
  batch.ratePerSecond?'Rate '+batch.ratePerSecond.toFixed(1)+' rows/s':'',
  batch.averageCreateLatencyMs!==null?'Mean create '+batch.averageCreateLatencyMs.toFixed(1)+' ms':'',
  batch.estimatedRemainingSeconds!==null?'Estimated remaining '+batch.estimatedRemainingSeconds.toFixed(1)+' s':''
 ].filter(Boolean).join(' · '));
 const charts=el('div',{class:'question-charts'},questionChart('Outcomes',counts),
  questionChart('Question types',Q.review.rows.reduce((acc,row)=>{const key=row.question.type||'unknown';acc[key]=(acc[key]||0)+1;return acc;},{})),
  questionChart('Answer resolution',Q.review.answerSources||{}),
  questionChart('Diagnostic categories',[...Q.results.values()].reduce((acc,row)=>{
   const code=row.diagnosis?.code;if(code)acc[code]=(acc[code]||0)+1;return acc;
  },{})));
 const eventList=el('details',{class:'technical'},el('summary',{},'Recent execution events'),
  el('ol',{},...batch.events.map(event=>el('li',{},new Date(event.at*1000).toLocaleTimeString()+' · '+questionLabel(event.event)+(event.index===null?'':' · source index '+event.index)))));
 const reportKinds=[['complete','Complete CSV'],['successful','Verified CSV'],['failed','Failed CSV'],
  ['review-required','Review CSV'],['existing','Existing CSV'],['duplicate-conflicts','Conflict CSV'],
  ['answer-resolution','Answers CSV'],['unsupported','Capabilities JSON'],['unconfirmed','Unconfirmed CSV'],
  ['summary','Batch JSON'],['ledger','Execution ledger JSON'],['api-evidence','Evidence JSON']];
 host.replaceChildren(el('section',{class:'card question-dashboard-panel'},el('div',{class:'question-panel-heading'},
  el('h2',{},'Simulation dashboard'),el('strong',{class:'question-stage'},questionLabel(stage))),
  planSummary,controls,stats,el('div',{class:'question-progress'},el('progress',{value:batch.completed,max:batch.total||1,
   'aria-label':'Completed workbook rows'}),el('span',{},batch.completed+' / '+batch.total+' settled')),
  batch.current?el('p',{class:'notice neutral'},batch.current.question.title+' · '+batch.current.sheet+' row '+batch.current.row+
   ' · '+questionLabel(batch.current.status),batch.current.diagnosis?el('small',{},batch.current.diagnosis.detail):null):null,
  extra,charts,eventList,el('details',{class:'technical'},el('summary',{},'Download reports'),
   el('div',{class:'question-import-actions'},...reportKinds.map(([kind,label])=>el('a',{class:'button secondary small',href:questionReportUrl(kind)},label))))));
}
async function loadQuestionHistory(){
 const history=$('question-history');
 if(!S.session?.questionSimulation){
  history.replaceChildren(el('p',{class:'helper'},'This host supports synthetic workbook previews, corrections and exports. Use the local Workbench for customer workbooks and durable simulation.'));
  return;
 }
 const data=await api('/api/questions/history',{});
 history.replaceChildren(el('h3',{},'Simulation history'),...(data.batches.length?
  data.batches.map(batch=>el('div',{class:'question-history-row'},
   questionButton(batch.filename,()=>openQuestionBatch(batch.id)),el('span',{},questionLabel(batch.stage)),
   el('small',{},new Date(batch.created*1000).toLocaleString()))):[el('p',{class:'helper'},'Each uploaded workbook starts a review batch.')]));
}
async function loadQuestionWorkspace(){
 await loadQuestionHistory();
 if(Q.capabilitiesLoaded)return;
 const data=await api('/api/questions/capabilities',{});
 $('question-capabilities').append(...data.operations.map(op=>el('p',{},el('strong',{},op.operation),
  ' · '+questionLabel(op.availability),op.reason?el('small',{},op.reason):null,op.source?el('a',{href:op.source,target:'_blank',rel:'noopener noreferrer'},' API documentation'):null)));
 Q.capabilitiesLoaded=true;
}
function adoptQuestionBatch(data){
 Q.batch=data;
 if(data.review){Q.review=data.review;Q.browserPlan=null;renderBrowserPlan();}
 if(data.results)Q.results=new Map(data.results.map(row=>[row.index,row]));
 configureQuestionFilters();renderQuestionImport();renderQuestionDashboard();
 scheduleQuestionStep();
}
async function openQuestionBatch(batch){
 clearQuestionReview();const version=Q.version;
 const data=await api('/api/questions/batch',{batch});
 if(version!==Q.version)return;
 adoptQuestionBatch(data);
 $('question-import-status').textContent='Opened '+data.review.filename;
}
async function questionCommand(action,extra={}){
 const batch=Q.batch?.id,version=Q.version;
 if(!batch)throw Error('Open a simulation batch first.');
 const data=await api('/api/questions/'+action,{batch,...extra});
 if(version!==Q.version||Q.batch?.id!==batch)return;
 if(['plan','reconcile','correct','cancel','skip'].includes(action)){
  const latest=await api('/api/questions/batch',{batch});
  if(version!==Q.version||Q.batch?.id!==batch)return;
  adoptQuestionBatch(latest);
 }else adoptQuestionBatch(data);
 await loadQuestionHistory();
}
function scheduleQuestionStep(){
 clearTimeout(Q.pump);
 if(Q.batch?.stage!=='RUNNING')return;
 const batch=Q.batch.id,version=Q.version;
 Q.pump=setTimeout(async()=>{
  try{
   const data=await api('/api/questions/step',{batch});
   if(version!==Q.version||Q.batch?.id!==batch)return;
   Q.batch=data;renderQuestionDashboard();
   if(data.stage==='RUNNING'){scheduleQuestionStep();return;}
   const settled=await api('/api/questions/batch',{batch});
   if(version===Q.version&&Q.batch?.id===batch){adoptQuestionBatch(settled);await loadQuestionHistory();}
  }catch(error){toast(error.message);if(Q.batch?.id===batch)await loadQuestionHistory().catch(()=>{});}
 },90);
}
async function readQuestionWorkbook(file,kind,status){
 clearQuestionReview();const selected=file.files[0],version=Q.version;
 if(!selected)throw Error('Choose a workbook first.');
 if(selected.size>5*1024*1024)throw Error('Workbook exceeds 5 MB.');
 status.textContent='Reading workbook…';
 const bytes=new Uint8Array(await selected.arrayBuffer());
 let binary='';
 for(let offset=0;offset<bytes.length;offset+=32768)binary+=String.fromCharCode(...bytes.subarray(offset,offset+32768));
 if(version!==Q.version)return;
 const payload={name:selected.name,data:btoa(binary),kind:kind.value};
 const durable=!!S.session?.questionSimulation;
 const data=await api(durable?'/api/questions/batches':'/api/questions/preview',payload);
 if(version!==Q.version||file.files[0]!==selected)return;
 if(durable){
  await loadQuestionHistory();
  if(version!==Q.version||file.files[0]!==selected)return;
  adoptQuestionBatch(data);
 }
 else {Q.payload=payload;Q.review=data;configureQuestionFilters();renderQuestionImport();}
 status.textContent='Read '+Q.review.filename+' · '+Q.review.total+' questions.';
}
function renderQuestionChat(){
 $('question-chat-thread').replaceChildren(...Q.chat.map(entry=>el('div',{class:'question-chat-message '+entry.role},
  el('strong',{},entry.role==='user'?'You':'Workbench'),el('p',{},entry.text),
  ...(entry.rows||[]).map(row=>el('details',{},el('summary',{},row.title+
   (row.sheet?' · '+row.sheet+' row '+row.row:'')+(row.recordId?' · '+row.recordId:'')),recordView(row))),
  entry.action==='prepare-plan'&&Q.batch?questionButton('Review simulation plan',()=>questionCommand('plan',{scope:entry.scope,mode:'AUTO'})):null,
  entry.action==='resume'?questionButton('Resume simulation',()=>questionCommand('resume')):null,
  entry.code==='QUESTION_LIBRARY_WRITE_API_UNVERIFIED'&&Q.review?questionButton('Review browser API plan',()=>prepareBrowserPlan(entry.scope||'both'),'primary'):null)));
}
function setupQuestionImport(){
 document.querySelector('nav').append(el('button',{class:'nav','data-page':'questions'},'Questions'));
 const kind=questionSelect('question-import-kind',[['both','Both scopes'],['screening','Screening Question Library'],['job_specific','Job-specific Question Library']]);
 const file=el('input',{id:'question-import-file',type:'file',accept:'.xlsx,.xlsm,.csv',required:''});
 const status=el('p',{id:'question-import-status',class:'helper','aria-live':'polite'},'Upload an Excel workbook up to 5 MB.');
 const submit=el('button',{type:'submit',class:'button primary'},'Read workbook');
 const form=el('form',{id:'question-import-form',class:'card question-import-form'},
  el('label',{},'Question scope',kind),el('label',{},'Existing Excel workbook',file),submit,status);
 const read=()=>busy(null,()=>readQuestionWorkbook(file,kind,status),status);
 form.addEventListener('submit',event=>{event.preventDefault();read();});
 file.addEventListener('change',read);
 kind.addEventListener('change',()=>{
  submit.disabled=false;clearQuestionReview();
  status.textContent='Scope changed. Read the workbook again.';
 });
 const search=el('input',{id:'question-search',type:'search',placeholder:'Find a question'});
 const filters=el('div',{class:'question-filters'},el('label',{},'Search',search));
 const filtersList=[
  ['question-import-filter','Review status',[['all','All review statuses'],['VALIDATED','Validated'],['NEEDS_REVIEW','Needs review'],['SKIPPED_STANDARD','Standard · skipped']]],
  ['question-scope-filter','Scope',[['','All scopes'],['library','Screening'],['job_specific','Job-specific']]],
  ['question-type-filter','Question type',[['','All types'],...['text','radio','select','info','checkbox','currency'].map(type=>[type,questionLabel(type)])]],
  ['question-sheet-filter','Source sheet',[['','All sheets']]],['question-issue-filter','Issue',[['','All issues']]],
  ['question-outcome-filter','Simulation outcome',[['','All outcomes']]]];
 for(const [id,label,options] of filtersList){
  const control=questionSelect(id,options);control.dataset.empty=options[0][1];
  control.addEventListener('change',()=>{Q.page=0;renderQuestionImport();});
  filters.append(el('label',{},label,control));
 }
 search.addEventListener('input',()=>{Q.page=0;renderQuestionImport();});
 const input=el('input',{id:'question-chat-input',placeholder:'Where did these dropdown values come from?',autocomplete:'off'});
 const send=el('button',{type:'submit',class:'button primary'},'Ask');
 const chatForm=el('form',{class:'question-chat-form'},el('label',{},'Ask about the workbook',input),send);
 chatForm.addEventListener('submit',event=>{
  event.preventDefault();
  const message=input.value.trim();if(!message)return;
  busy(send,async()=>{
   const version=Q.version;
   const reply=Q.batch?(await api('/api/assistant',{questionBatch:Q.batch.id,message})).reply:
    await api('/api/questions/chat',{...Q.payload,edits:Q.edits,message});
   if(version!==Q.version)return;
   Q.chat.push({role:'user',text:message},{role:'assistant',...reply});input.value='';renderQuestionChat();
  });
 });
 const downloads=el('div',{class:'question-import-actions'},
  ...[['inline','Inline values'],['external','Separate answers'],['hybrid','Hybrid example'],['invalid','Negative test example']].map(([key,label])=>
   el('a',{class:'button secondary small',href:'/api/questions/template/'+key},label)));
 const readPosting=questionButton('Check questions on a published posting',async()=>{
  if(S.feature==='apply')showPage('features');
  await openOperation('apply:getApplyConfigurationForPosting');
 });
 const liveStatus=el('div',{id:'question-live-status',class:'notice neutral'},
  el('strong',{},'Question Library creation requires an integration API from SmartRecruiters'),
  el('p',{},'Workbook review prepares Screening and Job-specific drafts. Creating library records from Workbench requires an endpoint authorized by SAP. Captured browser API contracts can be reviewed in an explicitly authorized demo browser plan after workbook upload. The published API reads questions for a posting UUID.'),
  readPosting);
 const page=el('section',{id:'page-questions',class:'page',hidden:''},
  el('div',{class:'page-heading'},el('div',{},el('h1',{},'Question automation'),
   el('p',{},'Upload your implementation workbook. Review the questions, check for duplicates in simulation, and export the results.'))),
  liveStatus,form,el('details',{class:'technical'},el('summary',{},'Download synthetic Excel templates'),downloads),
  el('details',{id:'question-capabilities',class:'technical'},el('summary',{},'SmartRecruiters API capabilities')),
  el('div',{id:'question-history',class:'question-history'}),el('div',{id:'question-dashboard'}),filters,
  el('div',{id:'question-import-results'}),el('div',{id:'question-browser-plan'}),
  el('section',{class:'card question-chat-panel'},el('h2',{},'Workbook chat'),el('div',{id:'question-chat-thread','aria-live':'polite'}),chatForm),
  el('dialog',{id:'question-correction'},el('form',{id:'question-correction-form'})));
 $('page-activity').before(page);
 const shortcuts=el('section',{class:'question-import-shortcuts'},el('h2',{},'Questions from Excel'),
  el('div',{class:'workflow-chat-boxes'},...[['screening','Screening questions'],['job_specific','Job-specific questions']].map(([scope,label])=>{
   const card=el('button',{type:'button',class:'card chat-workflow-card'},el('h3',{},label),el('p',{},'Upload an Excel workbook and review question drafts.'));
   card.addEventListener('click',()=>openQuestionImport(scope));return card;
  })));
 $('home-view').append(shortcuts);
}
setupQuestionImport();

const configurationModes = {
 AUTO: 'Choose automatically', CREATE_MISSING: 'Create missing', UPDATE_EXISTING: 'Update existing',
 MERGE: 'Merge', REPLACE_CONFIGURATION: 'Replace mapped configuration', SYNCHRONIZE: 'Synchronize managed values',
 SKIP_EXISTING: 'Skip existing', COMPARE_ONLY: 'Compare only', MIGRATE: 'Migrate', MANUAL_REVIEW: 'Manual review',
};
const configuration = {project: null, plan: null, content: null, offset: 0, paired: null,
 running: false, report: [], selection: 0};

function configurationRequest(action, fields = {}) {
 return api('/api/platform/' + action, fields);
}

function configurationButton(label, run, primary = false) {
 const button = el('button',{type:'button',class:'button '+(primary?'primary':'secondary')},label);
 button.addEventListener('click',()=>busy(button,async()=>{
  configurationNotice('');
  try { await run(); }
  catch(error) { configurationNotice(error.message); }
 }));
 return button;
}

function configurationNotice(message, kind='error') {
 const notice = $('configuration-feedback');
 notice.hidden = !message;
 notice.className = 'notice '+kind;
 notice.textContent = message;
}

async function loadConfigurationProjects() {
 const enabled = S.session?.configurationSimulation === true;
 $('configuration-tools').hidden = !enabled;
 $('configuration-availability').textContent = enabled
  ? 'Workbook planning and execution use a private synthetic tenant in this browser session.'
  : 'Open the local Workbench to use configuration planning, approvals and the connector.';
 if (!enabled) return;
 const projects = await configurationRequest('projects');
 const select = $('configuration-projects');
 select.replaceChildren(el('option',{value:''},'Choose a project'),
  ...projects.map(project=>el('option',{value:project.id},project.name)));
 if (configuration.project) select.value = configuration.project;
 $('configuration-project-tools').hidden = !configuration.project;
 if (!configuration.project && projects.some(project=>project.id===sessionStorage.getItem('sr.configuration.project'))) {
  const restored = sessionStorage.getItem('sr.configuration.project');
  select.value = restored;
  await selectConfigurationProject(restored, true);
 }
}

async function selectConfigurationProject(project, restore=false) {
 configuration.selection++;
 configuration.project = project || null;
 configuration.report = [];
 if (project) sessionStorage.setItem('sr.configuration.project', project);
 else sessionStorage.removeItem('sr.configuration.project');
 configurationNotice('');
 configuration.plan = configuration.content = configuration.paired = null;
 configuration.offset = 0;
 $('configuration-output').replaceChildren();
 $('configuration-conversation').replaceChildren();
 $('configuration-migration-output').replaceChildren();
 $('configuration-connector-status').textContent = 'Connector ready to pair.';
 $('configuration-project-tools').hidden = !project;
 if (!project) return;
 const value = await loadConfigurationHistory();
 if (!value) return;
 refreshConsultantHistory(project).catch(()=>{});
 $('configuration-migration-controls').dispatchEvent(new Event('refresh-snapshots'));
 const saved = sessionStorage.getItem('sr.configuration.plan.'+project);
 const active = value.plans.find(plan=>['RUNNING','PAUSED','RECONCILE_REQUIRED'].includes(plan.state));
 const plan = value.plans.find(item=>restore && item.id===saved) || active;
 if (plan) await loadConfigurationPlan(plan.id);
 if (value.connector_id && globalThis.chrome?.runtime?.sendMessage) {
  $('configuration-connector-id').value = value.connector_id;
  try { await discoverConfigurationConnector(value.connector_id,{project,tenant:value.tenant}); }
  catch (_) {
   if (configuration.project === project) $('configuration-connector-status').textContent = 'Connector is saved. Pair again if Chrome has lost the connection.';
  }
 }
}

async function refreshConsultantHistory(project) {
 const turns = await configurationRequest('consultant-history',{project});
 if (configuration.project !== project) return;
 $('configuration-conversation').replaceChildren(...turns.map(({message,reply})=>
  el('article',{class:'card configuration-card'},
   el('strong',{},message),
   el('p',{},reply.text),
   reply.fallback ? el('p',{class:'helper'},'Local model unavailable. Built-in guidance is active.') : null,
   el('ul',{},Object.entries(reply.summary||{}).map(([key,count])=>el('li',{},humanLabel(key)+' · '+count))),
   el('ul',{},reply.evidence.map(item=>el('li',{},humanLabel(item.type)+' · '+item.source+
    (item.path?' · '+item.path:'')+
    (item.dependencies?.length?' · '+item.dependencies.map(dep=>dep.module+': '+dep.key).join(', '):'')+
    (item.issues?.length?' · '+item.issues.join(' '):'')))),
   reply.plan ? configurationButton('Open consultant plan',()=>loadConfigurationPlan(reply.plan)) : null)));
}

async function loadConfigurationHistory() {
 const value = await configurationRequest('history',{project:configuration.project});
 if (value.project !== configuration.project) return;
 configuration.revision = value.revision;
 $('configuration-tenant').textContent = value.tenant + ' · revision ' + value.revision;
 $('configuration-plans').replaceChildren(el('option',{value:''},'Choose a saved plan'),
  ...value.plans.map(plan=>el('option',{value:plan.id},plan.state.replaceAll('_',' ')+' · '+plan.id.slice(0,8))));
 $('configuration-plans').value = configuration.plan?.plan || '';
 return value;
}

async function loadConfigurationPlan(plan, include = true) {
 const selection = ++configuration.selection;
 configurationNotice('Loading saved plan…','neutral');
 const status = await configurationRequest('plan',{plan,include_content:include});
 if (selection !== configuration.selection || status.project !== configuration.project) return;
 configuration.plan = status;
 if (include) {
  configuration.content = status.content;
  configuration.offset = 0;
  configuration.report = [];
 }
 sessionStorage.setItem('sr.configuration.plan.'+status.project, status.plan);
 $('configuration-plans').value = status.plan;
 configurationNotice('');
 renderConfigurationPlan();
 if (status.next_step || status.execution_method === 'connector') await refreshConfigurationReport(status.plan);
}

async function refreshConfigurationReport(plan) {
 const report = await configurationRequest('report',{plan});
 if (configuration.plan?.plan !== plan) return;
 configuration.report = report.operations;
 renderConfigurationPlan();
}

async function discoverConfigurationConnector(id,binding) {
 const result = await connectorMessage(id,{type:'DISCOVER',...binding});
 if (binding.project !== configuration.project) return;
 if (!result.simulation || result.tenant !== binding.tenant) throw Error('Connector is not bound to this synthetic workspace.');
 configuration.paired = {id,...binding,batch:result.batch===true};
 $('configuration-connector-status').textContent = 'Paired · '+(result.batch ? 'Synthetic batch execution available' : 'Install the current connector to run a batch');
 if (configuration.plan) renderConfigurationPlan();
}

function connectorMessage(id, message) {
 if (!/^[a-p]{32}$/.test(id) || !globalThis.chrome?.runtime?.sendMessage) {
  throw Error('Load the Workbench Connector in Chrome and copy its extension ID.');
 }
 return new Promise((resolve,reject)=>{
  const timeout = setTimeout(()=>reject(Error('Chrome did not return a response. Reconnect and check the saved operation before retrying.')),12000);
  chrome.runtime.sendMessage(id,{version:1,...message},reply=>{
   clearTimeout(timeout);
   const failure = chrome.runtime.lastError;
   if (failure || !reply?.ok) reject(Error(reply?.error || failure?.message || 'Connector did not respond.'));
   else resolve(reply.result);
  });
 });
}

async function pairConfigurationConnector() {
 const id = $('configuration-connector-id').value.trim();
 const project = configuration.project;
 await connectorMessage(id,{type:'HELLO'});
 const challenge = await configurationRequest('pair',{project});
 const binding = {project,tenant:challenge.tenant};
 const proof = await connectorMessage(id,{type:'PAIR',...binding,challenge:challenge.challenge});
 if (proof.challenge !== challenge.challenge || proof.state !== 'PAIRED') throw Error('Pairing response did not match.');
 await configurationRequest('pair',{project,challenge:proof.challenge,connector_id:id});
 await discoverConfigurationConnector(id,binding);
}

async function testConfigurationConnector(testRow) {
 const {id,project,tenant} = configuration.paired;
 const authorization = await configurationRequest('connector-command',{
  plan:configuration.plan.plan,index:testRow.index,connector_id:id,
 });
 $('configuration-connector-command').value = authorization.command;
 const result = await connectorMessage(id,{type:'APPLY',project,tenant,...authorization});
 await configurationRequest('connector-receipt',{project,receipt:result});
 $('configuration-connector-status').textContent = 'Synthetic connector result · '+result.state.replaceAll('_',' ');
}

async function verifyConfigurationConnector() {
 if (!configuration.paired) throw Error('Pair this project to verify the connector record.');
 const {id,project,tenant} = configuration.paired;
 const command = $('configuration-connector-command').value.trim();
 const result = await connectorMessage(id,{type:'VERIFY',project,tenant,command});
 if (result.state !== 'NO_CHECKPOINT') await configurationRequest('connector-receipt',{project,receipt:result});
 $('configuration-connector-status').textContent = 'Connector readback · '+result.state.replaceAll('_',' ');
}

async function configurationTransition(action, fields={}) {
 const previous = configuration.plan;
 const value = await configurationRequest(action,{plan:previous.plan,...fields});
 if (configuration.plan?.plan === value.plan && configuration.project === value.project) {
  configuration.plan = value;
  renderConfigurationPlan();
 }
}

async function runConnectorBatch({start=false,check=false}={}) {
 if (configuration.running) return;
 const pairing = configuration.paired;
 const current = configuration.plan;
 if (!pairing?.batch || (current.connector_id && current.connector_id !== pairing.id)) {
  throw Error('Pair the current Workbench connector before running this batch.');
 }
 configuration.running = true;
 renderConfigurationPlan();
 const {id,project,tenant} = pairing;
 const plan = current.plan;
 try {
  if (start) await configurationTransition('connector-start',{connector_id:id});
  while (configuration.plan?.plan === plan && (configuration.plan.state === 'RUNNING' || check)) {
   const next = await configurationRequest('connector-dispatch',{plan,connector_id:id});
   if (configuration.plan?.plan !== plan) break;
   configuration.plan = next.status;
   renderConfigurationPlan();
   if (!next.operation) break;
   const {command,delivery,secret} = next.operation;
   const payload = {type:delivery,project,tenant,command};
   if (delivery === 'APPLY') payload.secret = secret;
   const receipt = await connectorMessage(id,payload);
   const result = await configurationRequest('connector-batch-receipt',{plan,receipt});
   if (configuration.plan?.plan !== plan) break;
   configuration.plan = result;
   if (result.latest_result) configuration.report.push(result.latest_result);
   renderConfigurationPlan();
   if (result.waiting_for_readback) {
    configurationNotice('The connector has not saved its checkpoint yet. Check pending readback after the lease window.','amber');
    break;
   }
   if (check || result.state !== 'RUNNING') break;
   await new Promise(resolve=>setTimeout(resolve,0));
  }
 } finally {
  configuration.running = false;
  if (configuration.plan?.plan === plan) {
   renderConfigurationPlan();
   try { await refreshConfigurationReport(plan); }
   catch(error) { configurationNotice('Could not refresh the saved operation report. '+error.message,'amber'); }
  }
 }
}

async function runConfigurationBatch() {
 if (configuration.running) return;
 configuration.running = true;
 const plan = configuration.plan.plan;
 try {
  while (configuration.plan?.plan === plan && configuration.plan.state === 'RUNNING') {
   const prior = configuration.plan.next_step;
   await configurationTransition('step',{limit:25});
   if (configuration.plan?.next_step === prior) break;
   await new Promise(resolve=>setTimeout(resolve,0));
  }
 } finally {
  configuration.running = false;
  if (configuration.plan?.plan === plan) {
   renderConfigurationPlan();
   await refreshConfigurationReport(plan);
  }
 }
}

function renderConfigurationPlan() {
 const {plan,content,offset} = configuration;
 if (!plan || !content) return;
 const savedOption = [...$('configuration-plans').options].find(item=>item.value===plan.plan);
 if (savedOption) savedOption.textContent = plan.state.replaceAll('_',' ')+' · '+plan.plan.slice(0,8);
 const actions = el('div',{class:'question-import-actions'});
 const add = (label,action,fields={},primary=false)=>actions.append(configurationButton(label,
  ()=>configurationTransition(action,fields),primary));
 const approval = {tenant:plan.tenant,fingerprint:plan.fingerprint};
 const review = !!content.source.issues.length || !!content.summary.MANUAL_REVIEW;
 const noChanges = plan.state === 'DRAFT' && !review && !plan.results.PENDING &&
  content.proposals.every(row=>row.action==='SKIP_EXISTING');
 if (plan.state === 'DRAFT' && !review && plan.results.PENDING) add('Approve synthetic batch','approve',approval,true);
 configuration.revision = plan.revision;
 $('configuration-tenant').textContent = plan.tenant+' · revision '+plan.revision;
 const connector = plan.execution_method === 'connector';
 const canConnect = configuration.paired?.batch && (!plan.connector_id || plan.connector_id===configuration.paired.id);
 const firstOperationUntouched = plan.next_step===0 && !plan.lease_expires_at && !plan.results.RECONCILE_REQUIRED;
 if (plan.state === 'APPROVED' && !configuration.running) {
  if (canConnect) actions.append(configurationButton('Start connector batch',()=>runConnectorBatch({start:true}),true));
  add('Start approved batch','start',{},!canConnect);
 }
 if (plan.state === 'RUNNING') {
  if (!configuration.running && (!connector || canConnect)) {
   actions.append(configurationButton('Run batch',connector?runConnectorBatch:runConfigurationBatch,true));
  }
  if (!connector && canConnect && firstOperationUntouched && !configuration.running) {
   actions.append(configurationButton('Continue through connector',()=>runConnectorBatch({start:true})));
  }
  add('Pause','pause');
 }
 if (plan.state === 'PAUSED') {
  add('Renew approval','renew',approval);
  add('Resume','resume',{},true);
  if (!connector && canConnect && firstOperationUntouched && !configuration.running) {
   actions.append(configurationButton('Continue through connector',()=>runConnectorBatch({start:true})));
  }
 }
 if (['RUNNING','PAUSED','RECONCILE_REQUIRED'].includes(plan.state)) {
  if (connector && canConnect && !configuration.running && (plan.lease_expires_at || plan.state==='RECONCILE_REQUIRED')) {
   actions.append(configurationButton('Check pending readback',()=>runConnectorBatch({check:true})));
  } else if (!connector) add('Check pending readback','reconcile');
 }
 if (plan.state === 'RECONCILE_REQUIRED') add('Record unconfirmed and stop','skip',{fingerprint:plan.fingerprint});
 if (['DRAFT','APPROVED','PAUSED','RUNNING'].includes(plan.state)) add('Stop plan','stop');
 const testRow = content.proposals.find(row=>row.action==='CREATE_MISSING' &&
  ['screening_question','job_specific_question'].includes(row.resource.module));
 if (plan.state === 'APPROVED' && configuration.paired && testRow) {
  actions.append(configurationButton('Test first question in connector',()=>testConfigurationConnector(testRow)));
 }
 actions.append(configurationButton('Export plan',()=>save('configuration-plan.json',content)));
 actions.append(configurationButton('Export execution report',async()=>{
  save('configuration-execution.json',await configurationRequest('report',{plan:plan.plan}));
 }));
 const provenance = row=>Object.entries(row.evidence).map(([name, origins])=>
  name+' · '+origins.map(origin=>origin.sheet+'!'+origin.cell).join(', '));
 const reports = new Map(configuration.report.map(item=>[item.source_index,item]));
 const rows = content.proposals.slice(offset,offset+25).map(row=>{
  const result = reports.get(row.index);
  const effect = result?.connector_receipt?.effect;
  const outcome = effect ? humanLabel(effect) : result ? humanLabel(result.state) : row.executable ? 'Awaiting result' : 'Review only';
  const beforeMessage = {
   identity_ambiguous:'Multiple records may match this resource.',
   inventory_incomplete:'The available inventory does not establish whether this resource exists.',
  }[row.outcome] || 'No existing record in the reviewed snapshot.';
  const before = row.before ? el('pre',{class:'code'},JSON.stringify(row.before.values,null,2)) : el('p',{},beforeMessage);
  return el('tr',{},
   el('td',{},el('strong',{},row.resource.key),el('small',{},row.resource.module.replaceAll('_',' '))),
   el('td',{},humanLabel(row.action),row.issues.map(issue=>el('small',{},issue)),
    row.identity_suggestions?.length?el('small',{},'Possible existing keys: '+row.identity_suggestions.join(', ')):null),
   el('td',{},outcome,result?.expected_id ? el('small',{},result.expected_id) : ''),
   el('td',{},el('details',{},el('summary',{},'Before, proposed and source'),
    el('strong',{},'Before'),before,el('strong',{},'Proposed'),
    el('pre',{class:'code'},JSON.stringify(row.proposed,null,2)),
    el('ul',{},provenance(row).map(value=>el('li',{},value))))));
 });
 const range = el('div',{class:'pagination'},
  el('span',{},'Rows '+(offset+1)+'–'+Math.min(offset+25,content.proposals.length)+' of '+content.proposals.length));
 const prev = configurationButton('Previous',()=>{configuration.offset-=25;renderConfigurationPlan();});
 const next = configurationButton('Next',()=>{configuration.offset+=25;renderConfigurationPlan();});
 prev.disabled = offset === 0;
 next.disabled = offset+25 >= content.proposals.length;
 range.append(el('div',{class:'question-import-actions'},prev,next));
 $('configuration-output').replaceChildren(...[
  el('h2',{},'Review plan'),
  el('p',{class:'helper'},connector?'Execution method: synthetic Chrome connector':'Execution method: Workbench simulator'),
  connector && !canConnect && ['RUNNING','PAUSED','RECONCILE_REQUIRED'].includes(plan.state) ?
   el('p',{class:'notice amber'},'Pair the original Chrome connector to resume this batch or recover its readback.') : '',
  connector && Object.keys(plan.connector_effects||{}).length ?
   el('p',{class:'notice neutral'},Object.entries(plan.connector_effects).map(([effect,n])=>n+' '+humanLabel(effect).toLowerCase()).join(' · ')) : '',
  el('p',{},(noChanges?'No changes required':plan.state.replaceAll('_',' '))+' · '+Object.entries(plan.results).map(([name,count])=>
   count+' '+name.toLowerCase().replaceAll('_',' ')).join(' · ')),
  el('p',{class:'helper'},'Fingerprint '+plan.fingerprint),
  plan.lease_expires_at ? el('p',{class:'notice amber'},'An operation has a saved write intent. Check pending readback after '+
   new Date(plan.lease_expires_at*1000).toLocaleTimeString()+'.') : null,
  el('p',{class:'helper'},Object.entries(content.summary).map(([name,count])=>
   count+' '+name.toLowerCase().replaceAll('_',' ')).join(' · ')),
  content.source.issues.length?el('div',{class:'notice amber'},content.source.issues.slice(0,8)
   .map(issue=>el('div',{},[issue.sheet,issue.row,issue.detail || issue.message || issue.code].filter(Boolean).join(' · ')))):null,
  (content.source.ignored.length||content.source.hidden_sheets?.length)?el('details',{class:'technical'},
   el('summary',{},'Excluded sheets or rows '+content.source.ignored.length),
   el('ul',{},content.source.ignored.map(item=>el('li',{},item.sheet+(item.row?' · row '+item.row:'')+' · '+item.reason)),
    (content.source.hidden_sheets||[]).map(name=>el('li',{},name+' · Hidden workbook sheet')))):null,
  actions,range,el('div',{class:'card table-wrap'},el('table',{},el('thead',{},
   el('tr',{},['Resource','Decision','Execution result','Review'].map(label=>el('th',{scope:'col'},label)))),el('tbody',{},rows)))].filter(Boolean));
}

function setupConfigurationWorkspace() {
 const newName = el('input',{id:'configuration-project-name',maxlength:'100',placeholder:'e.g. Recruiting sandbox'});
 const projectSelect = el('select',{id:'configuration-projects'});
 const saved = el('select',{id:'configuration-plans'});
 const file = el('input',{type:'file',id:'configuration-workbook',accept:'.xlsx,.xlsm,.csv'});
 const mode = el('select',{},Object.entries(configurationModes).map(([value,label])=>el('option',{value},label)));
 const snapshot = el('input',{type:'file',accept:'.json',id:'configuration-snapshot'});
 const requirement = el('textarea',{id:'configuration-requirement',maxlength:'2000',rows:'2',
  placeholder:'Create a job field called Employee Grade'});
 const attach = el('input',{type:'checkbox',id:'configuration-attach-workbook'});
 const consult = configurationButton('Send requirement',async()=>{
  const project = configuration.project;
  const reply = await configurationRequest('consult',{project,message:requirement.value,plan:configuration.plan?.plan,
   ...(attach.checked?{workbook:await workbookPayload()}:{})});
  if (configuration.project !== project) return;
  requirement.value = '';
  if (reply.kind==='plan') {
   await loadConfigurationPlan(reply.plan);
   await loadConfigurationHistory();
  }
  await refreshConsultantHistory(project);
 },true);
 projectSelect.addEventListener('change',()=>busy(null,()=>selectConfigurationProject(projectSelect.value)));
 saved.addEventListener('change',async()=>{
  const selected = saved.value;
  if (!selected) {
   configuration.selection++;
   configuration.plan = configuration.content = null;
   configuration.report = [];
   $('configuration-output').replaceChildren();
   sessionStorage.removeItem('sr.configuration.plan.'+configuration.project);
   configurationNotice('');
   return;
  }
  try { await loadConfigurationPlan(selected); }
  catch(error) { configurationNotice(error.message); }
 });
 const createProject = configurationButton('Create project',async()=>{
  const project = await configurationRequest('project',{name:newName.value});
  await selectConfigurationProject(project.id);
  await loadConfigurationProjects();
  newName.value = '';
 });
 const sampleContent = 'Module,Key,Label,Category,Visible,Dependencies\njob_field,synthetic grade,Grade,job,yes,\nfield_option,synthetic grade a,Grade A,,,job_field:synthetic grade\n';
 const discoveryPanel = el('div',{role:'status',class:'configuration-card'});
 const discoveryModules = ['job_field','org_field','department','location','hiring_process','application_field','access_group'];
 const optionParent = el('input',{placeholder:'Stable job field key',maxlength:'160'});
 function discoveryRequest() {
  return {company:S.session?.company?.id,modules:[...discoveryModules,'career_site',
   ...(optionParent.value.trim()?['field_option']:[])],option_parent:optionParent.value.trim()||undefined};
 }
 const probe = configurationButton('Read connected configuration',()=>runDiscovery(false));
 const compareConnected = configurationButton('Compare workbook with connected configuration',()=>runDiscovery(true));
 async function runDiscovery(compare) {
  const company = S.session?.company?.id;
  if (!company || !S.session?.verified) throw Error('Verify the connected company before running discovery.');
  discoveryPanel.replaceChildren(el('p',{},'Reading configuration from '+(S.session.company.name||company)+'…'));
  try {
   const result = await configurationRequest('discovery',{...discoveryRequest(),
    ...(compare?{workbook:await workbookPayload()}:{})});
   const compareItems = result.comparison?.proposals || [];
   const search = el('input',{type:'search',placeholder:'Search module, key, label or ID'});
   const matches = el('div',{class:'configuration-card'});
   let page = 0;
   function showInventory() {
    const needle = search.value.trim().toLowerCase();
    const rows = result.observed.filter(record=>[record.module,record.key,record.record_id,
     record.values.label,record.values.name].some(value=>value?.toLowerCase().includes(needle)));
    const next = configurationButton('Next',()=>{page++;showInventory();});
    const previous = configurationButton('Previous',()=>{page--;showInventory();});
    next.disabled = (page+1)*25 >= rows.length;
    previous.disabled = page===0;
    matches.replaceChildren(el('p',{},rows.length+' matching records'),
     el('ul',{},rows.slice(page*25,(page+1)*25).map(record=>el('li',{},
      humanLabel(record.module)+' · '+(record.values.label||record.values.name||record.key)+' · '+record.record_id))),
     el('div',{class:'question-import-actions'},previous,next));
   }
   search.addEventListener('input',()=>{page=0;showInventory();});
   showInventory();
   discoveryPanel.replaceChildren(...[el('p',{class:'helper'},'Company '+result.company+' · '+humanLabel(result.mode)),
    el('ul',{},Object.entries(result.coverage).map(([module,item])=>
     el('li',{},humanLabel(module)+' · '+humanLabel(item.status)+' · '+item.records+' observed'))),
    el('label',{},'Search observed configuration',search),matches,
    compareItems.length?el('p',{},compareItems.length+' workbook rows compared. Export the comparison for row evidence.'):null,
    configurationButton(compareItems.length?'Export read-only comparison':'Export read-only inventory',()=>
     save('configuration-discovery.json',result))].filter(Boolean));
  } catch(error) {
   discoveryPanel.replaceChildren(el('p',{class:'notice amber'},error.message));
  }
 }
 async function compareWorkbook(name, data) {
  const project = configuration.project;
  const prepared = await configurationRequest('prepare',{project,name,data,mode:mode.value});
  if (project !== configuration.project) return;
  await loadConfigurationPlan(prepared.plan);
  await loadConfigurationHistory();
 }
 async function workbookPayload(input=file) {
  const upload = input.files[0];
  if (!upload || upload.size > 5*1024*1024) throw Error('Select a workbook up to 5 MB.');
  const bytes = new Uint8Array(await upload.arrayBuffer());
  let binary = '';
  for(let offset=0;offset<bytes.length;offset+=8192) binary+=String.fromCharCode(...bytes.subarray(offset,offset+8192));
  return {name:upload.name,data:btoa(binary)};
 }
 const prepare = configurationButton('Compare workbook',async()=>{
  const upload = await workbookPayload();
  await compareWorkbook(upload.name,upload.data);
 },true);
 const trySample = configurationButton('Try sample workbook',()=>compareWorkbook('configuration-example.csv',btoa(sampleContent)));
 const setSnapshot = configurationButton('Import synthetic snapshot',async()=>{
  const upload = snapshot.files[0];
  if (!upload || upload.size > 5*1024*1024) throw Error('Select a synthetic snapshot JSON file up to 5 MB.');
  const records = JSON.parse(await upload.text());
  await configurationRequest('snapshot',{project:configuration.project,revision:configuration.revision,records});
  await loadConfigurationHistory();
  $('configuration-output').replaceChildren(el('p',{class:'notice neutral'},'Synthetic snapshot imported. Compare the workbook again.'));
 });
 const audit = configurationButton('Export project audit',async()=>{
  const all = [];
  let page;
  do {
   page = await configurationRequest('audit',{project:configuration.project,after:all.at(-1)?.id || 0});
   all.push(...page);
  } while (page.length === 250);
  save('configuration-audit.json',all);
 });
 const exportSnapshot = configurationButton('Export latest captured snapshot',async()=>{
  const history = await configurationRequest('snapshot-history',{project:configuration.project});
  const latest = history.snapshots[0];
  if (!latest) throw Error('This project has no captured snapshot.');
  const snapshot = await configurationRequest('snapshot-history',{project:configuration.project,revision:latest.revision});
  save('configuration-snapshot-'+snapshot.revision+'.json',{
   records:snapshot.records,complete_modules:snapshot.coverage.complete_modules,
  });
 });
 const sample = configurationButton('Download sample CSV',
  ()=>save('configuration-example.csv',sampleContent,'text/csv'));
 const snapshotLabel = el('input',{maxlength:'100',placeholder:'e.g. QA configuration'});
 const environment = el('select',{},['source','target','dev','qa','production','historical','synthetic']
  .map(value=>el('option',{value},humanLabel(value))));
 const sourceKind = el('select',{},Object.entries({
  connected:'Current connected company',project:'Current synthetic project',historical:'Historical project revision',
  workbook:'Selected workbook',import:'Selected snapshot JSON',sap_xml:'Selected SAP Recruiting XML',
 }).map(([value,label])=>el('option',{value},label)));
 const sapFile = el('input',{type:'file',accept:'.xml'});
 const revision = el('input',{type:'number',min:'0',step:'1'});
 const compareSource = el('select',{},el('option',{value:''},'Choose a source snapshot'));
 const compareTarget = el('select',{},el('option',{value:''},'Current synthetic project'));
 const mappings = el('textarea',{rows:'3',placeholder:'[{"module":"job_field","source_key":"source-grade","target_key":"grade"}]'});
 const selective = el('input',{type:'checkbox'});
 const migrationMode = el('select',{},Object.entries(configurationModes)
  .filter(([value])=>!['REPLACE_CONFIGURATION','MANUAL_REVIEW','COMPARE_ONLY'].includes(value))
  .map(([value,label])=>el('option',{value},label)));
 const migrationOutput = el('div',{id:'configuration-migration-output',role:'status'});
 async function refreshEnvironments() {
  const project = configuration.project;
  const snapshots = await configurationRequest('environment-snapshots',{project});
  if (project!==configuration.project) return;
  for (const [select,label] of [[compareSource,'Choose a source snapshot'],[compareTarget,'Current synthetic project']]) {
   const previous = select.value;
   select.replaceChildren(el('option',{value:''},label),...snapshots.map(item=>
    el('option',{value:item.id},item.label+' · '+humanLabel(item.environment)+' · '+humanLabel(item.kind))));
   select.value = snapshots.some(item=>item.id===previous)?previous:'';
  }
 }
 const migrationControls = el('details',{id:'configuration-migration-controls',class:'technical'},
  el('summary',{},'Compare and migrate environments'),
  el('div',{class:'form-grid'},el('label',{},'Snapshot label',snapshotLabel),
   el('label',{},'Environment',environment),el('label',{},'Capture from',sourceKind),
   el('label',{},'Historical revision',revision),el('label',{},'SAP Recruiting XML',sapFile)),
  configurationButton('Capture environment snapshot',async()=>{
   const project=configuration.project;
   const kind=sourceKind.value;
   const inputs = kind==='connected'?discoveryRequest():kind==='historical'?{revision:revision.value===''?null:Number(revision.value)}:
    kind==='workbook'?{workbook:await workbookPayload()}:kind==='sap_xml'?{workbook:await workbookPayload(sapFile)}:
    kind==='import'?{snapshot:JSON.parse(await snapshot.files[0]?.text()||'null')}:{};
   const captured=await configurationRequest('environment-capture',{project,label:snapshotLabel.value,
    environment:environment.value,kind,...inputs});
   if (project!==configuration.project) return;
   await refreshEnvironments();
   compareSource.value=captured.id;
   migrationOutput.textContent='Saved '+captured.label+'.';
  }),
  el('div',{class:'form-grid'},el('label',{},'Source',compareSource),el('label',{},'Target',compareTarget),
   el('label',{},'Migration mode',migrationMode)),
  el('label',{},'Reviewed identity mappings (optional JSON)',mappings),
  el('label',{},selective,' Compare mapped records only'),
  el('div',{class:'question-import-actions'},
   configurationButton('Compare environments',()=>compareEnvironments(false)),
   configurationButton('Draft synthetic migration',()=>compareEnvironments(true))),
  migrationOutput);
 migrationControls.addEventListener('refresh-snapshots',()=>refreshEnvironments().catch(()=>{}));
 async function compareEnvironments(prepare) {
  const project=configuration.project;
  const result=await configurationRequest('environment-compare',{project,source:compareSource.value,
   target:compareTarget.value||null,mappings:JSON.parse(mappings.value.trim()||'[]'),mapped_only:selective.checked,
   mode:prepare?migrationMode.value:'COMPARE_ONLY',prepare});
  if (project!==configuration.project) return;
  if (prepare) {
   await loadConfigurationPlan(result.plan);
   await loadConfigurationHistory();
   migrationOutput.textContent='Synthetic migration draft is open for review.';
   return;
  }
  const proposals=result.comparison.proposals;
  migrationOutput.replaceChildren(el('p',{},proposals.length+' source rows compared. Target-only and unknown rows are included in the export.'),
   el('ul',{},proposals.slice(0,30).map(row=>el('li',{},row.resource.key+' · '+humanLabel(row.outcome),
    el('ul',{},row.differences.map(change=>el('li',{},change.field+' · '+JSON.stringify(change.before)+' → '+JSON.stringify(change.after)))),
    row.issues.length?el('p',{},row.issues.join(' ')):null))),
   configurationButton('Export comparison',()=>save('environment-comparison.json',result)));
 }
 const page = el('section',{id:'page-configure',class:'page',hidden:''},
  el('div',{class:'page-heading'},el('div',{},el('h1',{},'Configuration workspace'),
   el('p',{id:'configuration-availability',role:'status'}))),
  el('div',{id:'configuration-tools',hidden:''},
   el('section',{class:'card action-card configuration-card'},el('h2',{},'Projects'),
    el('div',{class:'form-grid'},el('label',{},'Project',projectSelect),el('label',{},'New project name',newName)),
    createProject),
   el('div',{id:'configuration-project-tools',hidden:''},
    el('section',{class:'card action-card configuration-card'},el('h2',{},'Configuration consultant'),
     el('label',{},'Requirement',requirement),
     el('label',{},attach,' Include the selected workbook'),consult,
     el('div',{id:'configuration-conversation',role:'log','aria-live':'polite'})),
    el('section',{class:'card action-card configuration-card'},el('h2',{},'Workbook and snapshot'),
     el('p',{id:'configuration-tenant',class:'helper'}),
     el('div',{class:'form-grid'},el('label',{},'Desired configuration workbook',file),el('label',{},'Comparison mode',mode)),
     el('div',{class:'question-import-actions'},prepare,trySample,sample),
     el('details',{class:'technical'},el('summary',{},'Import observed configuration'),el('label',{},'Synthetic snapshot JSON',snapshot),el('div',{class:'question-import-actions'},setSnapshot,exportSnapshot)),
     el('label',{},'Saved plan',saved),audit,
     el('details',{class:'technical'},el('summary',{},'Connected company discovery'),
      el('p',{class:'helper'},'Read supported configuration APIs using the current company connection. Results are used for comparison only.'),
      el('label',{},'Read options for one job field (optional)',optionParent),
      el('div',{class:'question-import-actions'},probe,compareConnected),discoveryPanel),migrationControls),
    el('p',{id:'configuration-feedback',role:'status',hidden:''}),
    el('section',{id:'configuration-output',class:'configuration-card','aria-live':'polite'}),
    el('section',{class:'card action-card configuration-card'},el('h2',{},'Chrome connector'),
     el('label',{},'Extension ID',el('input',{id:'configuration-connector-id',maxlength:'32',autocomplete:'off'})),
     el('div',{class:'question-import-actions'},configurationButton('Pair and discover',pairConfigurationConnector),
      configurationButton('Disconnect connector',async()=>{
       const project = configuration.project;
       await configurationRequest('connector-revoke',{project});
       if (configuration.project !== project) return;
       configuration.paired = null;
       $('configuration-connector-status').textContent = 'Connector disconnected for this project.';
       renderConfigurationPlan();
      })),
     el('p',{id:'configuration-connector-status',class:'helper',role:'status'}),
     el('details',{class:'technical'},el('summary',{},'Recover connector result'),
      el('label',{},'Command ID',el('input',{id:'configuration-connector-command',maxlength:'32'})),
      configurationButton('Verify command',verifyConfigurationConnector))))));
 document.querySelector('nav .nav[data-page="activity"]').before(el('button',{class:'nav','data-page':'configure'},'Configure'));
 $('page-activity').before(page);
}

setupConfigurationWorkspace();
(async()=>{try{await refresh();resetConnection();renderCards();renderStatus();showPage(location.hash.slice(1)||'features');}catch(e){toast(e.message);$('feature-grid').replaceChildren(el('p',{class:'notice error'},e.message));}})();
