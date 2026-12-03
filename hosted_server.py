"""Authenticated, GET-only tenant access for HTTPS hosting. No embedded credentials."""
import base64,hmac,os
from urllib.parse import urlsplit
from server import Handler,Server
from catalog import Problem

class HostedHandler(Handler):
    def guard(self):
        host=self.headers.get('Host','')
        if host!=self.server.allowed_host:raise Problem('Unknown host.',403)
        if self.headers.get('X-Forwarded-Proto','').split(',')[0].strip()!='https':raise Problem('HTTPS is required.',403)
        try:
            scheme,value=self.headers.get('Authorization','').split(' ',1)
            supplied=base64.b64decode(value,validate=True).decode() if scheme=='Basic' else ''
        except (ValueError,UnicodeDecodeError):supplied=''
        if not hmac.compare_digest(supplied.encode(),('workbench:'+self.server.password).encode()):raise Problem('Sign in using username workbench and the hosted app password.',401,'AUTH_REQUIRED')
    def send_header(self,key,value):
        if key.lower()=='set-cookie':value+='; Secure'
        super().send_header(key,value)
    def fail(self,error):
        if error.status==401:self.respond(401,{'error':'Authentication required'},extra={'WWW-Authenticate':'Basic realm="SR Workbench", charset="UTF-8"'})
        else:super().fail(error)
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
    def __init__(self,address,password,allowed_host):
        if len(password)<24 or not allowed_host:raise ValueError('Set WORKBENCH_PASSWORD (24+ characters) and WORKBENCH_HOST or RENDER_EXTERNAL_HOSTNAME.')
        super().__init__(address,read_only=True);self.password=password;self.allowed_host=allowed_host;self.RequestHandlerClass=HostedHandler

if __name__=='__main__':
    server=HostedServer(('0.0.0.0',int(os.environ.get('PORT','10000'))),os.environ.get('WORKBENCH_PASSWORD',''),os.environ.get('WORKBENCH_HOST') or os.environ.get('RENDER_EXTERNAL_HOSTNAME',''))
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.sessions.clear();server.server_close()
