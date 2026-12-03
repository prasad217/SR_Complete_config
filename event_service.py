#!/usr/bin/env python3
"""Optional webhook receiver for the two published integration patterns.

Loopback by default. Expose ONLY /hooks via your own HTTPS reverse proxy.
Secrets come from process environment and are never written to the rules file.
"""
from __future__ import annotations
import argparse,hashlib,hmac,json,math,os,queue,re,sqlite3,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from catalog import Catalog,Problem,deref,validate
from engine import Workspace,subset
EVENTS={'job.created','application.fields.updated','application.status.updated'}
def signature_valid(headers,raw,key,now=None):
    h={k.lower():v for k,v in headers.items()};timestamp=h.get('smartrecruiters-timestamp','')
    try:
        value=float(timestamp)
        if not math.isfinite(value) or abs((time.time() if now is None else now)-value)>300:return False
    except ValueError:return False
    payload=b'.'.join([timestamp.encode(),raw,*[h.get(k,'').encode() for k in ['event-id','event-name','event-version','link']]])
    expected=hmac.new(key.encode(),payload,hashlib.sha256).hexdigest()
    return any(part.strip().startswith('v1=') and hmac.compare_digest(part.strip()[3:],expected) for part in h.get('smartrecruiters-signature','').split(';'))
class Processor:
    def __init__(self,workspace,rules,token,signing_key='',apply=False,database=':memory:'):
        if not isinstance(token,str) or len(token)<24:raise Problem('Webhook authentication needs a token of at least 24 characters.')
        if not isinstance(rules,dict) or set(rules)-{'job','salary'}:raise Problem('Rules may contain only job and salary workflows.')
        if apply and workspace.mode=='live' and not workspace.verified:raise Problem('Verify the expected company before automatic writes.')
        self.w=workspace;self.rules=rules;self.token=token;self.signing_key=signing_key;self.apply=apply;self.lock=threading.RLock();self.queue=queue.Queue(100);self.stopped=False
        self.db=sqlite3.connect(database,check_same_thread=False);self.db.execute('CREATE TABLE IF NOT EXISTS events (key TEXT PRIMARY KEY,event TEXT NOT NULL,state TEXT NOT NULL,created REAL NOT NULL)');self.db.commit()
        self.worker=threading.Thread(target=self.work,daemon=True);self.worker.start()
    def authenticate(self,headers):return hmac.compare_digest(next((v for k,v in headers.items() if k.lower()=='x-workbench-token'),''),self.token)
    def accept(self,headers,raw):
        if not self.authenticate(headers):raise Problem('Webhook authentication failed.',401)
        if len(raw)>65536:raise Problem('Webhook body too large.',413)
        h={k.lower():v for k,v in headers.items()};event=h.get('event-name');event_id=h.get('event-id')
        if self.signing_key and not signature_valid(h,raw,self.signing_key):raise Problem('Webhook signature or timestamp is invalid.',401)
        if not event_id or not isinstance(event_id,str) or len(event_id)>300:raise Problem('The event-id header is required.')
        if event not in EVENTS:return {'accepted':True,'ignored':True}
        try:body=json.loads(raw,parse_constant=lambda _:(_ for _ in ()).throw(ValueError()))
        except (ValueError,UnicodeDecodeError):raise Problem('Webhook body is not valid JSON.') from None
        spec=self.w.catalog.specs['webhooks'];name='JobWebhookPayload' if event=='job.created' else 'ApplicationWebhookPayload';validate(body,spec['components']['schemas'][name],spec)
        for name in ['id'] if event=='job.created' else ['candidate_id','job_id','application_id']:
            if not re.fullmatch(r'[A-Za-z0-9_-]+',body[name]):raise Problem('Webhook record identifiers contain invalid path characters.')
        key=hashlib.sha256((str(self.w.company.get('id'))+'|'+event_id).encode()).hexdigest()
        with self.lock:
            old=self.db.execute('SELECT state FROM events WHERE key=?',(key,)).fetchone()
            if old:return {'accepted':True,'duplicate':True,'state':old[0]}
            if self.queue.full():raise Problem('The event queue is full.',503)
            self.db.execute('INSERT INTO events VALUES (?,?,?,?)',(key,event,'queued',time.time()));self.db.commit();self.queue.put_nowait((key,event,body))
        return {'accepted':True,'queued':True}
    def process(self,event,body):
        if event=='job.created':
            rule=self.rules.get('job')
            if not rule:return 'ignored_no_rule'
            fields=rule.get('by_job',{}).get(body['id'])
            if fields is None and rule.get('source_property'):
                job=self.w.client.request('GET','/jobs/'+body['id'])['data'];values=job.get('properties',[]) if isinstance(job,dict) else []
                source=next((p.get('value') for p in values if p.get('id')==rule['source_property']),None)
                value=source.get('id') or source.get('label') if isinstance(source,dict) else source
                fields=rule.get('by_value',{}).get(str(value))
            if fields is None:fields=rule.get('default')
            if not fields:return 'ignored_no_mapping'
            try:plan=self.w.enrich({'job_id':body['id'],'fields':fields})
            except Problem as e:
                if e.code=='NO_CHANGES':return 'unchanged'
                raise
        else:
            rule=self.rules.get('salary')
            if not rule:return 'ignored_no_rule'
            plan=self.w.salary({**rule,'candidate_id':body['candidate_id'],'job_id':body['job_id']})
            before=plan['before'];after=plan['body']
            if isinstance(before,list):
                by_id={str(x.get('id')):x for x in before if isinstance(x,dict)}
                if all(str(x['id']) in by_id and subset(by_id[str(x['id'])],x) for x in after):self.w.plans[plan['id']]['state']='cancelled';return 'unchanged'
        if not self.apply:self.w.plans[plan['id']]['state']='cancelled';return 'dry_run_validated'
        result=self.w.apply({'plan_id':plan['id'],'confirmed':True,'confirmation':plan['confirmation']})
        return 'verified' if result['verified'] else 'acknowledged_unverified'
    def work(self):
        while True:
            item=self.queue.get()
            if item is None:self.queue.task_done();return
            key,event,body=item
            try:state=self.process(event,body)
            except Exception:state='failed_or_uncertain_inspect_tenant'
            with self.lock:self.db.execute('UPDATE events SET state=? WHERE key=?',(state,key));self.db.commit()
            self.queue.task_done()
    def health(self):
        with self.lock:return {'mode':self.w.mode,'automatic_writes':self.apply,'company_id':self.w.company.get('id'),'queued':self.queue.qsize(),'states':dict(self.db.execute('SELECT state,COUNT(*) FROM events GROUP BY state').fetchall())}
    def close(self):self.queue.join();self.queue.put(None);self.worker.join(timeout=5);self.db.close()
class Receiver(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,status,data,extra=None):
        raw=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store')
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers();self.wfile.write(raw)
    def do_GET(self):
        if self.path!='/health':self.send(404,{'error':'Not found'});return
        self.send(200,self.server.processor.health())
    def do_POST(self):
        processor=self.server.processor
        try:
            if self.path!='/hooks':raise Problem('Not found',404)
            if not processor.authenticate(self.headers):raise Problem('Webhook authentication failed.',401)
            challenge=self.headers.get('X-Hook-Secret')
            if challenge:
                if len(challenge)>512 or any(ord(c)<32 for c in challenge):raise Problem('Invalid activation challenge.')
                self.send(200,{}, {'X-Hook-Secret':challenge});return
            if self.headers.get('Transfer-Encoding'):raise Problem('Chunked webhook bodies are unsupported.',415)
            try:length=int(self.headers.get('Content-Length','0'))
            except ValueError:raise Problem('Invalid webhook length.') from None
            if not 0<length<=65536:raise Problem('Invalid webhook length.',413)
            result=processor.accept(self.headers,self.rfile.read(length));self.send(202,result)
        except Problem as e:self.send(e.status,{'error':e.message,'code':e.code})
        except Exception:self.send(500,{'error':'The event could not be accepted.'})
def main():
    p=argparse.ArgumentParser(description='Optional receiver for job enrichment and salary events');p.add_argument('--demo',action='store_true');p.add_argument('--apply',action='store_true');p.add_argument('--rules',type=Path);p.add_argument('--port',type=int,default=8793);args=p.parse_args()
    if not 1024<=args.port<=65535:p.error('Choose a port from 1024 to 65535.')
    w=Workspace(Catalog());token=os.environ.get('SR_WEBHOOK_TOKEN','');signing=os.environ.get('SR_WEBHOOK_SIGNING_KEY','')
    if len(token)<24:p.error('Set SR_WEBHOOK_TOKEN to a private value of at least 24 characters.')
    if args.demo:rules=json.loads((Path(__file__).parent/'automation_rules.demo.json').read_text())
    else:
        if not args.rules:p.error('Live mode requires --rules and SR_EXPECTED_COMPANY_ID.')
        expected=os.environ.get('SR_EXPECTED_COMPANY_ID','')
        if not expected:p.error('Set SR_EXPECTED_COMPANY_ID.')
        if os.environ.get('SR_API_KEY'):auth={'auth_type':'api_key','secret':os.environ['SR_API_KEY']}
        elif os.environ.get('SR_ACCESS_TOKEN'):auth={'auth_type':'bearer','secret':os.environ['SR_ACCESS_TOKEN']}
        else:auth={'auth_type':'oauth_client','client_id':os.environ.get('SR_CLIENT_ID',''),'secret':os.environ.get('SR_CLIENT_SECRET','')}
        w.connect({**auth,'expected_company_id':expected});rules=json.loads(args.rules.read_text())
    if args.apply:w.set_writes(True)
    state=Path(__file__).parent/'.state';state.mkdir(exist_ok=True)
    processor=Processor(w,rules,token,signing,args.apply,str(state/'events.sqlite3'))
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Receiver);server.processor=processor
    print(f'Event receiver ready at http://127.0.0.1:{args.port}/hooks · '+('automatic writes enabled' if args.apply else 'dry run: no writes'),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();processor.close()
if __name__=='__main__':main()
