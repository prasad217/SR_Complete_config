import base64,http.client,json,threading,unittest
from hosted_server import HostedServer
class HostedTests(unittest.TestCase):
    def test_auth_https_secure_session_and_read_only(self):
        password='synthetic-hosted-password-12345';s=HostedServer(('127.0.0.1',0),password,'test.invalid');t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        def request(path,headers,body=None):
            c=http.client.HTTPConnection('127.0.0.1',s.server_address[1]);c.request('POST' if body else 'GET',path,body,headers);r=c.getresponse();value=(r.status,dict(r.getheaders()),json.loads(r.read()));c.close();return value
        try:
            headers={'Host':'test.invalid','X-Forwarded-Proto':'https'}
            status,h,b=request('/api/session',headers);self.assertEqual(status,401);self.assertIn('WWW-Authenticate',h)
            headers['Authorization']='Basic '+base64.b64encode(('workbench:'+password).encode()).decode()
            status,h,b=request('/api/session',headers);self.assertEqual(status,200);self.assertTrue(b['read_only']);self.assertIn('Secure',h['Set-Cookie'])
            headers.update({'Cookie':h['Set-Cookie'].split(';')[0],'X-SR-CSRF':b['csrf'],'Content-Type':'application/json'})
            self.assertEqual(request('/api/writes',headers,json.dumps({'enabled':True}))[0],403)
            self.assertEqual(request('/api/model',headers,'{}')[0],403)
            headers['X-Forwarded-Proto']='http';self.assertEqual(request('/api/session',headers)[0],403)
            self.assertEqual(request('/healthz',{})[0],200)
        finally:s.shutdown();s.server_close();t.join()
