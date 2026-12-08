#!/usr/bin/env python3
"""SR Workbench. Local API-first feature boxes with an optional local model."""
from __future__ import annotations
import argparse,json,mimetypes,secrets,threading,time,webbrowser,csv,io
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
from functools import cached_property
from pathlib import Path
from urllib.parse import parse_qs,urlsplit
from catalog import Catalog,Problem
from engine import Workspace
from assistant import Assistant
from capability_registry import inventory
from business_actions import action_csv, action_matrix
from configuration_store import ConfigurationStore
from configuration_discovery import discover_configuration
from configuration_consultant import consult
from configuration_migration import capture_environment, compare_environments
from question_import import preview as question_preview, revise as revise_questions, fingerprint
from question_batches import QuestionBatches
from question_capabilities import WRITE_API_REASON, WRITE_API_UNVERIFIED, registry as question_registry
from question_chat import answer as question_answer
from question_reports import export as question_export
from question_browser_plan import plan as browser_plan, script as browser_script
ROOT=Path(__file__).resolve().parent
QUESTION_TEMPLATES={
    'inline':'SR_Implementation_Workbook_Inline_Values.xlsx',
    'external':'SR_Implementation_Workbook_External_Values.xlsx',
    'hybrid':'SR_Implementation_Workbook_Hybrid.xlsx',
    'invalid':'SR_Implementation_Workbook_Invalid.xlsx',
}
XLSX='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
def inventory_csv(catalog):
    out=io.StringIO();writer=csv.writer(out);writer.writerow(['Feature','API family','Method','Endpoint','Operation','Availability','OAuth scopes','Reason','Operation ID'])
    for op in catalog.search():writer.writerow([catalog.features[op['feature']]['name'],op['family'],op['method'],op['path'],op['title'],'Current customer' if op['executable'] else 'Deprecated' if op['deprecated'] else 'Partner / integration',', '.join(op['scopes']),' '.join(op['blocked']),op['id']])
    return out.getvalue()
class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,preview=False,catalog=None,bind_and_activate=True,read_only=False,question_db=None,review_live_writes=False,local_models=True,platform_db=None,local_edition=True):
        super().__init__(address,Handler,bind_and_activate=bind_and_activate);self.catalog=catalog or Catalog();self.preview=preview;self.read_only=read_only;self.sessions={};self.lock=threading.RLock()
        self.questions=QuestionBatches(question_db) if question_db else None
        if platform_db and not self.questions:
            raise ValueError("Configuration projects require a durable browser session signing database.")
        self.platform = ConfigurationStore(platform_db) if platform_db else None
        self.review_live_writes=review_live_writes
        self.local_models=local_models and not preview
        self.local_edition=local_edition

    @cached_property
    def inventory_json(self):
        return json.dumps(inventory(self.catalog), ensure_ascii=False, allow_nan=False,
                          separators=(',', ':')).encode('utf-8')

    @cached_property
    def business_actions(self):
        return action_matrix(self.catalog)

    def session(self,headers,create=False):
        jar=SimpleCookie()
        try:jar.load(headers.get('Cookie',''));sid=jar['sr_session'].value if 'sr_session' in jar else None
        except Exception:sid=None
        with self.lock:
            now=time.monotonic();self.sessions={k:v for k,v in self.sessions.items() if now-v[0].last_seen<3600}
            if sid not in self.sessions:
                if not create:raise Problem('Session expired. Reload and reconnect.',401,'SESSION_EXPIRED')
                if len(self.sessions)>=24:raise Problem('Too many local sessions. Restart or close old sessions.',429)
                sid=self.questions.cookie(sid) if self.questions else secrets.token_urlsafe(32);w=Workspace(self.catalog,self.preview,self.read_only,review_live_writes=self.review_live_writes);self.sessions[sid]=(w,threading.RLock(),Assistant(w,local_models=self.local_models,local_edition=self.local_edition))
            self.sessions[sid][0].last_seen=now;return sid,self.sessions[sid]
class Handler(BaseHTTPRequestHandler):
    server_version='SRWorkbench/4.0';sys_version=''
    def log_message(self,*args):pass
    def guard(self, *, connector=False):
        host=self.headers.get('Host','');origin=self.headers.get('Origin');port=self.server.server_address[1]
        if self.client_address[0] not in {'127.0.0.1','::1'} or host not in {f'127.0.0.1:{port}',f'localhost:{port}'}:raise Problem('This app accepts local browser connections only.',403)
        if origin and origin!='http://'+host and not (connector and self.connector_origin()):raise Problem('Cross-origin requests are blocked.',403)
    def connector_origin(self):
        origin = self.headers.get('Origin', '')
        prefix = 'chrome-extension://'
        identifier = origin.removeprefix(prefix)
        return identifier if origin.startswith(prefix) and len(identifier) == 32 and set(identifier) <= set('abcdefghijklmnop') else None

    def connector_claim(self):
        if self.server.platform is None:
            raise Problem('Connector execution is disabled on this server.', 403, 'PLATFORM_DISABLED')
        self.guard(connector=True)
        identifier = self.connector_origin()
        if not identifier or self.headers.get('Transfer-Encoding') or self.headers.get_content_type() != 'application/json':
            raise Problem('A paired Chrome connector is required.', 403, 'PAIRING_REQUIRED')
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 1024:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or set(data) != {'command', 'secret'}:
                raise ValueError()
        except (ValueError, UnicodeDecodeError):
            raise Problem('Invalid connector request.', 422, 'INVALID_CONNECTOR_COMMAND') from None
        result = self.server.platform.claim_connector_command(data['command'], data['secret'], identifier)
        self.respond(200, result, extra={'Access-Control-Allow-Origin': self.headers['Origin']})

    def respond(self,status,value,mime='application/json',sid=None,extra=None):
        if mime=='application/json' and not isinstance(value,bytes):content=json.dumps(value,ensure_ascii=False,allow_nan=False).encode()
        elif isinstance(value,str):content=value.encode()
        else:content=value
        self.send_response(status);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
        if sid:self.send_header('Set-Cookie',f'sr_session={sid}; Path=/; HttpOnly; SameSite=Lax')
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers();self.wfile.write(content)
    def fail(self,e):self.respond(e.status,{'error':e.message,'code':e.code,'details':e.details})
    def do_GET(self):
        try:
            self.guard();path=urlsplit(self.path).path
            if path=='/api/session':
                sid,(w,lock,a)=self.server.session(self.headers,True)
                with lock:self.respond(200,{**w.status(),'features':w.catalog.cards(),'assistant':a.state(),'questionSimulation':self.server.questions is not None,'configurationSimulation':self.server.platform is not None},sid=sid)
                return
            if path.startswith('/api/questions/template/'):
                filename=QUESTION_TEMPLATES.get(path.rsplit('/',1)[-1])
                if not filename:raise Problem('Unknown template.',404)
                self.download((filename,XLSX,(ROOT/'templates'/filename).read_bytes()))
                return
            if path=='/api/questions/report':
                sid,_=self.server.session(self.headers)
                query=parse_qs(urlsplit(self.path).query)
                batch=query.get('batch',[''])[0]
                kind=query.get('kind',['summary'])[0]
                if kind=='ledger':
                    self.download(('question-execution-ledger.json','application/json',self.question_batches().ledger(fingerprint(sid),batch)))
                    return
                snapshot=self.question_batches().snapshot(fingerprint(sid),batch,include_review=True,include_rows=True)
                self.download(question_export(snapshot,kind))
                return
            if path=='/api/inventory.csv':
                self.server.session(self.headers);self.respond(200,inventory_csv(self.server.catalog),'text/csv',extra={'Content-Disposition':'attachment; filename="SmartRecruiters_All_API_Operations.csv"'});return
            if path=='/api/inventory.json':
                self.server.session(self.headers)
                self.respond(200,self.server.inventory_json,extra={
                    'Content-Disposition':'attachment; filename="SmartRecruiters_API_Capabilities.json"'})
                return
            if path in {'/api/business-actions.json','/api/business-actions.csv'}:
                self.server.session(self.headers)
                kind = path.rsplit('.',1)[-1]
                self.download(('SmartRecruiters_Business_Actions.'+kind,
                               'text/csv' if kind == 'csv' else 'application/json',
                               action_csv(self.server.business_actions) if kind == 'csv' else self.server.business_actions))
                return
            assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
            if path not in assets:raise Problem('Not found.',404)
            file=ROOT/'web'/assets[path];self.respond(200,file.read_bytes(),mimetypes.guess_type(file.name)[0] or 'text/plain')
        except Problem as e:self.fail(e)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:self.fail(Problem('The local app could not complete this request.',500,'INTERNAL_ERROR'))
    def do_OPTIONS(self):
        try:
            if urlsplit(self.path).path != '/api/connector/claim' or self.server.platform is None:
                raise Problem('Not found.',404)
            self.guard(connector=True)
            identifier = self.connector_origin()
            if not identifier or self.headers.get('Access-Control-Request-Method') != 'POST':
                raise Problem('A paired Chrome connector is required.',403)
            self.respond(204,b'',extra={'Access-Control-Allow-Origin': self.headers['Origin'],
                                        'Access-Control-Allow-Methods': 'POST',
                                        'Access-Control-Allow-Headers': 'Content-Type',
                                        'Vary': 'Origin'})
        except Problem as error:
            self.fail(error)

    def do_POST(self):
        try:
            if urlsplit(self.path).path == '/api/connector/claim':
                self.connector_claim()
                return
            self.guard();sid,(w,lock,a)=self.server.session(self.headers)
            if not secrets.compare_digest(self.headers.get('X-SR-CSRF',''),w.csrf):raise Problem('Reload to restore your session.',403,'CSRF_ERROR')
            if self.headers.get_content_type()!='application/json' or self.headers.get('Transfer-Encoding'):raise Problem('Send JSON with a declared content length.',415)
            try:length=int(self.headers.get('Content-Length','0'))
            except ValueError:raise Problem('Invalid request length.') from None
            if not 0<length<=24*1024*1024:raise Problem('Request missing or exceeds 24 MB.',413)
            try:data=json.loads(self.rfile.read(length),parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
            except (ValueError,UnicodeDecodeError):raise Problem('Invalid JSON request.') from None
            if not isinstance(data,dict):raise Problem('The request must be a JSON object.')
            path=urlsplit(self.path).path
            with lock:
                if path=='/api/catalog':result={'summary':w.catalog.summary(),'features':w.catalog.cards(),'operations':w.catalog.search(data.get('query',''),data.get('feature',''),data.get('include_reference',True))}
                elif path=='/api/operation':result=w.catalog.public(w.catalog.get(data.get('id')),True)
                elif path=='/api/schema':
                    op=w.catalog.get(data.get('id'));s=w.catalog.specs[op['family']];result={'openapi':s.get('openapi'),'info':s.get('info'),'servers':s.get('servers'),'path':op['schema_path'],'path_parameters':s['paths'][op['schema_path']].get('parameters',[]),'method':op['method'],'operation':s['paths'][op['schema_path']][op['method'].lower()],'components':s.get('components',{}),'definitions':s.get('definitions',{})}
                elif path.startswith('/api/questions/'):
                    action=path.rsplit('/',1)[-1]
                    if action=='preview-report':
                        review=revise_questions(question_preview(data),data.get('edits',{}))
                        self.download(question_export({'review':review},data.get('report','corrected')))
                        return
                    result=self.handle_questions(action,fingerprint(sid),data)
                elif path=='/api/platform/discovery':
                    if self.server.platform is None:
                        raise Problem('Configuration discovery is available in the local edition.',403,'PLATFORM_DISABLED')
                    result=discover_configuration(w,data.get('modules'),data.get('company'),data.get('workbook'),data.get('option_parent'))
                elif path.startswith('/api/platform/'):
                    result=self.handle_platform(path.rsplit('/',1)[-1],fingerprint(sid),data,w,a)
                elif path=='/api/read':result=w.read(data)
                elif path=='/api/prepare':result=w.prepare(data)
                elif path=='/api/plan':result=w.plan(data.get('id'))['public']
                elif path=='/api/receipt':
                    identifier=data.get('id')
                    if not isinstance(identifier,str) or identifier not in w.receipts:raise Problem('This result is no longer in the session. Run the read again.',404)
                    result=w.receipts[identifier]
                elif path=='/api/cancel':w.plan(data.get('id'))['state']='cancelled';result={'cancelled':True}
                elif path=='/api/apply':result=w.apply(data)
                elif path=='/api/fields':result=w.field_search(data.get('kind','job'),data.get('query',''),data.get('exact',False))
                elif path=='/api/connect':result=w.connect(data)
                elif path=='/api/disconnect':result=w.connect({'mode':'demo'})
                elif path=='/api/writes':result=w.set_writes(data.get('enabled'))
                elif path=='/api/lookups':result=w.job_lookups()
                elif path=='/api/enrichment':result=w.enrich(data)
                elif path=='/api/salary':result=w.salary(data)
                elif path=='/api/assistant':
                    if data.get('questionBatch'):
                        snapshot=self.question_batches().snapshot(fingerprint(sid),data['questionBatch'],include_review=True,include_rows=True)
                        reply=question_answer(data.get('message'),snapshot['review'],snapshot)
                        result={'reply':reply,'messages':[{'role':'user','text':data['message']},{'role':'assistant','text':reply['text']}]}
                    else:result=a.respond(data.get('message'),data.get('feature',''),data.get('files'))
                elif path=='/api/chat/start':
                    op=w.catalog.get(data.get('id'));w.chat.append({'role':'user','text':op['title']});result=a.wizard.start(op['id'],data.get('prefill'))
                elif path=='/api/chat/confirm':result=a.wizard.confirm(data.get('id'))
                elif path=='/api/workflow/start':
                    name=data.get('name');w.chat.append({'role':'user','text':'Complete job fields' if name=='job' else 'Calculate salary components'});result=a.workflows.start(name)
                elif path=='/api/assistant/status':result=a.state()
                elif path=='/api/assistant/clear':result=a.clear()
                elif path=='/api/models':
                    result={'models':a.gateway.discover_models()}
                elif path=='/api/model':
                    model=data.get('model','')
                    w.model=a.gateway.select_model(model);result=a.state()
                else:raise Problem('Unknown application route.',404)
                self.respond(200,result)
        except Problem as e:self.fail(e)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:self.fail(Problem('The request could not be completed. For a submitted write, inspect the tenant before retrying.',500,'INTERNAL_ERROR'))
    def download(self, artifact):
        filename,mime,content=artifact
        self.respond(200,content,mime,extra={'Content-Disposition':f'attachment; filename="{filename}"'})

    def question_batches(self):
        if not self.server.questions:
            raise Problem('Durable simulation storage is unavailable on this host. Use the local Workbench or configure a private persistent volume.',403,'SIMULATION_STORAGE_UNAVAILABLE')
        return self.server.questions

    def handle_platform(self, action, owner, data, workspace=None, assistant=None):
        store = self.server.platform
        if store is None:
            raise Problem('Configuration planning and execution are available in the local edition.', 403, 'PLATFORM_DISABLED')
        project, plan = data.get('project'), data.get('plan')
        if action == 'consultant-history':
            return store.consultant_history(owner, project)
        if action == 'consult':
            return consult(store, owner, project, data, workspace.catalog, assistant.gateway, workspace.model)
        if action == 'environment-snapshots':
            return store.environment_snapshots(owner, project)
        if action == 'environment-capture':
            return capture_environment(store, owner, project, data, workspace)
        if action == 'environment-compare':
            return compare_environments(store, owner, project, data)
        if action == 'projects':
            return store.list_projects(owner)
        if action == 'project':
            return store.create_project(owner, data.get('name'))
        if action == 'history':
            return store.history(owner, project)
        if action == 'snapshot-history':
            return store.snapshot_history(owner, project, data.get('revision'))
        if action == 'snapshot':
            return store.replace_snapshot(owner, project, data.get('records'), data.get('revision'))
        if action == 'prepare':
            return store.create_plan(owner, project, data, data.get('mode', 'AUTO'))
        if action == 'plan':
            return store.inspect(owner, plan, data.get('include_content') is True)
        if action == 'report':
            return store.execution_report(owner, plan)
        if action == 'approve':
            return store.approve(owner, plan, data.get('fingerprint'), data.get('tenant'))
        if action in {'start', 'pause', 'resume', 'stop'}:
            return store.control(owner, plan, action)
        if action == 'renew':
            current = store.inspect(owner, plan)
            if current['fingerprint'] != data.get('fingerprint') or current['tenant'] != data.get('tenant'):
                raise Problem('Review the current fingerprint and tenant before renewing approval.', 409, 'PLAN_MISMATCH')
            return store.control(owner, plan, action)
        if action == 'step':
            return store.step(owner, plan, data.get('limit', 1))
        if action == 'reconcile':
            return store.verify(owner, plan)
        if action == 'skip':
            return store.skip(owner, plan, data.get('fingerprint'))
        if action == 'audit':
            return store.audit(owner, project, data.get('after', 0))
        if action == 'connector-revoke':
            return store.revoke_connector(owner, project)
        if action == 'connector-start':
            return store.start_connector_batch(owner, plan, data.get('connector_id'))
        if action == 'connector-dispatch':
            return store.connector_dispatch(owner, plan, data.get('connector_id'))
        if action == 'connector-batch-receipt':
            return store.connector_batch_receipt(owner, plan, data.get('receipt'))
        if action == 'connector-receipt':
            return store.connector_receipt(owner, project, data.get('receipt'))
        if action == 'connector-command':
            return store.issue_connector_command(owner, plan, data.get('index'), data.get('connector_id'))
        if action == 'pair':
            return store.pair(owner, project, data.get('connector_id'), data.get('challenge'))
        raise Problem('Unknown configuration project route.', 404)

    def handle_questions(self, action, owner, data):
        if action=='preview':return question_preview(data)
        if action=='preview-revise':return revise_questions(question_preview(data),data.get('edits',{}))
        if action=='capabilities':return question_registry()
        if action in ('browser-plan','browser-script'):
            scope=data.get('scope','both')
            if scope not in ('both','library','job_specific'):raise Problem('Choose a valid question scope.',422)
            if data.get('batch'):
                review=self.question_batches().snapshot(owner,data['batch'],include_review=True)['review']
            else:review=revise_questions(question_preview(data),data.get('edits',{}))
            prepared=browser_plan(review,scope)
            if action=='browser-plan':return prepared
            if self.server.read_only:raise Problem('Read-only lock: executable browser exports are disabled.',403,'READ_ONLY_LOCK')
            try:source=browser_script(prepared,data.get('fingerprint'),data.get('authorization'))
            except ValueError as error:raise Problem(str(error),422,'BROWSER_PLAN_APPROVAL_REQUIRED') from None
            return {'source':source,'fingerprint':prepared['fingerprint'],'vendorWrites':False}
        if action=='create':raise Problem(WRITE_API_REASON+' No questions were submitted.',403,WRITE_API_UNVERIFIED)
        batch=data.get('batch')
        if action=='chat':
            if not batch:
                review=revise_questions(question_preview(data),data.get('edits',{})) if 'data' in data else None
                return question_answer(data.get('message'),review)
            snapshot=self.question_batches().snapshot(owner,batch,include_review=True,include_rows=True)
            return question_answer(data.get('message'),snapshot['review'],snapshot)
        batches=self.question_batches()
        if action=='batches':return batches.upload(owner,data)
        if action=='history':return batches.history(owner)
        if action=='batch':return batches.snapshot(owner,batch,include_review=True,include_rows=True)
        if action=='results':return batches.snapshot(owner,batch,include_rows=True)
        if action=='status':return batches.snapshot(owner,batch)
        if action=='correct':return batches.correct(owner,batch,data.get('edits'))
        if action=='plan':return batches.plan(owner,batch,data.get('mode','AUTO'),data.get('scope','both'))
        if action=='approve':return batches.approve(owner,batch,data.get('fingerprint'),data.get('approval'))
        if action in ('start','pause','resume','cancel'):return batches.control(owner,batch,action)
        if action=='step':return batches.step(owner,batch)
        if action=='reconcile':return batches.reconcile(owner,batch,data.get('index'))
        if action=='skip':return batches.skip_unconfirmed(owner,batch,data.get('index'))
        raise Problem('Unknown question route.',404)

def main():
    p=argparse.ArgumentParser(description='SR Workbench · all API features');p.add_argument('--port',type=int,default=8792);p.add_argument('--open',action='store_true');p.add_argument('--demo-only',action='store_true');p.add_argument('--read-only',action='store_true',help='Permanently block non-GET tenant requests for this server');p.add_argument('--question-db',type=Path,default=ROOT/'.state'/'questions.sqlite3',help='Path to the durable local simulation database');p.add_argument('--platform-db',type=Path,default=ROOT/'.state'/'configuration.sqlite3',help='Path to the durable local configuration simulator');args=p.parse_args()
    if not 1024<=args.port<=65535:p.error('Choose a port from 1024 to 65535.')
    try:server=Server(('127.0.0.1',args.port),args.demo_only,read_only=args.read_only,question_db=args.question_db,platform_db=args.platform_db)
    except OSError:p.exit(1,'Port unavailable. Choose a different --port.\n')
    url=f'http://127.0.0.1:{args.port}';print('SR Workbench ready: '+url,flush=True)
    if args.open:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.sessions.clear();server.server_close()
if __name__=='__main__':main()
