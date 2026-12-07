#!/usr/bin/env python3
"""SR Workbench. Local API-first feature boxes with an optional local model."""
from __future__ import annotations
import argparse,json,mimetypes,secrets,threading,time,webbrowser,csv,io
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlsplit
from catalog import Catalog,Problem
from engine import Workspace
from assistant import Assistant
from question_import import preview as question_preview
ROOT=Path(__file__).resolve().parent
def inventory_csv(catalog):
    out=io.StringIO();writer=csv.writer(out);writer.writerow(['Feature','API family','Method','Endpoint','Operation','Availability','OAuth scopes','Reason','Operation ID'])
    for op in catalog.search():writer.writerow([catalog.features[op['feature']]['name'],op['family'],op['method'],op['path'],op['title'],'Current customer' if op['executable'] else 'Deprecated' if op['deprecated'] else 'Partner / integration',', '.join(op['scopes']),' '.join(op['blocked']),op['id']])
    return out.getvalue()
class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self,address,preview=False,catalog=None,bind_and_activate=True,read_only=False):
        super().__init__(address,Handler,bind_and_activate=bind_and_activate);self.catalog=catalog or Catalog();self.preview=preview;self.read_only=read_only;self.sessions={};self.lock=threading.RLock()
    def session(self,headers,create=False):
        jar=SimpleCookie()
        try:jar.load(headers.get('Cookie',''));sid=jar['sr_session'].value if 'sr_session' in jar else None
        except Exception:sid=None
        with self.lock:
            now=time.monotonic();self.sessions={k:v for k,v in self.sessions.items() if now-v[0].last_seen<3600}
            if sid not in self.sessions:
                if not create:raise Problem('Session expired. Reload and reconnect.',401,'SESSION_EXPIRED')
                if len(self.sessions)>=24:raise Problem('Too many local sessions. Restart or close old sessions.',429)
                sid=secrets.token_urlsafe(32);w=Workspace(self.catalog,self.preview,self.read_only);self.sessions[sid]=(w,threading.RLock(),Assistant(w))
            self.sessions[sid][0].last_seen=now;return sid,self.sessions[sid]
class Handler(BaseHTTPRequestHandler):
    server_version='SRWorkbench/4.0';sys_version=''
    def log_message(self,*args):pass
    def guard(self):
        host=self.headers.get('Host','');origin=self.headers.get('Origin');port=self.server.server_address[1]
        if self.client_address[0] not in {'127.0.0.1','::1'} or host not in {f'127.0.0.1:{port}',f'localhost:{port}'}:raise Problem('This app accepts local browser connections only.',403)
        if origin and origin!='http://'+host:raise Problem('Cross-origin requests are blocked.',403)
    def respond(self,status,value,mime='application/json',sid=None,extra=None):
        if mime=='application/json':content=json.dumps(value,ensure_ascii=False,allow_nan=False).encode()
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
                with lock:self.respond(200,{**w.status(),'features':w.catalog.cards(),'assistant':a.state()},sid=sid)
                return
            if path=='/api/inventory.csv':
                self.server.session(self.headers);self.respond(200,inventory_csv(self.server.catalog),'text/csv',extra={'Content-Disposition':'attachment; filename="SmartRecruiters_All_API_Operations.csv"'});return
            assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
            if path not in assets:raise Problem('Not found.',404)
            file=ROOT/'web'/assets[path];self.respond(200,file.read_bytes(),mimetypes.guess_type(file.name)[0] or 'text/plain')
        except Problem as e:self.fail(e)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:self.fail(Problem('The local app could not complete this request.',500,'INTERNAL_ERROR'))
    def do_POST(self):
        try:
            self.guard();_,(w,lock,a)=self.server.session(self.headers)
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
                elif path=='/api/questions/preview':result=question_preview(data)
                elif path=='/api/questions/create':raise Problem('Live question creation is disabled. No questions were submitted.',403,'READ_ONLY_LOCK')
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
                elif path=='/api/assistant':result=a.respond(data.get('message'),data.get('feature',''),data.get('files'))
                elif path=='/api/chat/start':
                    op=w.catalog.get(data.get('id'));w.chat.append({'role':'user','text':op['title']});result=a.wizard.start(op['id'],data.get('prefill'))
                elif path=='/api/chat/confirm':result=a.wizard.confirm(data.get('id'))
                elif path=='/api/workflow/start':
                    name=data.get('name');w.chat.append({'role':'user','text':'Complete job fields' if name=='job' else 'Calculate salary components'});result=a.workflows.start(name)
                elif path=='/api/assistant/status':result=a.state()
                elif path=='/api/assistant/clear':result=a.clear()
                elif path=='/api/models':
                    if w.preview:raise Problem('Local AI is available in the local edition.',403)
                    result={'models':a.model.models()}
                elif path=='/api/model':
                    model=data.get('model','')
                    if model and (w.preview or model not in a.model.models()):raise Problem('Choose an installed local model.')
                    w.model=model;result=a.state()
                else:raise Problem('Unknown application route.',404)
                self.respond(200,result)
        except Problem as e:self.fail(e)
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:self.fail(Problem('The request could not be completed. For a submitted write, inspect the tenant before retrying.',500,'INTERNAL_ERROR'))
def main():
    p=argparse.ArgumentParser(description='SR Workbench · all API features');p.add_argument('--port',type=int,default=8792);p.add_argument('--open',action='store_true');p.add_argument('--demo-only',action='store_true');p.add_argument('--read-only',action='store_true',help='Permanently block non-GET tenant requests for this server');args=p.parse_args()
    if not 1024<=args.port<=65535:p.error('Choose a port from 1024 to 65535.')
    try:server=Server(('127.0.0.1',args.port),args.demo_only,read_only=args.read_only)
    except OSError:p.exit(1,'Port unavailable. Choose a different --port.\n')
    url=f'http://127.0.0.1:{args.port}';print('SR Workbench ready: '+url,flush=True)
    if args.open:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.sessions.clear();server.server_close()
if __name__=='__main__':main()
