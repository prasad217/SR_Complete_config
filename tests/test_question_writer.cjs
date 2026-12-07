'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {webcrypto, createHash} = require('node:crypto');
const {TextEncoder} = require('node:util');
const {JSDOM} = require('jsdom');
const root = path.join(__dirname, '..', 'question_writer');
const source = name => fs.readFileSync(path.join(root, name), 'utf8');
const manifest = JSON.parse(source('manifest.json'));
const id = createHash('sha256').update(Buffer.from(manifest.key, 'base64')).digest('hex').slice(0, 32)
  .split('').map(nibble => String.fromCharCode(97 + parseInt(nibble, 16))).join('');
assert(fs.readFileSync(path.join(root, '..', 'web', 'app.js'), 'utf8').includes(id));

function fixture({readback = true} = {}) {
  const dom = new JSDOM('<body></body>', {url: 'https://www.smartrecruiters.com/settings/screening-questions/library', runScripts: 'outside-only'});
  const window = dom.window;
  const document = window.document;
  const records = {library: [], job_specific: []};
  let saveClicks = 0;
  window.TextEncoder = TextEncoder;
  Object.defineProperty(window.crypto, 'subtle', {value: webcrypto.subtle});
  window.HTMLElement.prototype.getClientRects = function(){
    return this.isConnected && !this.closest('[hidden]') ? [{}] : [];
  };
  const make = (tag, parent = null, id = null) => {
    const node = document.createElement(tag);
    if (id) node.setAttribute('data-test', id);
    if (parent) parent.append(node);
    return node;
  };
  function dropdown(editor, id, values, selected) {
    const host = make('spl-select', editor, id);
    host.value = selected;
    const button = make('button', host);
    button.setAttribute('role', 'combobox');
    button.setAttribute('aria-expanded', 'false');
    button.onclick = () => button.setAttribute('aria-expanded', 'true');
    for (const value of values) {
      const option = make('spl-select-option', host);
      option.value = value;
      const button = make('button', option);
      button.setAttribute('role', 'option');
      button.onclick = () => {host.value = value;};
    }
    return host;
  }
  function input(parent, id) {
    const host = make('spl-input', parent, id);
    const native = make('input', host);
    host.value = '';
    native.addEventListener('input', () => {host.value = native.value;});
    return {host, native};
  }
  function group(editor, id, values, selected) {
    const host = make('spl-radio-group', editor, id);
    host.value = selected;
    for (const value of values) {
      const option = make('spl-radio', host);
      option.value = value;
      const radio = make('input', option);
      radio.type = 'radio';
      radio.onclick = () => {host.value = value;};
    }
    return host;
  }
  for (const scope of Object.keys(records)) {
    const library = scope === 'library';
    const section = make('spl-accordion', document.body, library ? null : 'screeningQuestions-library-jssqAccordion');
    const heading = make('button', section, 'spl-accordion-toggle');
    heading.textContent = library ? 'Question set and Community question set questions' : 'Job-specific questions';
    heading.setAttribute('aria-expanded', 'true');
    const search = make('input', section);
    search.setAttribute('aria-label', library ? 'Search default questions' : 'Search job-specific questions');
    const create = make('button', section, library ? 'sq-create-question' : 'sq-create-jssq-question');
    const table = make('div', section, 'sq-questions-list');
    const pager = make('spl-pagination', section);
    pager.page = 1;
    pager.pageSize = 2;
    const previous = make('button', pager, 'pagination-prev');
    const next = make('button', pager, 'pagination-next');
    const empty = make('p', section);
    empty.textContent = 'No questions found';
    function render() {
      const all = records[scope].filter(record => record.title.toLowerCase().includes(search.value.toLowerCase()));
      pager.totalItems = all.length;
      empty.hidden = all.length !== 0;
      pager.hidden = all.length === 0;
      previous.disabled = pager.page === 1;
      next.disabled = pager.page * pager.pageSize >= pager.totalItems;
      table.replaceChildren();
      for (const record of all.slice((pager.page-1)*pager.pageSize,pager.page*pager.pageSize)) {
        const name = make('div', table);
        name.slot = 'td_name_' + record.id;
        make('span', name, 'sq-question-item-name').textContent = record.title;
        const preview = make('div', table);
        preview.slot = 'td_preview_' + record.id;
        const tooltip = make('span', preview);
        tooltip.setAttribute('role', 'tooltip');
        tooltip.textContent = record.text;
      }
    }
    previous.onclick = () => {pager.page--;render();};
    next.onclick = () => {pager.page++;render();};
    search.oninput = () => {pager.page=1;render();};
    create.onclick = () => {
      const editor = make('spl-slideout', document.body, 'sq-question-editor-dialog');
      editor.title = 'Create new question';
      editor.open = true;
      const title = input(editor, 'sq-question-title');
      const question = input(editor, 'sq-question-name');
      const type = dropdown(editor, 'sq-question-type', ['text','radio','select','currency','checkbox','info'], 'text');
      const size = group(editor,'sq-question-size',['small','large'],'small');
      const currency = dropdown(editor,'sq-question-currency',['INR','USD'],'USD');
      const selection = group(editor,null,['single','multiple'],'single');
      selection.name = 'select-type';
      const options = make('ul', editor, 'sq-question-answers');
      const newAnswer = input(editor, 'sq-question-answer-input-new');
      const answers = [];
      const add = make('button', editor, 'sq-question-add-answer');
      add.onclick = () => {
        answers.push(newAnswer.host.value);
        const li = make('li', options, 'sq-question-answer-' + answers.length);
        input(li).host.value = newAnswer.host.value;
        newAnswer.native.value = '';
        newAnswer.host.value = '';
      };
      if (library) {
        const diversity = make('spl-checkbox', editor, 'sq-question-diversity');
        make('input', diversity).type = 'checkbox';
      }
      const save = make('button', editor, 'sq-save-question');
      save.onclick = () => {
        saveClicks++;
        if (readback) records[scope].push({id: scope + '-' + saveClicks, title:title.host.value, text:question.host.value,
          type:type.value, size:size.value, selection:selection.value, currency:currency.value, answers:[...answers]});
        editor.remove();
        render();
      };
    };
    render();
  }
  window.eval(source('contract.js'));
  window.eval(source('admin.js'));
  return {dom, run:window.SRQuestionPage.run, validate:window.QuestionWriter.plan, records, clicks:()=>saveClicks};
}

const rows = [
  ['library','SR_TEST_1207_SQ_TEXT','What is your current job title?','text','small','','',[]],
  ['library','SR_TEST_1207_SQ_YESNO','Are you available to start within 30 days?','radio','','','',[]],
  ['library','SR_TEST_1207_SQ_SINGLE','Which SAP module is your primary specialization?','select','','single','',['Recruiting','Onboarding','Employee Central']],
  ['job_specific','SR_TEST_1207_JSQ_MULTI','Which SAP modules have you worked with?','select','','multiple','',['Recruiting','Onboarding','Employee Central']],
  ['job_specific','SR_TEST_1207_JSQ_CURRENCY','What is your expected annual salary?','currency','','','INR',[]],
  ['job_specific','SR_TEST_1207_JSQ_CHECK','I confirm that I have reviewed the job responsibilities.','checkbox','','','',[]],
].map(([scope,title,question,type,inputSize,selectionType,currency,answers], sourceIndex) =>
  ({scope,title,question,type,inputSize,selectionType,currency,answers,sourceIndex,sourceRow:sourceIndex+2,
    sourceSheet:scope==='library'?'Screening Questions':'Job Specific Questions',diversity:false,required:false}));

(async () => {
  const fake = fixture();
  try {
    assert.equal((await fake.run('inspect')).status,'READY');
    assert.equal(fake.validate(rows).rows.length,6);
    assert.equal(fake.validate([{...rows[0],required:true}]).exclusions.length,1);
    assert.equal(fake.validate([rows[0],{...rows[0],sourceIndex:99}]).rows.length,0);
    await assert.rejects(fake.run('save', rows[0]), /verified draft/);
    for (const row of rows) {
      assert.equal((await fake.run('draft', row)).status,'DRAFT_VERIFIED');
      if (row.sourceIndex === 0) {
        assert.equal(fake.clicks(),0);
        await assert.rejects(fake.run('save',{...row,question:'Changed questions are rejected'}), /verified draft/);
      }
      const result = await fake.run('save', row);
      assert.equal(result.status,'CREATED_TEXT_VERIFIED');
      assert.match(result.recordId,new RegExp('^'+row.scope+'-'));
    }
    assert.equal(fake.clicks(),6);
    assert.equal(fake.records.library.length,3);
    assert.equal(fake.records.job_specific.length,3);
    assert.equal(fake.records.library[0].size,'small');
    assert.equal(fake.records.library[2].selection,'single');
    assert.equal(fake.records.job_specific[0].selection,'multiple');
    assert.deepEqual(fake.records.job_specific[0].answers,['Recruiting','Onboarding','Employee Central']);
    assert.equal(fake.records.job_specific[1].currency,'INR');
    assert.equal((await fake.run('draft', rows[0])).status,'EXISTING_TITLE');
    assert.equal((await fake.run('reconcile',rows[5])).status,'PRESENT_TEXT_VERIFIED');
    assert.equal(fake.clicks(),6);
  } finally {
    fake.dom.window.close();
  }
  const missing = fixture({readback:false});
  try {
    assert.equal((await missing.run('draft',rows[2])).status,'DRAFT_VERIFIED');
    await assert.rejects(missing.run('save',rows[2]),/Could not confirm/);
    await assert.rejects(missing.run('save',rows[2]),/verified draft/);
    assert.equal(missing.clicks(),1);
  } finally {
    missing.dom.window.close();
  }
  console.log('All six question fixtures saved and read back. Approval, changed draft, duplicate and uncertain save checks passed.');
})().catch(error => {console.error(error);process.exitCode=1;});
