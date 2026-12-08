"""Offline tests: no real tenant requests, credentials or model calls."""
import base64,copy,hashlib,hmac,http.client,io,json,sqlite3,tempfile,threading,time,unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs,urlsplit
from catalog import Catalog,Problem,deref,validate
from engine import Workspace,Vendor,Demo,patch_json,redact
from assistant import Assistant,LocalModel
from server import Server,inventory_csv
from event_service import Processor,signature_valid
C=Catalog();FIELD_CREATE='configuration:configuration.job-properties.create';FIELD_UPDATE='configuration:configuration.job-properties.update'
RULES=json.loads((Path(__file__).resolve().parents[1]/'automation_rules.demo.json').read_text())
SALARY={**RULES['salary'],'candidate_id':'demo-candidate-001','job_id':'demo-job-001'}
def confirm(w,p):return w.apply({'plan_id':p['id'],'confirmed':True,'confirmation':p['confirmation']})
def enrich(w):return w.enrich({'job_id':'demo-job-001','fields':{'function':'engineering'}})
class CatalogTests(unittest.TestCase):
    def test_counts(self):
        s=C.summary();self.assertEqual((s['total'],s['available'],s['reads'],s['changes'],s['reference']),(325,273,137,136,52));self.assertEqual(s['families'],31)
    def test_every_operation_in_one_feature(self):
        identities=[oid for feature in C.features.values() for oid in feature['operations']]
        self.assertEqual(len(identities),325);self.assertEqual(len(set(identities)),325);self.assertEqual(set(identities),set(C.operations))
    def test_requested_feature_boxes_present(self):
        self.assertTrue({'job_fields','candidates','access_groups','approvals','career_sites','users','offers','candidate_files','application_values'}<=set(C.features))
    def test_cards_methods_are_real(self):
        for card in C.cards():
            with self.subTest(feature=card['id']):
                ops=[o for o in C.operations.values() if o['feature']==card['id'] and o['executable']]
                self.assertEqual(set(card['methods']),{o['method'] for o in ops});self.assertEqual(card['available'],len(ops))
    def test_all_operation_metadata_serializes(self):
        for op in C.operations.values():
            with self.subTest(operation=op['id']):json.dumps(C.public(op,True),allow_nan=False)
    def test_every_spec_has_source(self):self.assertEqual(set(C.specs),set(C.sources))
    def test_every_ref_is_internal_and_resolves(self):
        def walk(n,s):
            if isinstance(n,dict):
                if '$ref' in n:self.assertTrue(n['$ref'].startswith('#/'));deref(n,s)
                for v in n.values():walk(v,s)
            elif isinstance(n,list):
                for v in n:walk(v,s)
        for spec in C.specs.values():walk(spec,spec)
    def test_inventory_has_all_operations(self):
        import csv
        lines=list(csv.reader(io.StringIO(inventory_csv(C))));self.assertEqual(len(lines),326);self.assertEqual({r[-1] for r in lines[1:]},set(C.operations))
    def test_offer_fields_only_get(self):self.assertEqual(next(f for f in C.cards() if f['id']=='offer_fields')['methods'],['GET'])
    def test_no_invented_job_query_filters(self):self.assertNotIn('propertyId',{p['name'] for p in C.get('jobs:jobs.all')['params']})
class SchemaTests(unittest.TestCase):
    def test_required_enum_range_ref(self):
        spec={'components':{'schemas':{'T':{'type':'object','required':['v'],'properties':{'v':{'type':'integer','minimum':1,'maximum':3}},'additionalProperties':False}}}}
        validate({'v':2},{'$ref':'#/components/schemas/T'},spec)
        for x in [{},{'v':0},{'v':True},{'v':2,'x':1}]:
            with self.subTest(value=x),self.assertRaises(Problem):validate(x,{'$ref':'#/components/schemas/T'},spec)
    def test_nullable(self):validate(None,{'type':'string','nullable':True},{})
    def test_datetime(self):
        validate('2026-12-03T01:02:03Z',{'type':'string','format':'date-time'},{})
        for text in ['wrong','2026-99-99T01:02:03Z','2026-12-03T01:02:03']:
            with self.subTest(text=text),self.assertRaises(Problem):validate(text,{'type':'string','format':'date-time'},{})
    def test_31_property_name_pattern(self):
        with self.assertRaises(Problem):validate({'wrong':'x'},{'type':'object','propertyNames':{'pattern':'^custom_field\\.'}},{'openapi':'3.1.0'})
    def test_composition(self):
        with self.assertRaises(Problem):validate({}, {'allOf':[{'type':'object','required':['name']}]},{})
        with self.assertRaises(Problem):validate(True,{'oneOf':[{'type':'string'},{'type':'integer'}]},{})
    def test_external_ref(self):
        with self.assertRaises(Problem):deref({'$ref':'https://evil.test/x'}, {})
class EngineTests(unittest.TestCase):
    def setUp(self):self.w=Workspace(C)
    def test_field_lookup_exact_and_related(self):
        r=self.w.field_search('job','Salary');self.assertEqual(len(r['exact_matches']),1);self.assertEqual(r['exact_matches'][0]['id'],'salary');self.assertEqual(r['related_matches'][0]['id'],'salary_range');self.assertTrue(r['complete'])
    def test_lookup_missing_and_access_denied(self):
        self.assertEqual(self.w.field_search('job','Missing')['matches'],[])
        self.w.client.request=lambda *a:(_ for _ in ()).throw(Problem('Access denied',403))
        with self.assertRaises(Problem):self.w.field_search('job','Salary')
    def test_lookup_pagination_not_false_absence(self):
        self.w.client.records['/configuration/job-properties']['totalFound']=100
        self.assertFalse(self.w.field_search('job','Missing')['complete'])
    def test_unknown_operation_and_params(self):
        for data in [{'operation_id':'invented'},{'operation_id':'jobs:jobs.all','query':{'invented':'x'}},{'operation_id':'jobs:jobs.all','url':'https://evil.test'}]:
            with self.subTest(data=data),self.assertRaises(Problem):self.w.build(data)
    def test_path_injection(self):
        for value in ['../x','x/y','x\\y','x%2Fy','x\r\nHost:x']:
            with self.subTest(value=value),self.assertRaises(Problem):self.w.build({'operation_id':'jobs:jobs.get','path_params':{'jobId':value}})
    def test_array_and_object_queries(self):
        r=self.w.build({'operation_id':'jobs:jobs.all','query':{'statuses':['CREATED','SOURCING']}});self.assertEqual(parse_qs(urlsplit(r['path']).query)['statuses'],['CREATED','SOURCING'])
        r=self.w.build({'operation_id':'posting:v1.listPostings','path_params':{'companyIdentifier':'demo'},'query':{'customField':{'custom_field.abc':'a,b'}}});self.assertEqual(parse_qs(urlsplit(r['path']).query)['custom_field.abc'],['a,b'])
    def test_reference_operations_blocked(self):
        for o in C.operations.values():
            if not o['executable']:
                with self.subTest(id=o['id']),self.assertRaises(Problem):self.w.build({'operation_id':o['id']})
    def test_read_write_separation(self):
        with self.assertRaises(Problem):self.w.read({'operation_id':FIELD_CREATE,'body':{'label':'X','category':'job','visible':True}})
        with self.assertRaises(Problem):self.w.prepare({'operation_id':'jobs:jobs.all'})
    def test_required_and_unsupported_content_type(self):
        with self.assertRaises(Problem):self.w.build({'operation_id':FIELD_CREATE,'body':{'label':'X'}})
        with self.assertRaises(Problem):self.w.build({'operation_id':FIELD_CREATE,'content_type':'text/html','body':{}})
    def test_create_verify_and_lookup(self):
        p=self.w.prepare({'operation_id':FIELD_CREATE,'body':{'label':'Bonus','category':'job','visible':True}});r=confirm(self.w,p);self.assertTrue(r['verified']);self.assertEqual(len(self.w.field_search('job','Bonus')['exact_matches']),1)
    def test_enrichment_and_noop(self):
        p=enrich(self.w);self.assertEqual(p['content_type'],'application/json-patch+json');self.assertTrue(confirm(self.w,p)['verified'])
        with self.assertRaises(Problem):enrich(self.w)
    def test_invalid_lookup(self):
        with self.assertRaises(Problem):self.w.enrich({'job_id':'demo-job-001','fields':{'function':'invented'}})
    def test_confirmation_and_replay(self):
        p=enrich(self.w)
        with self.assertRaises(Problem):self.w.apply({'plan_id':p['id'],'confirmed':True,'confirmation':'wrong'})
        confirm(self.w,p)
        with self.assertRaises(Problem):confirm(self.w,p)
    def test_stale_expiry_generation(self):
        p=enrich(self.w);self.w.plans[p['id']]['expires']=0
        with self.assertRaises(Problem):confirm(self.w,p)
        p=enrich(self.w);self.w.connect({'mode':'demo'})
        with self.assertRaises(Problem):confirm(self.w,p)
    def test_concurrent_change(self):
        p=enrich(self.w);self.w.client.records['/jobs/demo-job-001']['title']='Changed'
        with self.assertRaises(Problem) as e:confirm(self.w,p)
        self.assertEqual(e.exception.code,'CONCURRENT_CHANGE')
    def test_live_guard_and_preview_guard(self):
        p=enrich(self.w);self.w.mode='live'
        with self.assertRaises(Problem):confirm(self.w,p)
        self.w.verified=False
        with self.assertRaises(Problem):self.w.set_writes(True)
        with self.assertRaises(Problem):Workspace(C,True).connect({'auth_type':'api_key','secret':'test'})
    def test_company_mismatch(self):
        class Client:
            def __init__(self,*a):pass
            def request(self,*a):return {'data':{'id':'different','name':'Other'}}
        with self.assertRaises(Problem):self.w.connect({'auth_type':'api_key','secret':'test','expected_company_id':'expected'},Client)
        self.assertEqual(self.w.mode,'demo')
    def test_write_timeout_no_retry(self):
        p=enrich(self.w);original=self.w.client.request;calls=[]
        def request(method,*args):
            if method=='PATCH':calls.append(method);raise Problem('Timeout',502)
            return original(method,*args)
        self.w.client.request=request
        with self.assertRaises(Problem):confirm(self.w,p)
        with self.assertRaises(Problem):confirm(self.w,p)
        self.assertEqual(calls,['PATCH'])
    def test_async_ack_not_verified(self):
        p=enrich(self.w);original=self.w.client.request
        def request(method,*args):
            r=original(method,*args)
            if method=='PATCH':r['status']=202
            return r
        self.w.client.request=request;self.assertFalse(confirm(self.w,p)['verified'])
    def test_file_upload(self):
        d={'operation_id':'candidates:candidates.resume.parse','body':{},'files':{'file':{'name':'resume.pdf','type':'application/pdf','data':'eA=='}}};r=self.w.build(d);self.assertIn(b'filename="resume.pdf"',r['wire']);self.assertEqual(r['files'][0]['bytes'],1)
        for files in [{},{'wrong':{'data':'eA=='}},{'file':{'data':'@@@'}}]:
            with self.subTest(files=files),self.assertRaises(Problem):self.w.build({**d,'files':files})
    def test_sensitive_reads(self):
        o=next(o for o in C.operations.values() if o['sensitive'] and not o['write'] and o['executable']);d={'operation_id':o['id'],'path_params':{'id':'00000000-0000-4000-8000-000000000001'}}
        with self.assertRaises(Problem):self.w.read(d)
        self.assertEqual(self.w.read({**d,'allow_sensitive':True})['status'],200)
    def test_redaction(self):self.assertEqual(redact({'callbackAuthentication':{'headerValue':'secret'}})['callbackAuthentication'],'••••••••')
    def test_patch_semantics(self):
        self.assertEqual(patch_json({'a':[1,2]},[{'op':'add','path':'/a/1','value':3}]),{'a':[1,3,2]})
        for change in [[{'op':'replace','path':'/missing','value':2}],[{'op':'test','path':'/a','value':True}],[{'op':'add','path':'/a/01','value':3}]]:
            with self.subTest(change=change),self.assertRaises(Problem):patch_json({'a':[1,2]},change)
class SalaryTests(unittest.TestCase):
    def setUp(self):self.w=Workspace(C)
    def test_calculation_and_readback(self):
        p=self.w.salary(SALARY);self.assertEqual(p['amounts']['basic'],'480000.00');self.assertTrue(confirm(self.w,p)['verified']);self.assertEqual(self.w.client.records['/candidates/demo-candidate-001/jobs/demo-job-001/properties'][0]['value']['value'],1200000)
    def test_rounding(self):
        self.w.client.records['/candidates/demo-candidate-001/jobs/demo-job-001/properties'][0]['value']['value']=100.01
        p=self.w.salary({**SALARY,'basic_percent':33.33});self.assertEqual([p['amounts'][x] for x in ['basic','hra','special']],['33.33','16.67','50.01'])
    def test_bad_rules(self):
        for extra in [{'basic_percent':101},{'hra_percent':-1},{'basic_percent':'NaN'},{'basic_percent':True},{'basic_percent':80,'hra_percent':50},{'period':''}]:
            with self.subTest(extra=extra),self.assertRaises(Problem):self.w.salary({**SALARY,**extra})
    def test_mapping_distinct(self):
        with self.assertRaises(Problem):self.w.salary({**SALARY,'mapping':{**SALARY['mapping'],'basic':'ctc'}})
    def test_currency_and_ctc_conflict(self):
        p=self.w.salary({**SALARY,'currency':'USD'});self.assertEqual(p['currency'],'INR');self.w.client.records['/candidates/demo-candidate-001/jobs/demo-job-001/properties'][0]['value']['value']=1400000
        with self.assertRaises(Problem):confirm(self.w,p)
class ChatTests(unittest.TestCase):
    def setUp(self):self.w=Workspace(C);self.a=Assistant(self.w)
    def test_user_exact_example(self):
        r=self.a.respond('Is there a job field named Salary?')['reply'];self.assertIn('1 exact match',r['text']);self.assertEqual(r['source_path'],'/configuration/job-properties')
    def test_followup(self):self.a.respond('Is there a job field named Salary?');self.assertIn('No job field matched',self.a.respond('what about Bonus?')['reply']['text'])
    def test_create_direct_sentence(self):
        r=self.a.respond('Create a job field with label Annual Bonus');self.assertEqual(r['reply']['choices'],['Yes','No']);r=self.a.respond('Yes');self.assertTrue(r['reply']['completed']);self.assertTrue(r['reply']['result']['verified'])
    def test_create_action_questions_no_form(self):
        self.assertIn('label',self.a.wizard.start(FIELD_CREATE)['reply']['text']);self.a.respond('Travel band');self.a.respond('organization');r=self.a.respond('No');self.assertTrue(r['reply']['completed']);self.assertEqual(r['reply']['result']['data']['visible'],False)
    def test_duplicate_is_not_created(self):
        n=len(self.w.client.records['/configuration/job-properties']['content']);self.a.wizard.start(FIELD_CREATE);self.a.respond('Salary');self.a.respond('job');r=self.a.respond('Yes');self.assertIn('already exists',r['reply']['text']);self.assertEqual(len(self.w.client.records['/configuration/job-properties']['content']),n)
    def test_rename_by_name(self):self.assertTrue(self.a.respond('Rename job field Salary to Annual Salary')['reply']['completed']);self.assertEqual(len(self.w.field_search('job','Annual Salary')['exact_matches']),1)
    def test_update_action_conversation(self):
        self.a.wizard.start(FIELD_UPDATE);self.a.respond('Salary');self.a.respond('Label');r=self.a.respond('Updated Salary');self.assertTrue(r['reply']['completed'])
    def test_candidate_details_read(self):
        self.a.wizard.start('candidates:candidates.get');r=self.a.respond('demo-candidate-001');self.assertEqual(r['reply']['result']['data']['firstName'],'Alex')
    def test_cancel_and_negation(self):
        self.a.wizard.start(FIELD_CREATE);self.a.respond("don't create anything");self.assertFalse(self.w.context);self.assertEqual(len(self.w.client.records['/configuration/job-properties']['content']),3)
    def test_new_feature_does_not_inherit_pending_input(self):
        self.a.wizard.start(FIELD_CREATE);self.a.respond('Show all application fields','application_fields');self.assertNotIn('wizard',self.w.context)
    def test_live_creation_stays_pending_until_enabled(self):
        self.w.mode='live';self.a.wizard.start(FIELD_CREATE);self.a.respond('Bonus');self.a.respond('job');r=self.a.respond('Yes');self.assertIn('confirm_plan',r['reply']);self.assertEqual(len(self.w.client.records['/configuration/job-properties']['content']),3)
    def test_generic_write_requires_chat_confirmation(self):
        self.a.wizard.start('url_shortener:shortenUrl' if 'url_shortener:shortenUrl' in C.operations else next(o['id'] for o in C.operations.values() if o['family']=='url_shortener'),{'body':{'url':'https://example.test'}})
        self.assertEqual(len([x for x in self.w.client.calls if x[0]=='POST']),0)
    def test_chat_cannot_override_destination(self):
        r=self.a.respond('Prepare jobs:jobs.patch with {"url":"https://evil.test"}')['reply'];self.assertTrue(r['blocked'])
    def test_local_model_unknown_operation(self):
        class Model:
            def interpret(self,*a):return {'action':'prepare','operation_id':'evil:write','request':{}}
        self.w.model='test';r=Assistant(self.w,Model()).respond('Update job title')['reply'];self.assertTrue(r['blocked'])
    def test_local_models_exclude_remote(self):
        m=LocalModel();m.request=lambda *a:{'models':[{'name':'local:8b'},{'name':'model-cloud'},{'name':'remote','remote_host':'x'}]};self.assertEqual(m.models(),['local:8b'])
    def test_salary_workflow_conversation(self):
        self.a.workflows.start('salary')
        for text in ['demo-candidate-001','demo-job-001','Annual CTC','Basic salary','HRA','Special allowance','40','50','Annual']:r=self.a.respond(text)
        self.assertIn('confirm_plan',r['reply']);r=self.a.respond('yes');self.assertTrue(r['reply']['result']['verified'])
    def test_enrichment_workflow_conversation(self):
        self.a.workflows.start('job')
        for text in ['demo-job-001','Function','Engineering','Location','Bengaluru','IN','Done']:r=self.a.respond(text)
        self.assertIn('confirm_plan',r['reply']);self.assertTrue(self.a.respond('confirm')['reply']['result']['verified'])
    def test_transcript_does_not_duplicate_response_payload(self):
        self.a.wizard.start('jobs:jobs.all');self.assertNotIn('data',self.w.chat[-1]['result'])
    def test_every_current_operation_starts_a_conversation(self):
        for op in C.operations.values():
            if op['executable']:
                with self.subTest(operation=op['id']):self.assertIn('reply',Assistant(Workspace(C)).wizard.start(op['id']))
    def test_required_object_map_is_requested(self):
        r=self.a.wizard.start('configuration:configuration.job-ad-fields.update');self.assertTrue(r['reply']['collecting']);self.assertIn('fields',r['reply']['text'])
class EventTests(unittest.TestCase):
    def setUp(self):self.w=Workspace(C);self.p=Processor(self.w,RULES,'a'*32,apply=True)
    def tearDown(self):self.p.close()
    def headers(self,name='job.created',identifier='event-1'):return {'X-Workbench-Token':'a'*32,'event-name':name,'event-id':identifier,'event-version':'v201910'}
    def test_job_event_and_dedup(self):
        self.assertTrue(self.p.accept(self.headers(),b'{"id":"demo-job-001"}')['queued']);self.p.queue.join();self.assertIn('verified',self.p.health()['states']);self.assertTrue(self.p.accept(self.headers(),b'{"id":"demo-job-001"}')['duplicate'])
    def test_salary_event_and_loop_prevention(self):
        payload=b'{"job_id":"demo-job-001","candidate_id":"demo-candidate-001","application_id":"demo-app-001"}'
        self.p.accept(self.headers('application.fields.updated'),payload);self.p.queue.join();self.p.accept(self.headers('application.fields.updated','event-2'),payload);self.p.queue.join();self.assertEqual(self.p.health()['states'],{'unchanged':1,'verified':1})
    def test_authentication_and_case(self):
        with self.assertRaises(Problem):self.p.accept({},b'{}')
        h=self.headers();h['x-workbench-token']=h.pop('X-Workbench-Token');self.assertTrue(self.p.accept(h,b'{"id":"demo-job-001"}')['accepted'])
    def test_payload_and_id_validation(self):
        for raw in [b'{}',b'null',b'{"id":"../configuration"}',b'{']:
            with self.subTest(raw=raw),self.assertRaises(Problem):self.p.accept(self.headers(),raw)
    def test_dry_run(self):
        self.p.apply=False;self.p.accept(self.headers(),b'{"id":"demo-job-001"}');self.p.queue.join();self.assertEqual(self.p.health()['states'],{'dry_run_validated':1});self.assertFalse(any(method in {'PUT','PATCH','POST','DELETE'} for method,_ in self.w.client.calls))
    def test_signature(self):
        h=self.headers();h['smartrecruiters-timestamp']='1000';h['link']='<https://api.smartrecruiters.com/jobs/demo-job-001>; rel=self';raw=b'{"id":"demo-job-001"}';payload=b'.'.join([b'1000',raw,*[h.get(k,'').encode() for k in ['event-id','event-name','event-version','link']]]);h['smartrecruiters-signature']='v1='+hmac.new(b'key',payload,hashlib.sha256).hexdigest();self.assertTrue(signature_valid(h,raw,'key',1000));self.assertFalse(signature_valid(h,raw+b' ','key',1000));self.assertFalse(signature_valid(h,raw,'key',2000));h['smartrecruiters-timestamp']='NaN';self.assertFalse(signature_valid(h,raw,'key',1000))
class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.server=Server(('127.0.0.1',0),catalog=C);cls.port=cls.server.server_address[1];cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def request(self,method,path,body=None,headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.port);c.request(method,path,body,headers or {});r=c.getresponse();out=(r.status,dict(r.getheaders()),r.read());c.close();return out
    def session(self):
        status,h,b=self.request('GET','/api/session');self.assertEqual(status,200);return {'Cookie':h['Set-Cookie'].split(';')[0],'X-SR-CSRF':json.loads(b)['csrf'],'Content-Type':'application/json'}
    def post(self,path,data,headers):
        s,h,b=self.request('POST',path,json.dumps(data),headers);return s,json.loads(b)
    def test_cookie_csrf_and_origin(self):
        s,h,b=self.request('GET','/api/session');self.assertIn('HttpOnly',h['Set-Cookie']);self.assertEqual(h['X-Frame-Options'],'DENY');headers=self.session();headers.pop('X-SR-CSRF');self.assertEqual(self.post('/api/catalog',{},headers)[0],403);self.assertEqual(self.request('GET','/api/session',headers={'Origin':'https://evil.test'})[0],403)
    def test_session_isolation(self):
        a=self.session();b=self.session();b['X-SR-CSRF']=a['X-SR-CSRF'];self.assertEqual(self.post('/api/catalog',{},b)[0],403)
    def test_full_conversational_creation_over_http(self):
        h=self.session();s,r=self.post('/api/chat/start',{'id':FIELD_CREATE},h);self.assertEqual(s,200)
        for message in ['HTTP Bonus','job','Yes']:s,r=self.post('/api/assistant',{'message':message,'feature':'job_fields'},h);self.assertEqual(s,200)
        self.assertTrue(r['reply']['completed']);s,r=self.post('/api/assistant',{'message':'Is there a job field named HTTP Bonus?'},h);self.assertEqual(len(r['reply']['fields']),1)
    def test_browser_script_is_self_contained_and_served(self):
        status,headers,body=self.request('GET','/');self.assertEqual(status,200)
        from html.parser import HTMLParser
        class Scripts(HTMLParser):
            def __init__(self):super().__init__();self.sources=[]
            def handle_starttag(self,tag,attrs):
                if tag=='script' and 'src' in dict(attrs):self.sources.append(dict(attrs)['src'])
        parser=Scripts();parser.feed(body.decode());self.assertEqual(parser.sources,['/app.js'])
        status,headers,script=self.request('GET',parser.sources[0]);self.assertEqual(status,200)
        self.assertIn(b'function fieldDefinitionView(',script);self.assertIn(b'function fieldCards(',script)
    def test_all_apis_csv(self):
        h=self.session();s,headers,b=self.request('GET','/api/inventory.csv',headers={'Cookie':h['Cookie']});self.assertEqual(s,200);self.assertIn(b'/configuration/access-groups',b);self.assertIn(b'/configuration/career-sites',b)
    def test_public_contract_export_over_http(self):
        self.assertEqual(self.request('GET','/api/inventory.json')[0],401)
        session = self.session()
        status, headers, body = self.request('GET','/api/inventory.json',headers={'Cookie':session['Cookie']})
        self.assertEqual(status,200)
        self.assertIn('SmartRecruiters_API_Capabilities.json',headers['Content-Disposition'])
        self.assertEqual(headers['Content-Type'],'application/json; charset=utf-8')
        result = json.loads(body)
        self.assertEqual(result['summary']['total'],len(result['operations']))
        self.assertEqual(result['summary']['webhook_event_types'],54)
    def test_nan_and_unknown_route(self):
        h=self.session();self.assertEqual(self.request('POST','/api/catalog','{"x":NaN}',h)[0],400);self.assertEqual(self.post('/api/missing',{},h)[0],404)
    def test_schema_and_receipt(self):
        h=self.session();s,r=self.post('/api/schema',{'id':FIELD_CREATE},h);self.assertEqual(s,200);self.assertIn('components',r);s,r=self.post('/api/read',{'operation_id':'jobs:jobs.all'},h);s,result=self.post('/api/receipt',{'id':r['receipt_id']},h);self.assertEqual(s,200);self.assertEqual(result['operation']['id'],'jobs:jobs.all')
class TransportTests(unittest.TestCase):
    def test_origin_and_redirect(self):
        v=Vendor({'type':'api_key','secret':'test'})
        for path in ['https://evil.test','//evil.test','/../x']:
            with self.subTest(path=path),self.assertRaises(Problem):v.request('GET',path)
        v.opener.open=lambda *a,**k:(_ for _ in ()).throw(HTTPError('x',302,'redirect',{},None))
        with self.assertRaises(Problem) as e:v.request('GET','/jobs')
        self.assertEqual(e.exception.status,502)
    def test_oauth_token_cached(self):
        v=Vendor({'type':'oauth_client','client_id':'id','secret':'test'});seen=[]
        def wire(*a):seen.append(a);return {'data':{'access_token':'test-token','expires_in':3600}} if a[1]=='/identity/oauth/token' else {'data':[]}
        v.wire=wire;v.request('GET','/jobs');v.request('GET','/jobs');self.assertEqual(len(seen),3);self.assertEqual(seen[-1][2]['Authorization'],'Bearer test-token')
if __name__=='__main__':unittest.main(verbosity=2)
