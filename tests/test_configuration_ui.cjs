/* DOM tests against the running local application and a packaged connector fixture. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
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
    Object.defineProperty(element('configuration-workbook'),'files',{value:[workbook]});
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
      if (message.type === 'DISCOVER') return respond({capabilities:[{scope:'library'},{scope:'job_specific'}]});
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
    assert.deepEqual(errors,[]); checks++;
    console.log(JSON.stringify({status:'passed',checks,workbook_rows:18,connector:'fixture plus HTTP'}));
  } finally {
    dom.window.close();
  }
}

run().catch(error=>{console.error(error);process.exitCode=1;});
