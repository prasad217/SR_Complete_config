'use strict';

const $ = id => document.getElementById(id);
const id = new URLSearchParams(location.search).get('id');
const stageKey = 'review:' + id;
const receiptKey = 'receipts:' + id;
const {check, exactPage, digest} = QuestionWriter;
const host = 'https://www.smartrecruiters.com/*';
let offer;
let journal;
let busy = false;
let preparedRows = [];
let page = 0;
let stopRequested = false;
const pageSize = 50;

function notice(message) {
  $('status').textContent = message;
}

function showRows() {
  const results = new Map((journal?.rows || []).map(row => [row.sourceIndex, row]));
  const offset = page * pageSize;
  const visible = preparedRows.slice(offset, offset + pageSize);
  $('range').textContent = visible.length ? (offset + 1) + '–' + (offset + visible.length) + ' of ' + preparedRows.length : 'No eligible rows';
  $('previous').disabled = page === 0;
  $('next').disabled = offset + pageSize >= preparedRows.length;
  $('rows').replaceChildren(...visible.map(row => {
    const tr = document.createElement('tr');
    const add = value => {
      const td = document.createElement('td');
      td.textContent = value;
      tr.append(td);
      return td;
    };
    add(row.scope === 'library' ? 'Screening' : 'Job-specific');
    const name = add(row.title);
    const text = document.createElement('p');
    text.textContent = row.question;
    name.append(text);
    const settings = document.createElement('small');
    settings.textContent = [row.type, row.inputSize, row.selectionType, row.currency, ...row.answers].filter(Boolean).join(' · ');
    name.append(settings);
    add(row.sourceSheet + ' · row ' + row.sourceRow);
    const outcome = results.get(row.sourceIndex);
    add(outcome ? [outcome.status.replaceAll('_', ' '), outcome.recordId, outcome.detail].filter(Boolean).join(' · ') : 'Ready');
    return tr;
  }));
  if (journal) {
    const saved = journal.rows.filter(row => row.status === 'CREATED_TEXT_VERIFIED').length;
    const existing = journal.rows.filter(row => row.status === 'EXISTING_TITLE').length;
    const verifiedPresent = journal.rows.filter(row => row.status === 'PRESENT_TEXT_VERIFIED').length;
    $('progress').textContent = saved + ' saved and read back · ' + existing + ' existing titles skipped · ' +
      verifiedPresent + ' present after reconciliation · ' + preparedRows.length + ' selected';
  }
  enableControls();
}

function enableControls() {
  const targetReady = Boolean($('tabs').value && $('tenant').value.trim() && $('verified-tenant').checked);
  $('approve').disabled = busy || !targetReady || !preparedRows.length || Boolean(journal);
  $('reconcile').disabled = busy || !targetReady || !journal?.rows.some(row => ['SAVE_INTENT', 'SAVE_UNCONFIRMED'].includes(row.status));
  $('download').disabled = !journal;
  $('stop').disabled = !busy || journal?.state !== 'RUNNING' || stopRequested;
  $('connect').disabled = busy;
  $('tabs').disabled = busy || $('tabs').options.length < 2;
  $('see-tab').disabled = busy || !$('tabs').value;
  $('tenant').disabled = busy;
  $('verified-tenant').disabled = busy;
}

async function persist(row) {
  if (row) {
    const previous = journal.rows.findIndex(item => item.sourceIndex === row.sourceIndex);
    if (previous >= 0) journal.rows[previous] = row;
    else journal.rows.push(row);
  }
  await chrome.storage.local.set({[receiptKey]: journal});
  showRows();
}

async function lookupTab() {
  const tab = await chrome.tabs.get(Number($('tabs').value));
  check(exactPage(tab.url), 'Open the selected SmartRecruiters Question Library again.');
  return tab;
}

async function attach(scopes) {
  const tab = await lookupTab();
  const [injection] = await chrome.scripting.executeScript({
    target: {tabId: tab.id, frameIds: [0]}, files: ['contract.js', 'admin.js']
  });
  check(injection?.documentId, 'Could not bind the reviewed tab to its current document.');
  const target = {tabId: tab.id, documentIds: [injection.documentId]};
  async function execute(command, row = null) {
    const [result] = await chrome.scripting.executeScript({target,
      func: (name, value) => SRQuestionPage.run(name, value), args: [command, row]});
    check(result?.documentId === injection.documentId && result.result?.status,
      'The selected SmartRecruiters document changed or could not finish the action.');
    return result.result;
  }
  await execute('inspect', scopes);
  return {tab, execute};
}

async function exclusive(work) {
  if (busy) return;
  busy = true;
  enableControls();
  try {
    await navigator.locks.request('sr-question-writer', {ifAvailable: true}, async lock => {
      check(lock, 'Another Question Writer review is active.');
      await work();
    });
  } catch (error) {
    notice(error.message);
  } finally {
    busy = false;
    showRows();
  }
}

async function run() {
  check($('verified-tenant').checked && $('tenant').value.trim(), 'Confirm the destination tenant before creating.');
  const data = await chrome.storage.local.get(null);
  check(!data[receiptKey], 'This review already has an execution record.');
  check(await digest(preparedRows) === offer.fingerprint, 'The selected questions changed since review.');
  check(!Object.entries(data).some(([key, batch]) => key.startsWith('receipts:') &&
    batch?.rows?.some(row => ['SAVE_INTENT', 'SAVE_UNCONFIRMED'].includes(row.status))),
    'An earlier save still needs reconciliation. Open that review and check the saved question before starting a new one.');
  const {tab, execute} = await attach([...new Set(preparedRows.map(row => row.scope))]);
  stopRequested = false;
  journal = {id, origin: offer.origin, workbook: offer.filename, targetTenant: $('tenant').value.trim(), tabId: tab.id,
    fingerprint: offer.fingerprint, state: 'RUNNING', startedAt: Date.now(), plannedRows: preparedRows, rows: []};
  await persist();
  for (const row of preparedRows) {
    if (stopRequested) {
      journal.state = 'STOPPED';
      await persist();
      notice('Stopped before the next question. Start a new review for remaining rows.');
      return;
    }
    let saveIntent = false;
    const result = {sourceIndex: row.sourceIndex, scope: row.scope, title: row.title, question: row.question,
      sourceSheet: row.sourceSheet, sourceRow: row.sourceRow};
    try {
      notice('Checking ' + row.title + '…');
      const draft = await execute('draft', row);
      if (draft.status === 'EXISTING_TITLE') {
        await persist({...result, ...draft});
        continue;
      }
      check(draft.status === 'DRAFT_VERIFIED', 'The draft was not verified.');
      await persist({...result, status: 'SAVE_INTENT', at: Date.now()});
      saveIntent = true;
      notice('Saving and reading back ' + row.title + '…');
      const saved = await execute('save', row);
      await persist({...result, ...saved, at: Date.now()});
    } catch (error) {
      journal.state = 'PAUSED';
      await persist({...result, status: saveIntent ? 'SAVE_UNCONFIRMED' : 'STOPPED_BEFORE_SAVE', detail: error.message});
      const recovery = saveIntent ? 'Check the unconfirmed save before attempting another write.' :
        'Inspect and close any incomplete draft in SmartRecruiters before opening a new review.';
      notice('Stopped at ' + row.title + '. ' + recovery);
      return;
    }
  }
  journal.state = 'COMPLETE';
  await persist();
  notice('Question creation finished. Download the report for saved and skipped records.');
}

async function reconcile() {
  journal = (await chrome.storage.local.get(receiptKey))[receiptKey];
  check(journal && $('tenant').value.trim() === journal.targetTenant && $('verified-tenant').checked,
    'Confirm the same tenant to check the unconfirmed save.');
  const pending = journal.rows.find(row => ['SAVE_INTENT', 'SAVE_UNCONFIRMED'].includes(row.status));
  check(pending, 'There is no unconfirmed save.');
  const row = journal.plannedRows.find(item => item.sourceIndex === pending.sourceIndex);
  const {execute} = await attach([row.scope]);
  const observed = await execute('reconcile', row);
  journal.state = 'RECONCILED';
  await persist({...pending, ...observed, at: Date.now()});
  notice('The title and preview are present. Start a new review for remaining rows. Existing titles are skipped.');
}

$('connect').addEventListener('click', async () => {
  try {
    check(await chrome.permissions.request({origins: [host]}), 'SmartRecruiters tab access was declined.');
    const tabs = (await chrome.tabs.query({url: host})).filter(tab => exactPage(tab.url));
    $('tabs').replaceChildren(new Option('Choose a Question Library tab', ''),
      ...tabs.map(tab => new Option((tab.title || 'Question Library') + ' · tab ' + tab.id, tab.id)));
    if (tabs.length === 1) $('tabs').value = String(tabs[0].id);
    $('verified-tenant').checked = false;
    notice(tabs.length ? 'Review the selected SmartRecruiters tab and confirm the tenant.' :
      'Open the signed-in SmartRecruiters Question Library and try again.');
  } catch (error) {
    notice(error.message);
  } finally {
    enableControls();
  }
});

$('see-tab').addEventListener('click', async () => {
  try {
    const tab = await lookupTab();
    await chrome.windows.update(tab.windowId, {focused: true});
    await chrome.tabs.update(tab.id, {active: true});
  } catch (error) {
    notice(error.message);
  }
});
$('tabs').addEventListener('change', () => {$('verified-tenant').checked = false; enableControls();});
$('tenant').addEventListener('input', () => {$('verified-tenant').checked = false; enableControls();});
$('verified-tenant').addEventListener('change', enableControls);
$('previous').addEventListener('click', () => {page--;showRows();});
$('next').addEventListener('click', () => {page++;showRows();});
$('approve').addEventListener('click', () => exclusive(run));
$('stop').addEventListener('click', () => {
  stopRequested = true;
  enableControls();
  notice('Stopping after the current question.');
});
$('reconcile').addEventListener('click', () => exclusive(reconcile));
$('download').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(journal, null, 2)], {type: 'application/json'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'sr-question-write-report.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

(async () => {
  if (!/^[0-9a-f-]{36}$/.test(id || '')) return;
  offer = (await chrome.storage.session.get(stageKey))[stageKey];
  journal = (await chrome.storage.local.get(receiptKey))[receiptKey];
  if (!offer && !journal) return;
  preparedRows = journal?.plannedRows || offer.rows;
  $('destination').hidden = false;
  $('plan').hidden = false;
  $('file').textContent = offer?.filename || journal.workbook;
  const library = preparedRows.filter(row => row.scope === 'library').length;
  $('scope-counts').textContent = library + ' screening · ' + (preparedRows.length - library) + ' job-specific' +
    (offer ? ' · ' + (offer.workbookExclusions + offer.exclusions.length) + ' excluded' : '');
  for (const item of offer?.exclusions || []) {
    const li = document.createElement('li');
    li.textContent = item.title + ' · ' + item.reason;
    $('exclusions').append(li);
  }
  if (journal) $('tenant').value = journal.targetTenant;
  showRows();
})().catch(error => notice(error.message));
