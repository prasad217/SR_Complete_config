const assert = require('node:assert/strict');
const {mkdtemp, cp, writeFile, rm} = require('node:fs/promises');
const path = require('node:path');
const {tmpdir} = require('node:os');
const {pathToFileURL} = require('node:url');
const {test, before, after} = require('node:test');

const project = 'a'.repeat(32);
const tenant = 'synthetic-' + 'b'.repeat(24);
const secret = 'z'.repeat(43);
const command = 'c'.repeat(32);
const authorizer = 'http://127.0.0.1:18811/api/connector/claim';
const sender = {url: 'http://127.0.0.1:18811/#configure', origin: 'http://127.0.0.1:18811', tab: {id: 1}, frameId: 0};
const values = {question: 'Continue?', type: 'radio', required: false};
let folder, createConnector;

before(async () => {
  folder = await mkdtemp(path.join(tmpdir(), 'sr-connector-module-'));
  await cp(path.join(__dirname, '..', 'extension'), folder, {recursive: true});
  await writeFile(path.join(folder, 'package.json'), '{"type":"module"}');
  ({createConnector} = await import(pathToFileURL(path.join(folder, 'protocol.js'))));
});
after(async () => { if (folder) await rm(folder, {force: true, recursive: true}); });

const message = (type, fields = {}) => ({version: 1, type, project, tenant, ...fields});

function fixture() {
  const state = {};
  const packet = {version: 1, command, project, tenant, plan: 'd'.repeat(32), fingerprint: 'e'.repeat(64),
    expires: 1200, resource: {module: 'screening_question', key: 'test question'}, values: {...values}};
  let saves = 0;
  let reads = 0;
  const storage = {
    get: async key => ({[key]: state[key]}),
    set: async update => {
      if (Object.keys(update).some(key => key.startsWith('target:'))) saves += 1;
      Object.assign(state, structuredClone(update));
    },
  };
  const transport = async (url, options) => {
    reads += 1;
    assert.equal(url, authorizer);
    assert.equal(options.credentials, 'omit');
    assert.equal(options.redirect, 'error');
    return {ok: true, json: async () => structuredClone(packet)};
  };
  return {packet, storage, create: () => createConnector(storage, transport, () => 1000000),
    saves: () => saves, reads: () => reads, state};
}

test('blocks unknown senders and unpublished instruction shapes', async () => {
  const route = fixture().create();
  await assert.rejects(route({version:1,type:'HELLO'}, {...sender, origin:'https://fixture.example'}), /local Workbench/);
  await assert.rejects(route({version:1,type:'HELLO'}, {...sender, frameId: 2}), /top-level/);
  await assert.rejects(route({version:2,type:'HELLO'}, sender), /protocol/);
  await assert.rejects(route(message('APPLY',{command,secret}),sender),/Pair this project/);
});

test('pairs to a tenant and advertises only synthetic adapters', async () => {
  const route = fixture().create();
  assert.equal((await route(message('PAIR',{challenge:secret}), sender)).state,'PAIRED');
  const discovery = await route(message('DISCOVER'),sender);
  assert.equal(discovery.tenant,tenant);
  assert.equal(discovery.capabilities.length,7);
  assert.equal(discovery.batch,true);
  assert(discovery.capabilities.every(adapter=>adapter.live===false));
  await assert.rejects(route(message('DISCOVER',{tenant:'synthetic-'+'f'.repeat(24)}),sender),/Pair this project/);
  await assert.rejects(route(message('APPLY',{command,secret,url:'https://fixture.example'}),sender),/Unsupported command/);
});

test('applies once and independently verifies after worker restart', async () => {
  const f = fixture();
  const route = f.create();
  await route(message('PAIR',{challenge:secret}), sender);
  const input = message('APPLY',{command,secret});
  const receipts = await Promise.all([route(input,sender),route(input,sender)]);
  assert(receipts.every(receipt=>receipt.state==='VERIFIED'));
  assert.equal(f.saves(),1);
  assert.equal(f.reads(),1);
  assert.equal((await f.create()(message('VERIFY',{command}),sender)).state,'VERIFIED');
});

test('missing effect after a save intent requires reconciliation on restart', async () => {
  const f = fixture();
  const route = f.create();
  await route(message('PAIR',{challenge:secret}), sender);
  f.storage.set = async values => {
    if (Object.keys(values)[0].startsWith('target:')) throw Error('Worker suspended');
    Object.assign(f.state,values);
  };
  await assert.rejects(route(message('APPLY',{command,secret}),sender),/suspended/);
  assert.equal((await f.create()(message('VERIFY',{command}),sender)).state,'RECONCILE_REQUIRED');
  assert.equal((await f.create()(message('APPLY',{command,secret}),sender)).state,'RECONCILE_REQUIRED');
  assert.equal(f.reads(),1);
});

test('rejects tampered binding, unsupported adapter and expired authority', async () => {
  const f = fixture();
  const route = f.create();
  await route(message('PAIR',{challenge:secret}),sender);
  const input = message('APPLY',{command,secret});
  f.packet.fingerprint='bad';
  await assert.rejects(route(input,sender),/Invalid, expired/);
  f.packet.fingerprint='e'.repeat(64);
  f.packet.resource.module='__proto__';
  await assert.rejects(route(input,sender),/Invalid, expired/);
  f.packet.resource.module='job_specific_question';
  f.packet.expires=999;
  await assert.rejects(route(input,sender),/Invalid, expired/);
  f.packet.expires=1200;
  f.packet.values={question:'Question',type:'select',selectionType:'single',answers:['A','B']};
  assert.equal((await route(input,sender)).state,'VERIFIED');
  assert.equal(f.saves(),1);
});
