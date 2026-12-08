"""HTTPS hosting for authenticated reads and reviewed tenant writes."""
import os
from urllib.parse import urlsplit
from server import Handler,Server
from catalog import Problem

class HostedHandler(Handler):
    def guard(self):
        host=self.headers.get('Host','')
        if host!=self.server.allowed_host:raise Problem('Unknown host.',403)
        if self.headers.get('X-Forwarded-Proto','').split(',')[0].strip()!='https':raise Problem('HTTPS is required.',403)
        origin=self.headers.get('Origin')
        if origin and origin!='https://'+host:raise Problem('Cross-origin requests are blocked.',403)
    def send_header(self,key,value):
        if key.lower()=='set-cookie':value+='; Secure'
        super().send_header(key,value)
    def do_GET(self):
        if urlsplit(self.path).path=='/healthz':self.respond(200,{'status':'ok'});return
        super().do_GET()
    def do_POST(self):
        if urlsplit(self.path).path in {'/api/models','/api/model'}:
            try:self.guard();raise Problem('Local AI is unavailable on hosted instances.',403)
            except Problem as error:self.fail(error)
            return
        super().do_POST()

class HostedServer(Server):
    def __init__(self,address,allowed_host,*,read_only=False):
        if not allowed_host:raise ValueError('Set WORKBENCH_HOST or RENDER_EXTERNAL_HOSTNAME.')
        super().__init__(address,read_only=read_only,review_live_writes=True,local_models=False,local_edition=False,
                         question_db=os.environ.get('WORKBENCH_QUESTION_DB'))
        self.allowed_host=allowed_host
        self.RequestHandlerClass=HostedHandler

if __name__=='__main__':
    server=HostedServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),
                        os.environ.get('WORKBENCH_HOST') or os.environ.get('RENDER_EXTERNAL_HOSTNAME',''),
                        read_only=os.environ.get('WORKBENCH_READ_ONLY','').strip().lower() in {'true','1'})
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.sessions.clear();server.server_close()
