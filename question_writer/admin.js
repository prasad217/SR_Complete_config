'use strict';

// Uses the controls observed by the screening and job-specific PAD engines.
globalThis.SRQuestionPage = (() => {
  const {check, exactPage, titleKey} = QuestionWriter;
  const sleep = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
  let draft;
  const previewKey = text => text.normalize('NFC').trim().replace(/\s+/g, ' ');

  function deep(root, selector) {
    const found = new Set();
    function walk(node) {
      if (node.matches?.(selector)) found.add(node);
      node.querySelectorAll(selector).forEach(element => found.add(element));
      if (node.shadowRoot) walk(node.shadowRoot);
      node.querySelectorAll('*').forEach(element => {
        if (element.shadowRoot) walk(element.shadowRoot);
      });
    }
    walk(root);
    return [...found].filter(element => element.isConnected);
  }

  function visible(element) {
    if (!element?.getClientRects().length) return false;
    for (let current = element; current;
      current = current.assignedSlot || current.parentElement || current.getRootNode().host) {
      const style = getComputedStyle(current);
      if (current.hidden || style.display === 'none' || ['hidden', 'collapse'].includes(style.visibility)) return false;
    }
    return true;
  }

  function guard() {
    check(exactPage(location.href), 'Open the SmartRecruiters Question Library in the approved tab.');
    check(!/access denied|session expired|captcha|unusual activity|too many requests|temporarily restricted/i.test(document.body.innerText || ''),
      'SmartRecruiters access is restricted or the session expired.');
    check(!deep(document, 'input[type="password"]').some(visible), 'Sign into SmartRecruiters first.');
  }

  function one(elements, label) {
    check(elements.length === 1, label + ' must be unique. Found ' + elements.length + '.');
    return elements[0];
  }

  function exact(root, id) {
    return one(deep(root, '[data-test="' + id + '"]'), id);
  }

  function click(host) {
    guard();
    const target = host.shadowRoot?.querySelector('button') || host;
    check(visible(target) && !host.disabled && !target.disabled &&
      host.getAttribute('aria-disabled') !== 'true' && target.getAttribute('aria-disabled') !== 'true', 'A required control is disabled.');
    target.click();
  }

  function editors() {
    return deep(document, '[data-test="sq-question-editor-dialog"]').filter(element => element.open === true || visible(element));
  }

  async function until(read, message, milliseconds = 12000) {
    const deadline = Date.now() + milliseconds;
    while (Date.now() < deadline) {
      guard();
      const value = read();
      if (value) return value;
      await sleep(100);
    }
    throw new Error(message);
  }

  async function stable(read, message) {
    let previous = '';
    let since = 0;
    return until(() => {
      const value = read();
      if (!value) {
        previous = '';
        return null;
      }
      const current = JSON.stringify(value);
      if (current !== previous) {
        previous = current;
        since = Date.now();
        return null;
      }
      return Date.now() - since >= 450 ? value : null;
    }, message);
  }

  function section(scope) {
    if (scope === 'job_specific') return exact(document, 'screeningQuestions-library-jssqAccordion');
    return one(deep(document, 'spl-accordion').filter(accordion =>
      deep(accordion, '[data-test="spl-accordion-toggle"]').some(toggle =>
        visible(toggle) && /question set and community question set questions/i.test(
          (toggle.innerText || toggle.textContent || '') + ' ' + (toggle.getAttribute('aria-label') || '')))),
    'Screening question accordion');
  }

  function searchBoxes(root, scope) {
    const selector = scope === 'library' ?
      'input[aria-label="Search default questions"],input[placeholder="Search questions..."]' :
      'input[aria-label="Search job-specific questions"]';
    return deep(root, selector).filter(visible);
  }

  async function expanded(scope) {
    const root = section(scope);
    if (!searchBoxes(root, scope).length) {
      const toggle = exact(root, 'spl-accordion-toggle');
      if (toggle.getAttribute('aria-expanded') !== 'true') click(toggle);
    }
    await until(() => searchBoxes(root, scope).length === 1, 'The question search could not be opened.');
    return root;
  }

  function setNative(input, value) {
    guard();
    check(input.isConnected && !input.disabled && !input.readOnly, 'A required input is unavailable.');
    const prototype = input.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, 'value').set.call(input, value);
    for (const type of ['input', 'change']) input.dispatchEvent(new Event(type, {bubbles: true, composed: true}));
  }

  function previewText(cell) {
    const texts = new Set(deep(cell, '[role="tooltip"]').map(node => previewKey(node.textContent || '')).filter(Boolean));
    return texts.size === 1 ? [...texts][0] : null;
  }

  function displayedPage(root, input, value, page) {
    check(input.value === value, 'The library search changed during verification.');
    if (deep(root, '[aria-busy="true"]').some(visible)) return null;
    const tables = deep(root, '[data-test="sq-questions-list"]').filter(visible);
    const pagers = deep(root, 'spl-pagination').filter(visible);
    const names = tables.flatMap(table => [...table.children].filter(element => (element.slot || '').startsWith('td_name_')));
    if (!names.length && deep(root, '*').some(node => visible(node) && (node.textContent || '').trim() === 'No questions found')) {
      return pagers.length <= 1 && pagers.every(pager => pager.totalItems == null || Number(pager.totalItems) === 0) ?
        {total: 0, size: 1, records: []} : null;
    }
    if (tables.length !== 1 || pagers.length !== 1 || Number(pagers[0].page) !== page) return null;
    const total = Number(pagers[0].totalItems);
    const size = Number(pagers[0].pageSize);
    if (!Number.isInteger(total) || total < 1 || !Number.isInteger(size) || size < 1 ||
      names.length !== Math.min(size, total - (page - 1) * size)) return null;
    const records = names.map(cell => {
      const id = cell.slot.slice('td_name_'.length);
      const title = (exact(cell, 'sq-question-item-name').textContent || '').trim();
      check(id && title, 'The library returned an incomplete record.');
      const previews = [...tables[0].children].filter(element => element.slot === 'td_preview_' + id);
      return {id, title, preview: previews.length === 1 ? previewText(previews[0]) : null};
    });
    return {total, size, records};
  }

  async function index(scope) {
    guard();
    check(editors().length === 0, 'Close the open editor before checking the library.');
    const root = await expanded(scope);
    const input = one(searchBoxes(root, scope), 'Question search');
    if (input.value) {
      setNative(input, '');
      await sleep(1200);
    }
    for (;;) {
      const pagers = deep(root, 'spl-pagination').filter(visible);
      if (pagers.length !== 1 || !(Number(pagers[0].page) > 1)) break;
      const before = Number(pagers[0].page);
      click(exact(pagers[0], 'pagination-prev'));
      await until(() => Number(one(deep(root, 'spl-pagination').filter(visible), 'Question pagination').page) === before - 1,
        'Could not return to the first question page.');
    }
    const first = await stable(() => displayedPage(root, input, '', 1), 'Could not verify the first question page.');
    const records = new Map();
    let current = first;
    for (let number = 1; number <= Math.ceil(first.total / first.size); number++) {
      if (number > 1) {
        click(exact(one(deep(root, 'spl-pagination').filter(visible), 'Question pagination'), 'pagination-next'));
        current = await stable(() => displayedPage(root, input, '', number), 'Could not verify question page ' + number + '.');
      }
      check(current.total === first.total && current.size === first.size, 'The library changed while it was indexed.');
      for (const record of current.records) {
        check(!records.has(record.id), 'The library repeated a page while it was indexed.');
        records.set(record.id, record);
      }
    }
    check(records.size === first.total, 'The library index is incomplete.');
    return [...records.values()];
  }

  function native(host) {
    return one(deep(host, 'input:not([type="hidden"]):not([type="radio"]):not([type="checkbox"]),textarea').filter(visible), 'Question input');
  }

  function editorFields(editor, row) {
    const field = id => {
      check(editors().length === 1 && editors()[0] === editor &&
        !/\bedit question\b/i.test(editor.innerText || '') &&
        (!editor.title || /^create new question$/i.test(editor.title)), 'The creation editor changed.');
      return exact(editor, id);
    };
    const title = 'sq-question-title';
    const text = 'sq-question-name';
    const type = 'sq-question-type';
    const addInput = 'sq-question-answer-input-new';
    const options = () => deep(field('sq-question-answers'), 'li[data-test^="sq-question-answer-"]')
      .filter(item => !deep(item, '[data-test="sq-question-answer-input-new"]').length)
      .map(item => one(deep(item, 'spl-input'), 'Answer value').value);
    const selection = () => one(deep(editor, 'spl-radio-group').filter(group =>
      group.label === 'Multiselect type' || group.name === 'select-type' || group.getAttribute('name') === 'select-type'), 'Selection type');
    const sameInput = (id, value) => field(id).value === value && native(field(id)).value === value;
    async function fill(id, value) {
      const host = field(id);
      check(!host.disabled && !host.value && !native(host).value, 'The new editor already contains a value.');
      setNative(native(host), value);
      await until(() => sameInput(id, value), 'The editor did not accept ' + id + '.', 4000);
    }

    async function choose(id, value) {
      const host = field(id);
      if (host.value === value) return;
      const combobox = deep(host, '[role="combobox"]').filter(visible);
      const button = one(combobox.length ? combobox : deep(host, 'button').filter(visible), 'Question dropdown');
      if (button.getAttribute('aria-expanded') !== 'true') click(button);
      const option = await until(() => {
        const choices = new Set(deep(host, 'spl-select-option'));
        const menu = button.getAttribute('aria-controls');
        if (menu) for (const popup of deep(document, '#' + CSS.escape(menu))) {
          for (const item of deep(popup, 'spl-select-option')) choices.add(item);
        }
        const matches = [...choices].filter(item => item.value === value && !item.disabled &&
          (visible(item) || deep(item, '[role="option"]').some(visible)));
        check(matches.length <= 1, 'The editor returned duplicate options for ' + value + '.');
        return matches[0];
      }, 'The editor does not offer ' + value + '.', 4000);
      const inner = deep(option, '[role="option"]').filter(visible);
      click(inner.length ? one(inner, 'Question dropdown option') : option);
      await until(() => field(id).value === value, 'The editor did not select ' + value + '.', 4000);
    }

    async function radio(group, value) {
      if (group.value === value) return;
      const item = one(deep(group, 'spl-radio').filter(element => element.value === value && visible(element)), 'Question radio option');
      const inputs = deep(item, 'input[type="radio"]');
      check(inputs.length <= 1 && !group.disabled && !item.disabled && !inputs[0]?.disabled, 'Question radio option is disabled.');
      (inputs[0] || item).click();
      await until(() => group.value === value, 'The editor did not select ' + value + '.', 4000);
    }

    function verify() {
      check(sameInput(title, row.title) && sameInput(text, row.question) && field(type).value === row.type, 'Question draft readback differed.');
      const diversity = deep(editor, '[data-test="sq-question-diversity"]').filter(visible);
      if (row.scope === 'library') {
        const host = one(diversity, 'Diversity control');
        check(!one(deep(host, 'input[type="checkbox"]'), 'Diversity input').checked && host.value !== true, 'Diversity is enabled.');
      } else check(!diversity.length, 'Unexpected Diversity control in the job-specific editor.');
      if (row.type === 'text') check(field('sq-question-size').value === row.inputSize, 'Input size readback differed.');
      if (row.type === 'currency') check(field('sq-question-currency').value === row.currency, 'Currency readback differed.');
      if (row.type === 'select') check(selection().value === row.selectionType &&
        JSON.stringify(options()) === JSON.stringify(row.answers) && sameInput(addInput, ''), 'Ordered answers or selection type differed.');
    }

    async function populate() {
      await choose(type, row.type);
      await fill(title, row.title);
      await fill(text, row.question);
      if (row.type === 'text') await radio(field('sq-question-size'), row.inputSize);
      if (row.type === 'currency') await choose('sq-question-currency', row.currency);
      if (row.type === 'select') {
        await radio(selection(), row.selectionType);
        check(!options().length, 'The new draft already has dropdown answers.');
        for (let position = 0; position < row.answers.length; position++) {
          await fill(addInput, row.answers[position]);
          click(field('sq-question-add-answer'));
          await until(() => options().length === position + 1 && sameInput(addInput, ''), 'The answer was not accepted.', 4000);
        }
      }
      verify();
    }

    return {populate, verify, save: () => click(field('sq-save-question'))};
  }

  async function run(command, input) {
    guard();
    if (command === 'inspect') {
      const scopes = Array.isArray(input) && input.length ? input : ['library','job_specific'];
      for (const scope of scopes) {
        check(['library','job_specific'].includes(scope), 'Unknown question library.');
        section(scope);
      }
      return {status: 'READY'};
    }
    const row = QuestionWriter.question(input);
    const matches = async () => (await index(row.scope)).filter(record => titleKey(record.title) === titleKey(row.title));
    if (command === 'draft') {
      const existing = await matches();
      if (existing.length) return {status: 'EXISTING_TITLE', recordId: existing.length === 1 ? existing[0].id : undefined,
        detail: existing.length === 1 ? 'An exact title already exists in this library.' : 'More than one exact title exists in this library.'};
      const root = section(row.scope);
      const id = row.scope === 'library' ? 'sq-create-question' : 'sq-create-jssq-question';
      click(exact(root, id));
      const editor = await until(() => editors().length === 1 && editors()[0], 'The create editor did not open.');
      const controls = editorFields(editor, row);
      await controls.populate();
      draft = {editor, fingerprint: await QuestionWriter.digest(row)};
      return {status: 'DRAFT_VERIFIED'};
    }
    if (command === 'save') {
      check(draft && draft.fingerprint === await QuestionWriter.digest(row), 'The verified draft no longer matches the approved row.');
      const controls = editorFields(draft.editor, row);
      controls.verify();
      draft = null;
      controls.save();
      await until(() => editors().length === 0, 'The editor stayed open after Save. Inspect the SmartRecruiters tab before retrying.');
    } else check(command === 'reconcile', 'Unknown question action.');
    const saved = await matches();
    check(saved.length === 1 && saved[0].title === row.title && saved[0].preview === previewKey(row.question), 'Could not confirm an exact saved title and question preview in the selected library.');
    return {status: command === 'save' ? 'CREATED_TEXT_VERIFIED' : 'PRESENT_TEXT_VERIFIED', recordId: saved[0].id,
      detail: 'The title and question preview were read back from the selected library.'};
  }

  return {run};
})();
