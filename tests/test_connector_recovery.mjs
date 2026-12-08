import assert from 'node:assert/strict';
import {randomBytes} from 'node:crypto';
import {performance} from 'node:perf_hooks';
import {test} from 'node:test';
import {createConnector} from '../extension/protocol.js';

const origin = 'http://127.0.0.1:18814';
const sender = {url: origin + '/#configure', origin, frameId: 0, tab: {id: 1}};
const clock = 1_796_720_000_000;

function fixture() {
  const records = new Map();
  const authorizations = new Map();
  const targetWrites = new Map();
  const claims = new Map();
  let writeFault;
  let time = clock;
  const storage = {
    async get(key) {
      return records.has(key) ? {[key]: structuredClone(records.get(key))} : {};
    },
    async set(entries) {
      for (const [key, value] of Object.entries(entries)) {
        if (key.startsWith('target:')) {
          if (writeFault?.(key, value)) throw new Error('Worker stopped before target storage');
          targetWrites.set(key, (targetWrites.get(key) || 0) + 1);
        }
        records.set(key, structuredClone(value));
      }
    },
  };
  const transport = async (url, request) => {
    assert.equal(url, origin + '/api/connector/claim');
    assert.equal(request.credentials, 'omit');
    assert.equal(request.redirect, 'error');
    const {command, secret} = JSON.parse(request.body);
    claims.set(command, (claims.get(command) || 0) + 1);
    const issuance = authorizations.get(command);
    if (issuance?.secret !== secret) return {ok: false};
    return {ok: true, json: async () => structuredClone(issuance.packet)};
  };
  const project = randomBytes(16).toString('hex');
  const tenant = 'synthetic-' + randomBytes(12).toString('hex');
  const plan = randomBytes(16).toString('hex');
  const binding = {version: 1, project, tenant};
  let route = createConnector(storage, transport, () => time);

  return {
    project, tenant, records, claims, targetWrites, authorizations,
    restart() { route = createConnector(storage, transport, () => time); },
    tick(ms) { time += ms; },
    fault(fn) { writeFault = fn; },
    send(message, from = sender) { return route({...binding, ...message}, from); },
    async pair() {
      const challenge = randomBytes(32).toString('base64url');
      const result = await this.send({type: 'PAIR', challenge});
      assert.equal(result.state, 'PAIRED');
    },
    issue(module, key, values) {
      const command = randomBytes(16).toString('hex');
      const secret = randomBytes(32).toString('base64url');
      authorizations.set(command, {secret, packet: {
        ...binding, command, plan, fingerprint: 'a'.repeat(64),
        resource: {module, key}, values, expires: Math.floor(time / 1000) + 90,
      }});
      return {type: 'APPLY', command, secret};
    },
    read(command) { return this.send({type: 'VERIFY', command}); },
  };
}

const questions = [
  ['screening_question', {question: 'Describe your synthetic work history.', type: 'text', inputSize: 'small'}],
  ['screening_question', {question: 'Is the synthetic input complete?', type: 'radio'}],
  ['screening_question', {question: 'Select one synthetic option.', type: 'select', selectionType: 'single', answers: ['A', 'B']}],
  ['job_specific_question', {question: 'Select synthetic options.', type: 'select', selectionType: 'multiple', answers: ['A', 'B']}],
  ['job_specific_question', {question: 'Enter a synthetic budget.', type: 'currency', currency: 'USD'}],
  ['job_specific_question', {question: 'Confirm the synthetic exercise.', type: 'checkbox'}],
];

test('lost creation response and duplicate delivery recover one recorded write', async () => {
  const f = fixture();
  await f.pair();
  const [module, values] = questions[0];
  const first = f.issue(module, 'same-key', values);
  await f.send(first);
  f.restart();
  const receipt = await f.read(first.command);
  assert.equal(receipt.state, 'VERIFIED');
  assert.equal(receipt.record, 'ext-' + first.command);
  assert.deepEqual(await f.send(first), receipt);
  assert.equal(f.claims.get(first.command), 1);
  assert.deepEqual([...f.targetWrites.values()], [1]);
});

test('identical existing configuration retains its original ID and duplicate status after recovery', async () => {
  const f = fixture();
  await f.pair();
  const [module, values] = questions[0];
  const first = f.issue(module, 'identical', values);
  const original = await f.send(first);
  const repeat = f.issue(module, 'identical', {...values});
  const observed = await f.send(repeat);
  assert.deepEqual(observed, {state: 'DUPLICATE', command: repeat.command, record: original.record});
  f.restart();
  assert.deepEqual(await f.read(repeat.command), observed);
  assert.deepEqual(await f.send(repeat), observed);
  assert.equal(f.claims.get(repeat.command), 1);
  assert.deepEqual([...f.targetWrites.values()], [1]);
});

test('same key with different values stays blocked after restart', async () => {
  const f = fixture();
  await f.pair();
  const [module, values] = questions[0];
  const first = f.issue(module, 'conflicting', values);
  await f.send(first);
  const conflicting = f.issue(module, 'conflicting', {...values, question: 'Changed synthetic question'});
  const expected = {state: 'RECONCILE_REQUIRED', command: conflicting.command};
  assert.deepEqual(await f.send(conflicting), expected);
  f.restart();
  assert.deepEqual(await f.read(conflicting.command), expected);
  assert.deepEqual(await f.send(conflicting), expected);
  assert.equal(f.claims.get(conflicting.command), 1);
  assert.deepEqual([...f.targetWrites.values()], [1]);
  assert.deepEqual(f.records.get('target:' + f.project + ':' + module + ':conflicting').values, values);
});

test('interruption after write intent requires reconciliation and never repeats the write', async () => {
  const f = fixture();
  await f.pair();
  const [module, values] = questions[0];
  const interrupted = f.issue(module, 'interrupted', values);
  f.fault(() => true);
  await assert.rejects(f.send(interrupted), /stopped before target storage/);
  f.fault(undefined);
  f.restart();
  const result = await f.read(interrupted.command);
  assert.equal(result.state, 'RECONCILE_REQUIRED');
  assert.deepEqual(await f.send(interrupted), result);
  assert.equal(f.claims.get(interrupted.command), 1);
  assert.equal(f.targetWrites.size, 0);
});

test('readback detects drift in a previously verified record', async () => {
  const f = fixture();
  await f.pair();
  const [module, values] = questions[0];
  const requested = f.issue(module, 'observed', values);
  assert.equal((await f.send(requested)).state, 'VERIFIED');
  f.records.get('target:' + f.project + ':' + module + ':observed').values.question = 'Manual synthetic edit';
  assert.equal((await f.read(requested.command)).state, 'RECONCILE_REQUIRED');
  assert.deepEqual([...f.targetWrites.values()], [1]);
});

test('rejects cross-tenant, off-origin, nested, expired and mistyped messages', async () => {
  const f = fixture();
  await f.pair();
  const [module, values] = questions[0];
  const issued = f.issue(module, 'bound', values);
  await assert.rejects(f.send({...issued, tenant: 'synthetic-' + '0'.repeat(24)}), /Pair this project/);
  await assert.rejects(f.send({...issued, project: [f.project]}), /Invalid project binding/);
  await assert.rejects(f.send(issued, {...sender, origin: 'http://127.0.0.1:18815'}), /top-level tab/);
  await assert.rejects(f.send(issued, {...sender, frameId: 1}), /top-level tab/);
  await assert.rejects(f.send(issued, {...sender, url: 'https://workbench.example/'}), /top-level tab/);
  f.tick(91_000);
  await assert.rejects(f.send(issued), /Invalid, expired or mismatched/);
  assert.equal(f.targetWrites.size, 0);
});

test('capability discovery advertises both fixture scopes and no live adapters', async () => {
  const f = fixture();
  await f.pair();
  await f.pair();
  const result = await f.send({type: 'DISCOVER'});
  assert.deepEqual(result.capabilities.filter(capability => capability.module.endsWith('_question')).map(({module, live}) => ({module, live})), [
    {module: 'screening_question', live: false}, {module: 'job_specific_question', live: false},
  ]);
  assert.equal([...f.records.keys()].filter(key => key.startsWith('pair:')).length, 1);
});

test('service worker exposes an asynchronous message response with the MV3 listener', async () => {
  const previousChrome = globalThis.chrome;
  let listener;
  globalThis.chrome = {
    storage: {local: {}},
    runtime: {onMessageExternal: {addListener(callback) { listener = callback; }}},
  };
  try {
    await import('../extension/worker.js');
    const request = (message, from) => new Promise(resolve => {
      assert.equal(listener(message, from, resolve), true);
    });
    assert.deepEqual(await request({type: 'HELLO', version: 1}, sender), {
      ok: true, result: {version: 1, state: 'AVAILABLE', simulation: true, batch: true},
    });
    const denied = await request({type: 'HELLO', version: 1}, {...sender, frameId: 9});
    assert.equal(denied.ok, false);
    assert.match(denied.error, /top-level tab/);
  } finally {
    if (previousChrome === undefined) delete globalThis.chrome;
    else globalThis.chrome = previousChrome;
  }
});

for (const count of [6, 18, 100, 300, 1262, 2572, 3000]) {
  test(`sequential connector fixture verifies ${count} synthetic rows`, async t => {
    const f = fixture();
    await f.pair();
    const started = performance.now();
    for (let index = 0; index < count; index += 1) {
      if (index === Math.floor(count / 2)) f.restart();
      const [module, values] = questions[index % questions.length];
      const issued = f.issue(module, 'synthetic-' + index, values);
      const applied = await f.send(issued);
      assert.equal(applied.state, 'VERIFIED');
      assert.deepEqual(await f.read(issued.command), applied);
    }
    assert.equal(f.targetWrites.size, count);
    assert.equal(f.claims.size, count);
    assert([...f.targetWrites.values()].every(writes => writes === 1));
    t.diagnostic(`${count} verified through extension protocol, ${Math.round(performance.now() - started)} ms`);
  });
}
