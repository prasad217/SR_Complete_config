/* DOM tests against the running local application and a packaged connector fixture. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {JSDOM, VirtualConsole} = require('jsdom');

const base = process.env.SR_TEST_URL || 'http://127.0.0.1:18812';
const root = path.join(__dirname,'..');
let cookie = '';
let csrf = '';
let checks = 0;
const errors = [];
let window;

async function waitFor(predicate) {
  const until = Date.now() + 5000;
  while (Date.now() < until) {
    if (predicate()) return;
    await new Promise(resolve => setTimeout(resolve, 15));
  }
  throw Error('Timed out waiting for: '+predicate.toString()+' · '+window.document.querySelector('#toast')?.textContent);
}

function element(id) {
  return window.document.getElementById(id);
}

function click(label) {
  const found = [...element('page-configure').querySelectorAll('button')]
    .find(button => button.textContent === label && !button.closest('[hidden]'));
  assert(found, label);
  found.click();
}

async function request(route, options = {}) {
  const response = await fetch(new URL(route, base), {...options, headers:{
    ...(options.headers || {}), ...(cookie ? {Cookie:cookie} : {}),
  }});
  if (response.headers.has('set-cookie')) cookie = response.headers.get('set-cookie').split(';')[0];
  if (new URL(route, base).pathname === '/api/session') csrf = (await response.clone().json()).csrf;
  return response;
}

async function run() {
  const browserConsole = new VirtualConsole();
  browserConsole.on('jsdomError', error=>errors.push(error.message));
  const page = await request('/');
  assert.equal(page.status, 200);
  const dom = new JSDOM(await page.text(), {url:base+'/#configure',runScripts:'outside-only',
    pretendToBeVisual:true,virtualConsole:browserConsole});
  window = dom.window;
  try {
    window.fetch = request;
    window.scrollTo = ()=>{};
    window.HTMLElement.prototype.scrollIntoView = ()=>{};
    window.structuredClone = structuredClone;
    window.URL.createObjectURL = ()=>'blob:fixture';
    window.URL.revokeObjectURL = ()=>{};
    const app = await request('/app.js');
    window.eval(await app.text());
    await waitFor(()=>element('configuration-tools')&&!element('configuration-tools').hidden);
    assert.equal(window.document.title,'Configure · SR Workbench'); checks++;

    element('configuration-project-name').value = 'Integration test synthetic project';
    click('Create project');
    await waitFor(()=>element('configuration-tenant').textContent.includes('revision 0'));
    const file = fs.readFileSync(path.join(root,'templates','SR_Implementation_Workbook_Hybrid.xlsx'));
    const workbook = {name:'Synthetic_Questions.xlsx',size:file.length,arrayBuffer:async()=>Uint8Array.from(file).buffer};
    Object.defineProperty(element('configuration-workbook'),'files',{value:[workbook],configurable:true});
    click('Compare workbook');
    await waitFor(()=>element('configuration-output').textContent.includes('DRAFT'));
    const work = element('configuration-output');
    assert.match(work.textContent,/18 create missing/); checks++;
    assert.equal(work.querySelectorAll('tbody tr').length,18); checks++;
    assert.match(work.textContent,/Screening Questions!A/); checks++;
    click('Approve synthetic batch');
    await waitFor(()=>work.textContent.includes('APPROVED'));
    checks++;

    const extensionId = 'a'.repeat(32);
    let packet;
    window.chrome = {runtime:{sendMessage:(identifier,message,reply)=>{
      const respond = result=>reply({ok:true,result});
      if (identifier !== extensionId) return reply({ok:false,error:'Unexpected extension'});
      if (message.type === 'HELLO') return respond({state:'AVAILABLE'});
      if (message.type === 'PAIR') return respond({...message,state:'PAIRED'});
      if (message.type === 'DISCOVER') return respond({tenant:message.tenant,simulation:true,
        capabilities:[{scope:'library'},{scope:'job_specific'}]});
      if (message.type === 'APPLY') {
        const headers = {'Content-Type':'application/json',Origin:'chrome-extension://'+extensionId};
        const body = JSON.stringify({command:message.command,secret:message.secret});
        fetch(new URL('/api/connector/claim',base),{method:'POST',headers,body})
          .then(async response=>{
            if (!response.ok) throw Error('Fixture server rejected command '+response.status);
            packet=await response.json();
            respond({state:'VERIFIED',command:packet.command,record:'ext-'+packet.command});
          }).catch(error=>reply({ok:false,error:error.message}));
        return;
      }
      reply({ok:false,error:'Unexpected test message'});
    }}};
    element('configuration-connector-id').value = extensionId;
    click('Pair and discover');
    await waitFor(()=>element('configuration-connector-status').textContent.includes('Paired'));
    checks++;
    click('Test first question in connector');
    await waitFor(()=>element('configuration-connector-status').textContent.includes('VERIFIED'));
    assert.equal(packet.version,1); checks++;
    assert.match(packet.resource.module,/question$/); checks++;
    const noOrigin = await fetch(new URL('/api/connector/claim',base),{method:'POST',headers:{
      'Content-Type':'application/json',
    },body:'{}'});
    assert.equal(noOrigin.status,403); checks++;
    const foreignOrigin = await request('/api/platform/projects',{method:'POST',headers:{
      'Content-Type':'application/json','X-SR-CSRF':csrf,Origin:'https://fixture.invalid',
    },body:'{}'});
    assert.equal(foreignOrigin.status,403); checks++;
    click('Start approved batch');
    await waitFor(()=>work.textContent.includes('RUNNING'));
    click('Run batch');
    await waitFor(()=>work.textContent.includes('COMPLETED'));
    assert.match(work.textContent,/18 verified/); checks++;
    const actions = await request('/api/business-actions.json');
    assert.equal(actions.status,200); checks++;
    assert.equal((await actions.json()).actions.length,353); checks++;
    const {createConnector} = await import(pathToFileURL(path.join(root,'extension','protocol.js')));
    const storage = new Map();
    const fixture = {
      get: async key => ({[key]:storage.get(key)}),
      set: async values => { for (const [key,value] of Object.entries(values)) storage.set(key,structuredClone(value)); },
    };
    const sender = {url:base+'/#configure',origin:base,tab:{id:15},frameId:0};
    let loseReply = false;
    const transport = (url,options) => fetch(url,{...options,headers:{
      ...options.headers,Origin:'chrome-extension://'+extensionId,
    }});
    let route = createConnector(fixture,transport);
    window.chrome = {runtime:{sendMessage:(identifier,message,reply)=>{
      assert.equal(identifier,extensionId);
      route(message,sender).then(result=>{
        if (loseReply && message.type === 'APPLY' && Object.hasOwn(result,'values')) {
          loseReply = false;
          route = createConnector(fixture,transport);
          reply({ok:false,error:'Synthetic browser interruption after save'});
        } else reply({ok:true,result});
      }).catch(error=>reply({ok:false,error:error.message}));
    }}};
    const planRequest = async (action,data) => {
      const response = await request('/api/platform/'+action,{method:'POST',headers:{
        'Content-Type':'application/json','X-SR-CSRF':csrf,
      },body:JSON.stringify(data)});
      assert.equal(response.status,200,await response.clone().text());
      return response.json();
    };
    const previousProject = element('configuration-projects').value;
    element('configuration-project-name').value = 'Stuck six-question fixture';
    click('Create project');
    await waitFor(()=>element('configuration-projects').value &&
      element('configuration-projects').value!==previousProject);
    const mixed = fs.readFileSync(path.join(root,'templates','SR_Workbench_Synthetic_Mixed_Modules.xlsx'));
    const upload = {name:'Synthetic_Mixed.xlsx',size:mixed.length,arrayBuffer:async()=>Uint8Array.from(mixed).buffer};
    Object.defineProperty(element('configuration-workbook'),'files',{value:[upload],configurable:true});
    click('Compare workbook');
    await waitFor(()=>work.textContent.includes('8 create missing'));
    assert(!work.textContent.includes('nullnull')); checks++;
    assert.match(work.textContent,/No existing record in the reviewed snapshot/); checks++;
    await waitFor(()=>!!element('configuration-plans').value);
    const stuck = element('configuration-plans').value;
    const project = element('configuration-projects').value;
    const repeated = await planRequest('prepare',{project,name:upload.name,data:mixed.toString('base64'),mode:'AUTO'});
    assert.equal(repeated.plan,stuck);
    assert.equal(repeated.reused,true);
    assert.equal((await planRequest('history',{project})).plans.length,1); checks++;
    click('Approve synthetic batch');
    await waitFor(()=>work.textContent.includes('APPROVED'));
    element('configuration-connector-id').value = extensionId;
    click('Pair and discover');
    await waitFor(()=>element('configuration-connector-status').textContent.includes('batch execution available'));
    click('Test first question in connector');
    await waitFor(()=>element('configuration-connector-status').textContent.includes('VERIFIED'));
    click('Start approved batch');
    await waitFor(()=>work.textContent.includes('RUNNING') && work.textContent.includes('8 pending'));
    loseReply = true;
    click('Continue through connector');
    await waitFor(()=>element('configuration-feedback').textContent.includes('Synthetic browser interruption'));
    const interrupted = await planRequest('report',{plan:stuck});
    assert.equal(interrupted.execution_method,'connector'); checks++;
    assert.equal(interrupted.results.SAVE_INTENT,1); checks++;
    assert.equal(interrupted.operations[0].connector_receipt,null); checks++;
    click('Run batch');
    await waitFor(()=>work.textContent.includes('COMPLETED'));
    assert.equal(element('configuration-plans').selectedOptions[0].textContent,`COMPLETED · ${stuck.slice(0,8)}`); checks++;
    const report = await planRequest('report',{plan:stuck});
    assert.deepEqual(report.connector_effects,{created:7,existing_identical:1}); checks++;
    assert.equal(report.operations.filter(op=>op.resource.module.endsWith('_question') &&
      op.state==='VERIFIED' && op.connector_receipt?.record===op.expected_id).length,6); checks++;
    assert(report.operations.findIndex(op=>op.resource.module==='job_field') <
      report.operations.findIndex(op=>op.resource.module==='field_option')); checks++;
    assert.equal([...storage.keys()].filter(key=>key.startsWith('target:')).length,8); checks++;
    assert.match(work.textContent,/8 verified/); checks++;

    const updateText = 'Module,Key,Label,Category,Visible\njob_field,synthetic grade,Revised synthetic grade,job,Yes\n';
    const update = {...workbook, name:'update.csv', size:updateText.length,
      arrayBuffer:async()=>Uint8Array.from(Buffer.from(updateText)).buffer};
    Object.defineProperty(element('configuration-workbook'),'files',{value:[update],configurable:true});
    click('Compare workbook');
    await waitFor(()=>work.textContent.includes('1 update existing'));
    await waitFor(()=>element('configuration-plans').value && element('configuration-plans').value!==stuck);
    const updatePlan = element('configuration-plans').value;
    click('Approve synthetic batch');
    await waitFor(()=>work.textContent.includes('APPROVED'));
    click('Start connector batch');
    await waitFor(()=>work.textContent.includes('COMPLETED'));
    assert.equal(element('configuration-plans').selectedOptions[0].textContent,`COMPLETED · ${updatePlan.slice(0,8)}`); checks++;
    const updated = await planRequest('report',{plan:updatePlan});
    assert.deepEqual(updated.connector_effects,{updated:1}); checks++;
    assert.equal(updated.operations[0].expected_id,report.operations.find(op=>op.resource.module==='job_field').expected_id); checks++;
    click('Compare workbook');
    await waitFor(()=>work.textContent.includes('1 skip existing'));
    await waitFor(()=>!element('configuration-feedback').textContent);
    click('Read connected configuration');
    await waitFor(()=>element('page-configure').textContent.includes('Company demo-company'));
    assert.match(element('page-configure').textContent,/Job Field · Complete · 2 observed/); checks++;

    assert.deepEqual(errors,[]); checks++;
    if (process.env.SR_CONNECTOR_TEST_EVIDENCE) {
      fs.writeFileSync(process.env.SR_CONNECTOR_TEST_EVIDENCE,
        JSON.stringify({environment:'synthetic',transport:'packaged protocol with Chrome API fixtures',
          interrupted,recovered:report,updated},null,2)+'\n');
    }
    console.log(JSON.stringify({status:'passed',checks,simulator_rows:18,connector:'packaged connector plus HTTP and website',connector_question_rows:6,connector_other_rows:2}));
  } finally {
    dom.window.close();
  }
}

run().catch(error=>{console.error(error);process.exitCode=1;});
