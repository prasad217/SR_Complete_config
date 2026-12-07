'use strict';
importScripts('contract.js');

chrome.runtime.onMessageExternal.addListener((request, sender, respond) => {
  if (!QuestionWriter.senderOrigins.has(sender.origin)) return false;
  (async () => {
    if (request?.type === 'STATUS') {
      QuestionWriter.check(/^[0-9a-f-]{36}$/.test(request.id), 'Invalid review.');
      const key = 'receipts:' + request.id;
      const result = (await chrome.storage.local.get(key))[key];
      QuestionWriter.check(result?.origin === sender.origin, 'The review has no recorded execution yet.');
      return {ok: true, state: result.state, rows: result.rows.map(({sourceIndex, status, recordId, detail}) =>
        ({sourceIndex, status, recordId, detail}))};
    }
    QuestionWriter.check(request?.type === 'REVIEW', 'Unknown request.');
    const data = QuestionWriter.plan(request.rows);
    const id = crypto.randomUUID();
    const staged = {...data, id, origin: sender.origin, filename: String(request.filename ?? 'Workbook').slice(0, 255),
      workbookExclusions: Number.isSafeInteger(request.excluded) && request.excluded >= 0 ? request.excluded : 0,
      fingerprint: await QuestionWriter.digest(data.rows)};
    await chrome.storage.session.set({['review:' + id]: staged});
    await chrome.storage.local.set({lastReview: id});
    await chrome.tabs.create({url: chrome.runtime.getURL('review.html?id=' + id)});
    return {ok: true, id, eligible: data.rows.length, excluded: staged.workbookExclusions + data.exclusions.length};
  })().then(respond, error => respond({ok: false, error: error.message}));
  return true;
});

chrome.action.onClicked.addListener(async () => {
  const {lastReview} = await chrome.storage.local.get('lastReview');
  await chrome.tabs.create({url: chrome.runtime.getURL('review.html' + (lastReview ? '?id=' + lastReview : ''))});
});
