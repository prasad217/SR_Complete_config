import http.client,json,threading,unittest
from unittest.mock import patch
from engine import Demo, Vendor, Workspace
from hosted_server import HostedServer
class HostedTests(unittest.TestCase):
    def test_public_https_secure_session_and_read_only(self):
        s=HostedServer(('127.0.0.1',0),'test.invalid',read_only=True);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        def request(path,headers,body=None):
            c=http.client.HTTPConnection('127.0.0.1',s.server_address[1]);c.request('POST' if body else 'GET',path,body,headers);r=c.getresponse();value=(r.status,dict(r.getheaders()),json.loads(r.read()));c.close();return value
        try:
            headers={'Host':'test.invalid','X-Forwarded-Proto':'https'}
            status,h,b=request('/api/session',headers);self.assertEqual(status,200);self.assertNotIn('WWW-Authenticate',h);self.assertTrue(b['read_only']);self.assertIn('Secure',h['Set-Cookie'])
            providers = b['assistant']['providers']
            self.assertEqual(providers['selected'],'deterministic')
            self.assertEqual(providers['providers'][1]['state'],'local_edition_only')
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

        server=HostedServer(('127.0.0.1',0),'test.invalid',read_only=True)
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


    def test_hosted_live_write_requires_connection_opt_in_and_explicit_review(self):
        service=HostedServer(('127.0.0.1',0),'test.invalid')
        worker=threading.Thread(target=service.serve_forever,daemon=True)
        worker.start()
        headers={'Host':'test.invalid','X-Forwarded-Proto':'https','Origin':'https://test.invalid'}
        customer=Demo()
        customer.records['/configuration/company']={'identifier':'tenant-fixture','name':'Write Test'}
        calls=[]

        def vendor_wire(vendor,method,path,request_headers=None,body=None):
            self.assertEqual(vendor.auth['type'],'api_key')
            self.assertEqual(request_headers['X-SmartToken'],'synthetic-api-key')
            calls.append((method,path,body))
            return customer.request(method,path,request_headers,body)

        def call(path,data=None,expected=200,override=None):
            client=http.client.HTTPConnection('127.0.0.1',service.server_port,timeout=5)
            try:
                client.request('POST' if data is not None else 'GET',path,
                               json.dumps(data) if data is not None else None,{**headers,**(override or {})})
                response=client.getresponse()
                value=json.loads(response.read())
                self.assertEqual(response.status,expected,value)
                return dict(response.getheaders()),value
            finally:
                client.close()

        def post(path,data,expected=200):
            return call(path,data,expected)[1]

        def writes():
            return [(method,path,body) for method,path,body in calls if method!='GET']

        def apply(plan,expected=200):
            return post('/api/apply',{'plan_id':plan['id'],'confirmed':True,'confirmation':plan['confirmation']},expected)

        create_op='configuration:configuration.job-properties.create'
        target={'label':'Hosted fixture property','category':'job','visible':True}
        try:
            cookie,session=call('/api/session')
            self.assertTrue(session['review_live_writes'])
            self.assertFalse(session['read_only'])
            self.assertFalse(session['writes'])
            self.assertIn('Secure',cookie['Set-Cookie'])
            headers.update({'Cookie':cookie['Set-Cookie'].split(';')[0],'X-SR-CSRF':session['csrf'],'Content-Type':'application/json'})
            self.assertEqual(post('/api/writes',{'enabled':True},403)['code'],'LIVE_CONNECTION_REQUIRED')
            call('/api/writes',{'enabled':True},403,{'Origin':'https://untrusted.invalid'})
            call('/api/writes',{'enabled':True},403,{'X-SR-CSRF':'incorrect'})
            with patch.object(Vendor,'wire',vendor_wire):
                credential={'auth_type':'api_key','secret':'synthetic-api-key'}
                self.assertEqual(post('/api/connect',{**credential,'expected_company_id':'different-tenant'},409)['code'],'TENANT_MISMATCH')
                session=post('/api/connect',{**credential,'expected_company_id':'tenant-fixture'})
                self.assertEqual(session['company']['id'],'tenant-fixture')
                self.assertFalse(session['writes'])
                self.assertNotIn('synthetic-api-key',json.dumps(session))
                preview=post('/api/prepare',{'operation_id':create_op,'body':target})
                self.assertEqual(apply(preview,403)['code'],'WRITES_DISABLED')
                self.assertFalse(writes())

                self.assertTrue(post('/api/writes',{'enabled':True})['writes'])
                rejected=post('/api/apply',{'plan_id':preview['id'],'confirmed':True,'confirmation':'incorrect'},403)
                self.assertEqual(rejected['code'],'CONFIRMATION_REQUIRED')

                post('/api/chat/start',{'id':create_op})
                for message in ('Hosted chat field','job','Yes'):
                    answer=post('/api/assistant',{'message':message,'feature':'job_fields'})['reply']
                self.assertIn('plan_id',answer)
                proposal=post('/api/plan',{'id':answer['plan_id']})
                self.assertEqual(proposal['company']['id'],'tenant-fixture')
                self.assertIn('plan_id',post('/api/chat/confirm',{'id':proposal['id']})['reply'])
                self.assertIn('plan_id',post('/api/assistant',{'message':'yes','feature':'job_fields'})['reply'])
                self.assertFalse(writes())

                created=apply(proposal)
                self.assertTrue(created['verified'])
                self.assertEqual(created['mode'],'live')
                self.assertEqual(created['status'],201)
                self.assertEqual(apply(proposal,409)['code'],'STALE_PLAN')
                property_id=created['data']['id']
                resource='/configuration/job-properties/'+property_id
                update=post('/api/prepare',{'operation_id':'configuration:configuration.job-properties.update',
                    'path_params':{'id':property_id},'body':[{'op':'add','path':'/label','value':'Renamed fixture'}]})
                self.assertTrue(apply(update)['verified'])

                for verb in ('activate','deactivate'):
                    plan=post('/api/prepare',{'operation_id':'configuration:configuration.job-properties.'+verb,
                                              'path_params':{'id':property_id}})
                    self.assertEqual(apply(plan)['status'],200 if verb=='activate' else 204)
                self.assertEqual([(method,path) for method,path,_ in writes()],
                    [('POST','/configuration/job-properties'),('PATCH',resource),
                     ('PUT',resource+'/activation'),('DELETE',resource+'/activation')])

                session=post('/api/connect',credential)
                self.assertFalse(session['writes'])
                self.assertEqual(apply(preview,404)['code'],'STALE_PLAN')
                self.assertEqual(post('/api/questions/create',{},403)['code'],'QUESTION_LIBRARY_WRITE_API_UNVERIFIED')
                self.assertEqual(len(writes()),4)
        finally:
            service.shutdown()
            service.server_close()
            worker.join()
