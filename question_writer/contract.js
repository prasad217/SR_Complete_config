'use strict';

globalThis.QuestionWriter = (() => {
  const libraryUrl = 'https://www.smartrecruiters.com/settings/screening-questions/library';
  const senderOrigins = new Set(['https://sr-complete-config.onrender.com',
    'http://127.0.0.1:8796', 'http://127.0.0.1:8797']);
  const types = new Set(['text', 'radio', 'select', 'info', 'checkbox', 'currency']);
  const titleKey = text => text.normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();

  function check(condition, message) {
    if (!condition) throw new Error(message);
  }

  function exactPage(url) {
    try {
      const current = new URL(url);
      return current.origin + current.pathname.replace(/\/$/, '') === libraryUrl &&
        !current.username && !current.password && !current.search && !current.hash;
    } catch (_) {
      return false;
    }
  }

  function question(row) {
    check(row && typeof row === 'object', 'Invalid workbook row.');
    const {scope, title, question: text, type, inputSize, selectionType, answers, currency,
      diversity, required, sourceIndex, sourceSheet, sourceRow} = row;
    check(['library', 'job_specific'].includes(scope), 'Unsupported question scope.');
    check(typeof title === 'string' && title.trim() === title && title.length && title.length <= 100 && !/[\r\n]/.test(title), 'Invalid title.');
    check(typeof text === 'string' && text.trim() === text && text.length && text.length <= 1440 && !/[<>;\r]/.test(text),
      'Question text contains characters or exceeds lengths unsupported by the tested editor.');
    check(types.has(type), 'Unsupported question type.');
    check(required === false && diversity === false, 'Required and Diversity settings need manual review in SmartRecruiters.');
    check(type === 'text' ? ['small', 'large'].includes(inputSize) : inputSize === '', 'Invalid input size.');
    check(type === 'currency' ? typeof currency === 'string' && /^[A-Z]{3}$/.test(currency) : currency === '', 'Invalid currency.');
    check(Array.isArray(answers), 'Invalid answer list.');
    if (type === 'select') {
      check(['single', 'multiple'].includes(selectionType) &&
        answers.length >= 2 && answers.every(value => typeof value === 'string' && value.trim() === value &&
          value.length && value.length <= 300 && !/[\r\n]/.test(value)) &&
        new Set(answers.map(titleKey)).size === answers.length, 'Invalid dropdown settings.');
    } else {
      check(selectionType === '' && answers.length === 0, 'Unexpected dropdown settings.');
    }
    check(Number.isSafeInteger(sourceIndex) && sourceIndex >= 0 && Number.isSafeInteger(sourceRow) && sourceRow > 0 &&
      typeof sourceSheet === 'string' && sourceSheet.length <= 100, 'Invalid source row.');
    return {scope, title, question: text, type, inputSize, selectionType, answers: [...answers], currency,
      diversity, required, sourceIndex, sourceSheet, sourceRow};
  }

  function plan(items) {
    check(Array.isArray(items) && items.length > 0, 'Upload a workbook and validate at least one question.');
    const rows = [];
    const exclusions = [];
    const titles = new Map();
    const indexes = new Set();
    for (const item of items) {
      try {
        const row = question(item);
        check(!indexes.has(row.sourceIndex), 'Duplicate source row.');
        const key = row.scope + '\0' + titleKey(row.title);
        if (!titles.has(key)) titles.set(key, []);
        titles.get(key).push(row);
        indexes.add(row.sourceIndex);
      } catch (error) {
        exclusions.push({title: String(item?.title || '').slice(0, 100), sourceIndex: item?.sourceIndex, reason: error.message});
      }
    }
    for (const group of titles.values()) {
      if (group.length === 1) rows.push(group[0]);
      else for (const row of group) exclusions.push({title: row.title, sourceIndex: row.sourceIndex, reason: 'Duplicate title in this scope.'});
    }
    rows.sort((first, second) => first.sourceIndex - second.sourceIndex);
    return {rows, exclusions};
  }

  async function digest(value) {
    const bytes = new TextEncoder().encode(JSON.stringify(value));
    const hash = await crypto.subtle.digest('SHA-256', bytes);
    return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
  }

  return {libraryUrl, senderOrigins, exactPage, titleKey, question, plan, check, digest};
})();
