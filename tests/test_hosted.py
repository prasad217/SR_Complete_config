import http.client,json,threading,unittest
from unittest.mock import patch
from engine import Workspace
from hosted_server import HostedServer
class HostedTests(unittest.TestCase):
    def test_public_https_secure_session_and_read_only(self):
        s=HostedServer(('127.0.0.1',0),'test.invalid');t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        def request(path,headers,body=None):
            c=http.client.HTTPConnection('127.0.0.1',s.server_address[1]);c.request('POST' if body else 'GET',path,body,headers);r=c.getresponse();value=(r.status,dict(r.getheaders()),json.loads(r.read()));c.close();return value
        try:
            headers={'Host':'test.invalid','X-Forwarded-Proto':'https'}
            status,h,b=request('/api/session',headers);self.assertEqual(status,200);self.assertNotIn('WWW-Authenticate',h);self.assertTrue(b['read_only']);self.assertIn('Secure',h['Set-Cookie'])
            headers.update({'Cookie':h['Set-Cookie'].split(';')[0],'X-SR-CSRF':b['csrf'],'Content-Type':'application/json'})
            self.assertEqual(request('/api/writes',headers,json.dumps({'enabled':True}))[0],403)
            self.assertEqual(request('/api/model',headers,'{}')[0],403)
            headers['X-Forwarded-Proto']='http';self.assertEqual(request('/api/session',headers)[0],403)
            self.assertEqual(request('/healthz',{})[0],200)
        finally:s.shutdown();s.server_close();t.join()


    def test_hosted_connects_with_existing_credentials_and_reads(self):
        requests=[]
        class VendorFixture:
            def request(self,method,path,headers=None,body=None):
                requests.append((method,path,body))
                if path=='/configuration/company':
                    return {'status':200,'format':'json','data':{'id':'tenant-fixture','name':'Test workspace'}}
                return {'status':200,'format':'json','data':{'content':[]}}

        connect=Workspace.connect
        def connect_with_fixture(workspace,payload):
            return connect(workspace,payload,factory=lambda auth:VendorFixture())

        server=HostedServer(('127.0.0.1',0),'test.invalid')
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        headers={'Host':'test.invalid','X-Forwarded-Proto':'https'}
        def request(path,data=None):
            client=http.client.HTTPConnection('127.0.0.1',server.server_address[1],timeout=5)
            try:
                client.request('GET' if data is None else 'POST',path,None if data is None else json.dumps(data),headers)
                response=client.getresponse()
                return response.status,dict(response.getheaders()),json.loads(response.read())
            finally:
                client.close()
        try:
            status,metadata,session=request('/api/session')
            self.assertEqual(status,200)
            headers.update({'Cookie':metadata['Set-Cookie'].split(';')[0],'X-SR-CSRF':session['csrf'],'Content-Type':'application/json'})
            with patch.object(Workspace,'connect',connect_with_fixture):
                for auth_type in ('api_key','bearer'):
                    with self.subTest(auth_type=auth_type):
                        status,_,session=request('/api/connect',{'auth_type':auth_type,'secret':'synthetic-credential'})
                        self.assertEqual(status,200)
                        self.assertEqual(session['mode'],'live')
                        self.assertTrue(session['verified'])
                        self.assertTrue(session['read_only'])
                        self.assertNotIn('synthetic-credential',json.dumps(session))
            status,_,result=request('/api/writes',{'enabled':True})
            self.assertEqual((status,result['code']),(403,'READ_ONLY'))
            self.assertEqual(requests,[('GET','/configuration/company',None),('GET','/jobs?limit=1',None)]*2)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
