import csv
import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import zipfile

from catalog import Problem
from question_batches import APPROVAL, AdapterError, LEASE_SECONDS, MockAdapter, QuestionBatches
from question_capabilities import registry
from question_chat import answer
from question_import import fingerprint, preview, revise
from question_reports import export, literal_xlsx
from server import Server
from test_question_import import HEAD, payload, xlsx

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = 'SR_Implementation_Workbook_'
QHEADER = HEAD + ['Scope','Question ID','Currency','Decision']

def template(suffix):
    file = ROOT/'templates'/(TEMPLATE+suffix+'.xlsx')
    return payload(file.read_bytes(), 'both', file.name)

def row(title, kind='Yes/No', values='', size='', diversity='', category='Custom', scope='library',
        identifier='', currency='', decision='', text='Synthetic question?'):
    return [title,text,kind,values,size,diversity,category,scope,identifier,currency,decision]

def worksheet(rows, answer_rows=()):
    sheets=[('Questions',[QHEADER,*rows])]
    if answer_rows:
        sheets.append(('External Choices',[['Question ID','Question Name','Answer Value','Answer Order','Scope'],*answer_rows]))
    return payload(xlsx(sheets), 'both')

def synthetic(size):
    return worksheet([row('SYNTHETIC_'+str(index), scope='job_specific' if index%2 else 'library')
                      for index in range(size)])

class WorkbookTests(unittest.TestCase):
    def test_real_downloads_parse_and_valid_configurations_are_identical(self):
        results = {suffix:preview(template(suffix)) for suffix in ('Inline_Values','External_Values','Hybrid','Invalid')}
        self.assertEqual([results[k]['format'] for k in ('Inline_Values','External_Values','Hybrid')],
                         ['Inline values','External values','Hybrid'])
        for name in ('Inline_Values','External_Values','Hybrid'):
            self.assertEqual((results[name]['valid'],results[name]['skippedStandard']),(18,2))
        expected=[row['fingerprint'] for row in results['Inline_Values']['rows']]
        self.assertEqual([row['fingerprint'] for row in results['External_Values']['rows']],expected)
        self.assertEqual([row['fingerprint'] for row in results['Hybrid']['rows']],expected)
        self.assertEqual(len(results['Hybrid']['planningTables']),4)
        self.assertEqual(results['Invalid']['needsReview'],13)
        self.assertEqual(len(results['Invalid']['diagnostics']),2)
        variants={(r['question']['type'],r['question']['inputSize'] or r['question']['selectionType']) for r in results['Hybrid']['rows']}
        self.assertEqual(len(variants),8)

    def test_all_deterministic_delimiters_and_place_name(self):
        variants=[
            ('India\nGermany',['India','Germany']),
            ('India | Germany',['India','Germany']),
            ('India; Germany',['India','Germany']),
            ('1. India\n2. Germany',['India','Germany']),
            ('• India\n• Germany',['India','Germany']),
            ('["India","Germany"]',['India','Germany']),
            ('"Washington, D.C.","New York, NY",London',['Washington, D.C.','New York, NY','London']),
            ('Washington, D.C.\nAlbuquerque, NM',['Washington, D.C.','Albuquerque, NM']),
            ('Yes, No',['Yes','No']),
            ('RCM, ONB, PMGM',['RCM','ONB','PMGM']),
            ('Python, Java, SQL',['Python','Java','SQL']),
        ]
        result=preview(worksheet([row('Options '+str(i),'Single Select',value)
                                  for i,(value,_) in enumerate(variants)]))
        self.assertEqual(result['valid'],len(variants))
        self.assertEqual([r['question']['answers'] for r in result['rows']],[opts for _,opts in variants])
        result=preview(worksheet([row('Place','Single Select','Washington, D.C.'),
                                  row('Ambiguous','Single Select','Washington, D.C., Paris')]))
        self.assertEqual(result['rows'][0]['question']['answers'],['Washington, D.C.'])
        self.assertIn('AMBIGUOUS_ANSWERS',[d['code'] for d in result['rows'][1]['diagnostics']])

    def test_existing_column_aliases_order_context_and_unicode(self):
        raw = xlsx([('Alternative Setup',[
            ['Intro for question setup'],
            ['Screening Question','Field Type','Options','Screening Question Name','Scope','Decision','Question Category'],
            ['கேள்வி\r\nSecond line; third item.','Currency','INR','Rémunération','library','Informational','Custom'],
            ['Text example','Free Text','Large','Details','library','','Custom'],
            ['Experience','Yes/No','Yes, No','Experience','library','','Custom'],
        ])])
        result=preview(payload(raw,'both'))
        self.assertEqual(result['valid'],3)
        self.assertEqual(result['mappings'][0]['headerRow'],2)
        self.assertEqual(result['rows'][0]['question']['question'],'கேள்வி\nSecond line; third item.')
        self.assertEqual(result['rows'][0]['question']['currency'],'INR')
        self.assertEqual(result['rows'][0]['decision'],'Informational')
        self.assertEqual(result['rows'][1]['question']['inputSize'],'large')
        self.assertEqual(result['rows'][2]['question']['answers'],[])
        raw=xlsx([('Screening Questions',[['Question Name','Question Text','Question Type','Values (comma separated)','Question Category'],
                                        ['Skills','Select','Single Select','RCM, ONB, PMGM','Custom']])])
        self.assertEqual(preview(payload(raw))['rows'][0]['question']['answers'],['RCM','ONB','PMGM'])

    def test_answer_alias_can_be_used_inline_or_in_separate_table(self):
        columns=['Question Name','Question Text','Question Type','Question Category','Dropdown Value']
        raw=xlsx([('Screening Questions',[columns,['Inline','Pick an option','Single Select','Custom','A|B'],
                                          ['External','Pick an option','Single Select','Custom','']]),
                  ('Answers',[['Question Name','Answer Options','Answer Order'],
                              ['External','C',1],['External','D',2]])])
        result=preview(payload(raw))
        self.assertEqual(result['valid'],2)
        self.assertEqual(result['format'],'Hybrid')
        self.assertEqual([r['question']['answers'] for r in result['rows']],[['A','B'],['C','D']])

    def test_match_verified_id_scoped_title_filldown_and_source_order(self):
        result=preview(worksheet([
            row('Same','Single Select',scope='library',identifier='qa-01'),
            row('Same','Single Select',scope='job_specific',identifier='qa-02'),
        ],[
            ['qa-01','Other label','Second','2','library'],
            ['','','First','1',''],
            ['','same','Red','','job_specific'],
            ['','','Blue','',''],
        ]))
        self.assertEqual(result['valid'],2)
        self.assertEqual([r['question']['answers'] for r in result['rows']],[['First','Second'],['Red','Blue']])
        self.assertEqual(result['rows'][0]['answerProvenance']['external'][0]['inheritedFrom'],2)
        self.assertEqual(result['rows'][0]['answerProvenance']['external'][0]['matchedBy'],'id')
        self.assertEqual(result['rows'][1]['answerProvenance']['external'][1]['cell'],'C5')

    def test_group_boundaries_and_cross_scope_ambiguity_require_review(self):
        result=preview(worksheet([
            row('Same','Single Select',scope='library'),
            row('Same','Single Select',scope='job_specific'),
        ],[
            ['','same','Ambiguous','',''],
            ['','','','',''],
            ['','','Orphan after blank','',''],
        ]))
        self.assertEqual(result['needsReview'],2)
        self.assertEqual([r['code'] for r in result['diagnostics']],['EXTERNAL_AMBIGUOUS','EXTERNAL_ORPHAN'])

    def test_invalid_rows_stay_visible_and_skip_standard(self):
        result=preview(worksheet([
            row('Missing size','Text'),row('Invalid currency','Currency',currency='ZZZ'),
            row('Unknown','Invented'),row('Duplicate option','Single Select','A|a'),
            row('Diversity','Yes/No',scope='job_specific',diversity='Yes'),
            row('Standard','Yes/No',category='Standard'),
            row('Blank text',text=''),
            row('Bad order','Multi Select'),
        ],[['','Bad order','A',1,'library'],['','Bad order','B',1,'library']]))
        codes={d['code'] for r in result['rows'] for d in r['diagnostics']}
        self.assertTrue({'INPUT_SIZE_REQUIRED','CURRENCY_INVALID','TYPE_UNSUPPORTED','DUPLICATE_OPTION',
                         'DIVERSITY_UNSUPPORTED','QUESTION_TEXT_INVALID','EXTERNAL_ORDER_DUPLICATE'}<=codes)
        self.assertEqual(result['skippedStandard'],1)
        self.assertEqual(result['needsReview'],7)

    def test_correction_fingerprint_and_source_are_independent(self):
        original=preview(worksheet([row('Example','Single Select','A|C')],[
            ['','Example','A',1,'library'],['','Example','B',2,'library']]))
        corrected=revise(original,{'0':{'answers':'["A","B"]'}})
        self.assertEqual(corrected['valid'],1)
        self.assertEqual(corrected['rows'][0]['rawCells'],original['rows'][0]['rawCells'])
        self.assertEqual(corrected['rows'][0]['originalAnswerProvenance']['external'][1]['raw'],'B')
        self.assertNotEqual(corrected['rows'][0]['fingerprint'],original['rows'][0]['fingerprint'])

    def test_macro_member_ignored_hidden_sheet_report_and_hidden_rows_kept(self):
        supplied=xlsx([('Screening Questions',[HEAD,row('Retained')[:7]]),
                       ('Hidden',[HEAD,row('Ignored')[:7]])],hidden=['Hidden'])
        target=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(supplied)) as src,zipfile.ZipFile(target,'w') as dst:
            for name in src.namelist():
                content=src.read(name)
                if name=='xl/worksheets/sheet1.xml':
                    content=content.replace(b'<row r="2">',b'<row r="2" hidden="1">')
                dst.writestr(name,content)
            dst.writestr('xl/vbaProject.bin',b'not executable test fixture')
        result=preview(payload(target.getvalue(),name='synthetic.xlsm'))
        self.assertEqual(result['total'],1)
        self.assertEqual(result['hiddenSheets'],['Hidden'])
        self.assertEqual(result['rows'][0]['question']['title'],'Retained')

    def test_merged_answer_key_and_stable_scope_indexes(self):
        raw=xlsx([('Screening Questions',[HEAD,row('Same','Single Select')[:7]]),
                  ('Job Specific Questions',[HEAD,row('Other')[:7]]),
                  ('Answer Values',[['Question Name','Answer Value'],['Same','First'],['','Second']])])
        target=io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(raw)) as src,zipfile.ZipFile(target,'w') as dst:
            for name in src.namelist():
                content=src.read(name)
                if name=='xl/worksheets/sheet3.xml':
                    content=content.replace(b'</worksheet>',b'<mergeCells count="1"><mergeCell ref="A2:A3"/></mergeCells></worksheet>')
                dst.writestr(name,content)
        result=preview(payload(target.getvalue()))
        self.assertEqual(result['rows'][0]['question']['answers'],['First','Second'])
        self.assertEqual(preview(payload(target.getvalue(),'job_specific'))['rows'][0]['index'],1)

    def test_reports_write_literals_and_preserve_source(self):
        review=preview(worksheet([row('=HYPERLINK("x")',text='=1+2')]))
        filename,mime,data=export({'review':review},'corrected')
        with zipfile.ZipFile(io.BytesIO(data)) as book:
            self.assertNotIn(b'<f>',book.read('xl/worksheets/sheet1.xml'))
        again=preview(payload(data,'both',filename))
        self.assertEqual(again['rows'][0]['question']['question'],'=1+2')
        csv_data=export({'review':review},'complete')[2]
        record=list(csv.DictReader(io.StringIO(csv_data)))[0]
        self.assertTrue(record['Title'].startswith("'="))
        self.assertEqual(record['Excel row'],'2')

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/'questions.sqlite3'
        self.now=1000.0
        self.batches=QuestionBatches(self.path,clock=lambda:self.now)
        self.owner='a-private-workspace'

    def setup_batch(self, data=None, mode='AUTO', start=True):
        batch=self.batches.upload(self.owner,data or synthetic(3))['id']
        plan=self.batches.plan(self.owner,batch,mode,'both')['plan']
        self.batches.approve(self.owner,batch,plan['fingerprint'],APPROVAL)
        if start:self.batches.control(self.owner,batch,'start')
        return batch

    def snapshot(self, batch):
        return self.batches.snapshot(self.owner,batch,include_review=True,include_rows=True)

    def test_approved_scoped_plan_events_and_workspace_privacy(self):
        batch=self.setup_batch(worksheet([row('One'),row('Other',scope='job_specific'),row('Bad','Text'),
                                          row('Standard',category='Standard')]))
        self.now+=1
        result=self.batches.step(self.owner,batch)
        self.assertEqual(result['stage'],'COMPLETE')
        self.assertEqual(result['counts'],{'CREATED_FULLY_VERIFIED':2,'VALIDATION_FAILED':1,'STANDARD_NOT_CREATED':1})
        ledger=[event['event'] for event in reversed(result['events'])]
        self.assertLess(ledger.index('SAVE_INTENT'),ledger.index('API_REQUESTED'))
        self.assertLess(ledger.index('API_REQUESTED'),ledger.index('VERIFYING'))
        self.assertEqual(result['requests'],2)
        self.assertEqual(result['ratePerSecond'],2)
        with self.assertRaises(Problem):self.batches.snapshot('other',batch)
        self.assertEqual(self.batches.history('other')['batches'],[])

    def test_case_exact_titles_scopes_and_repeated_workbook(self):
        batch=self.setup_batch(worksheet([row('Shared title'),row('Shared title',scope='job_specific')]))
        self.batches.step(self.owner,batch)
        repeat=self.batches.upload(self.owner,worksheet([row('Shared title'),row('Shared title',scope='job_specific')]))['id']
        result=self.batches.plan(self.owner,repeat,'FULL','both')
        self.assertEqual(result['counts'],{'EXISTING_FULL_MATCH':2})
        self.assertEqual(result['plan']['create'],0)
        self.assertEqual(self.batches.history(self.owner)['batches'][0]['filename'],'fixture.xlsx')

    def test_existing_matches_never_overwritten(self):
        batch=self.setup_batch(worksheet([row('Same','Text',size='Small'),row('Text differs')]))
        self.batches.step(self.owner,batch)
        repeat=self.batches.upload(self.owner,worksheet([
            row('Same','Text',size='Large'),row('Text differs',text='Different text?')]))['id']
        result=self.batches.plan(self.owner,repeat,'FAST','both')
        self.assertEqual(result['counts'],{'EXISTING_TEXT_MATCH':1,'CONFLICT':1})
        self.assertEqual(result['plan']['create'],0)

    def test_duplicate_lookup_with_multiple_exact_records(self):
        batch=self.setup_batch(synthetic(1));self.batches.step(self.owner,batch)
        with self.batches.connect(write=True) as db:
            db.execute("INSERT INTO mock_library SELECT 'sim-second',owner,scope,title_key,config,NULL FROM mock_library")
        batch=self.batches.upload(self.owner,synthetic(1))['id']
        result=self.batches.plan(self.owner,batch,'FAST','both')
        self.assertEqual(result['plan']['classifications'],{'DUPLICATE_CONFLICT':1})

    def test_plan_approval_does_not_carry_over_after_correction(self):
        batch=self.setup_batch(synthetic(1),start=False)
        previous=self.snapshot(batch)['plan']['fingerprint']
        revised=self.batches.correct(self.owner,batch,{'0':{'title':'Revised test title'}})
        self.assertIsNone(revised['plan'])
        plan=self.batches.plan(self.owner,batch,'FAST','both')['plan']
        self.assertNotEqual(previous,plan['fingerprint'])
        with self.assertRaises(Problem):self.batches.approve(self.owner,batch,previous,APPROVAL)
        with self.assertRaises(Problem):self.batches.control(self.owner,batch,'start')

    def test_auth_permission_and_rate_failure_pause_then_safe_resume(self):
        for code,status in [('AUTHENTICATION_FAILED',401),('AUTHORIZATION_FAILED',403),('RATE_LIMITED',429)]:
            with self.subTest(status=status):
                data=worksheet([row('Failure '+str(status))])
                batch=self.setup_batch(data)
                adapter=self.batches.adapter
                class DefiniteReject(MockAdapter):
                    def create(self,*args,**kwargs):raise AdapterError(code,'Synthetic rejection',status,definite=True,pause=True)
                self.batches.adapter=DefiniteReject(self.batches)
                result=self.batches.step(self.owner,batch)
                self.assertEqual(result['stage'],'PAUSED')
                self.assertEqual(result['current']['diagnosis']['apiStatus'],status)
                self.batches.adapter=adapter
                self.batches.control(self.owner,batch,'resume')
                self.assertEqual(self.batches.step(self.owner,batch)['counts'],{'CREATED_FULLY_VERIFIED':1})
                self.assertEqual(self.snapshot(batch)['results'][0]['attempts'],2)

    def test_definite_row_rejection_continues_other_valid_rows(self):
        batch=self.setup_batch(synthetic(2))
        class RejectFirst(MockAdapter):
            def create(self, owner, scope, question, **kwargs):
                if question['title'].endswith('_0'):
                    raise AdapterError('API_REJECTED','Synthetic field validation rejection',422,definite=True)
                return super().create(owner,scope,question,**kwargs)
        self.batches.adapter=RejectFirst(self.batches)
        result=self.batches.step(self.owner,batch)
        self.assertEqual(result['counts'],{'API_REJECTED':1,'CREATED_FULLY_VERIFIED':1})
        self.assertEqual(answer('Explain the API rejection',batch=self.snapshot(batch))['rows'][0]['detail']['apiStatus'],422)

    def test_partial_pagination_blocks_approval(self):
        class Incomplete(MockAdapter):
            def page(self,owner,scope,cursor,limit=100):
                return {'items':[],'total':1,'next':None}
        self.batches.adapter=Incomplete(self.batches)
        batch=self.batches.upload(self.owner,synthetic(1))['id']
        plan=self.batches.plan(self.owner,batch,'FULL','both')['plan']
        self.assertEqual(plan['blocker']['code'],'LOOKUP_INCOMPLETE')
        with self.assertRaises(Problem):self.batches.approve(self.owner,batch,plan['fingerprint'],APPROVAL)

    def test_checkpoint_survives_crash_before_request_and_skips_without_retry(self):
        batch=self.setup_batch(synthetic(2))
        first=self.batches.claim(self.owner,batch)
        self.assertTrue(self.batches.start_intent(self.owner,first,'test-lease'))
        self.assertEqual(self.snapshot(batch)['current']['status'],'SAVE_INTENT')
        self.now+=LEASE_SECONDS+1
        self.batches=QuestionBatches(self.path,clock=lambda:self.now)
        self.assertEqual(self.snapshot(batch)['stage'],'PAUSED')
        self.assertEqual(self.batches.reconcile(self.owner,batch,0)['counts']['SAVE_UNCONFIRMED'],1)
        with self.assertRaises(Problem):self.batches.control(self.owner,batch,'resume')
        self.batches.skip_unconfirmed(self.owner,batch,0)
        self.batches.control(self.owner,batch,'resume')
        result=self.batches.step(self.owner,batch)
        self.assertEqual(result['counts'],{'SKIPPED_UNCONFIRMED':1,'CREATED_FULLY_VERIFIED':1})
        self.assertEqual(result['attempts'],1)

    def test_checkpoint_survives_crash_after_request_and_reconciles_existing(self):
        batch=self.setup_batch(synthetic(1))
        first=self.batches.claim(self.owner,batch)
        self.assertTrue(self.batches.start_intent(self.owner,first,'test-lease'))
        self.batches.transition(self.owner,first,'test-lease','API_REQUESTED')
        identifier=self.batches.adapter.create(self.owner,first['scope'],json.loads(first['config']),request_key='test-lease')
        self.now+=LEASE_SECONDS+1
        self.batches=QuestionBatches(self.path,clock=lambda:self.now)
        self.batches.reconcile(self.owner,batch,0)
        self.batches.control(self.owner,batch,'resume')
        self.batches.step(self.owner,batch)
        result=self.snapshot(batch)['results'][0]
        self.assertEqual((result['recordId'],result['attempts'],result['status']),(identifier,1,'CREATED_FULLY_VERIFIED'))

    def test_reconciliation_does_not_claim_another_batch_creation(self):
        first=self.setup_batch(synthetic(1))
        row_before=self.batches.claim(self.owner,first)
        self.batches.start_intent(self.owner,row_before,'first-request')
        second=self.setup_batch(synthetic(1))
        second_record=self.batches.step(self.owner,second)
        self.assertEqual(second_record['counts'],{'CREATED_FULLY_VERIFIED':1})
        self.now+=LEASE_SECONDS+1
        reconciled=self.batches.reconcile(self.owner,first,0)
        self.assertEqual(reconciled['counts'],{'SAVE_UNCONFIRMED':1})
        self.assertEqual(reconciled['attempts'],0)

    def test_timeout_missing_id_wrong_scope_and_readback_mismatch(self):
        class Fallible(MockAdapter):
            def create(self,owner,scope,question,**kwargs):
                on_disk=super().create(owner,scope,question,**kwargs)
                if fault=='TIMEOUT':raise TimeoutError()
                if fault=='NO_ID':return None
                return on_disk
            def get(self,*args):
                record=super().get(*args)
                if fault=='WRONG_SCOPE':record['scope']='job_specific'
                if fault=='READBACK':record['config']['question']='Different'
                return record
        normal=self.batches.adapter
        for fault in ('TIMEOUT','NO_ID','WRONG_SCOPE','READBACK'):
            with self.subTest(fault=fault):
                batch=self.setup_batch(worksheet([row('Synthetic '+fault)]))
                self.batches.adapter=Fallible(self.batches)
                failed=self.batches.step(self.owner,batch)
                self.assertEqual(failed['stage'],'PAUSED')
                self.assertEqual(failed['counts'],{'SAVE_UNCONFIRMED':1})
                self.batches.adapter=normal
                fixed=self.batches.reconcile(self.owner,batch,0)
                self.assertEqual(fixed['counts'],{'CREATED_FULLY_VERIFIED':1})
                self.assertEqual(fixed['attempts'],1)

    def test_pause_cancel_and_concurrent_claims(self):
        batch=self.setup_batch(synthetic(3))
        self.batches.control(self.owner,batch,'pause')
        self.assertEqual(self.batches.step(self.owner,batch)['attempts'],0)
        self.batches.control(self.owner,batch,'resume')
        row_before=self.batches.claim(self.owner,batch)
        self.assertTrue(self.batches.start_intent(self.owner,row_before,'first'))
        self.assertFalse(self.batches.start_intent(self.owner,row_before,'second'))
        self.batches.control(self.owner,batch,'cancel')
        self.assertEqual(self.snapshot(batch)['counts']['CANCELLED'],2)

    def test_chat_returns_workbook_specific_data_and_action(self):
        review=preview(template('External_Values'))
        self.assertIn('External values',answer('Which template format?',review)['text'])
        blocked=answer('UPLOAD THESE TO SYSTEM',review)
        self.assertEqual(blocked['code'],'QUESTION_LIBRARY_WRITE_API_UNVERIFIED')
        self.assertEqual(blocked['eligible'],18)
        self.assertNotIn('action',blocked)
        self.assertEqual(answer('Write only job-specific questions to SmartRecruiters',review)['eligible'],9)
        self.assertEqual(answer('Find answers on a separate sheet',review)['count'],4)
        self.assertEqual(answer('Create only Job-Specific Questions',review)['scope'],'job_specific')
        self.assertTrue(answer('Where did DEMO_SCREEN_SINGLE answers come from?',review)['rows'][0]['source']['external'])

    def test_synthetic_execution_batch_sizes(self):
        for size in (18,300,1262,2572,3000):
            with self.subTest(size=size):
                self.owner='scale-'+str(size)
                started=time.monotonic()
                batch=self.setup_batch(synthetic(size))
                while self.batches.step(self.owner,batch,limit=200)['stage']=='RUNNING':
                    pass
                result=self.snapshot(batch)
                self.assertEqual(result['counts'],{'CREATED_FULLY_VERIFIED':size})
                self.assertEqual(result['requests'],size)
                self.assertEqual(len({row['recordId'] for row in result['results']}),size)
                print(f'Offline scale: {size} rows verified in {time.monotonic()-started:.2f}s')

class IntegrationTests(unittest.TestCase):
    def test_session_cookie_recovers_same_history_after_http_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            database=Path(folder)/'test.sqlite3'
            def start():
                server=Server(('127.0.0.1',0),preview=True,read_only=True,question_db=database)
                worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
                def call(path, data=None, headers=None, *, body=True):
                    c=http.client.HTTPConnection('127.0.0.1',server.server_port)
                    c.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data),headers or {})
                    response=c.getresponse()
                    raw=response.read()
                    result=response.status,dict(response.getheaders()),json.loads(raw) if body else raw
                    c.close()
                    return result
                return server,worker,call
            server,worker,call=start()
            try:
                _,header,session=call('/api/session')
                cookie=header['Set-Cookie'].split(';')[0]
                headers={'Cookie':cookie,'X-SR-CSRF':session['csrf'],'Content-Type':'application/json'}
                self.assertTrue(session['questionSimulation'])
                code,_,record=call('/api/questions/batches',synthetic(1),headers)
                self.assertEqual(code,200)
                file_status,_,file_body=call('/api/questions/template/external',body=False)
                self.assertEqual((file_status,file_body[:2]),(200,b'PK'))
                status,_,blocked=call('/api/questions/create',{},headers)
                self.assertEqual((status,blocked['code']),(403,'QUESTION_LIBRARY_WRITE_API_UNVERIFIED'))
                self.assertEqual(call('/api/questions/chrome-writer.zip',headers=headers)[0],404)
                self.assertEqual(call('/api/questions/step',{'batch':record['id']},headers)[2]['stage'],'REVIEW')
            finally:
                server.shutdown();server.server_close();worker.join()
            server,worker,call=start()
            try:
                _,header,session=call('/api/session',headers={'Cookie':cookie})
                self.assertEqual(header['Set-Cookie'].split(';')[0],cookie)
                headers['X-SR-CSRF']=session['csrf']
                self.assertEqual(call('/api/questions/history',{},headers)[2]['batches'][0]['id'],record['id'])
                report=call('/api/questions/report?kind=corrected&batch='+record['id'],headers=headers,body=False)
                self.assertEqual(report[2][:2],b'PK')
            finally:
                server.shutdown();server.server_close();worker.join()

    def test_sanitized_observed_capabilities_have_no_live_adapter(self):
        report=registry()
        create=next(op for op in report['operations'] if op['method']=='POST')
        self.assertEqual(create['request'],['label','title','type','diversity'])
        self.assertEqual(create['response'],['id','canonicalQuestionId'])
        self.assertEqual(create['availability'],'UNVERIFIED_FOR_INTEGRATION')
        self.assertFalse(report['liveCreationEnabled'])
        self.assertIn('BLOCKED',{op['availability'] for op in report['operations']})
