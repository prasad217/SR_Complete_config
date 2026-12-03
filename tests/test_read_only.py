"""Strict read-only regression tests; all tenant traffic is synthetic."""
import http.client,json,threading,unittest
from catalog import Catalog,Problem
from engine import Workspace,ReadOnlyTransport
from assistant import Assistant
from server import Server
C=Catalog()
class ReadOnlyTests(unittest.TestCase):
    def test_all_customer_writes_rejected_before_inputs_or_network(self):
        w=Workspace(C,read_only=True);count=0
        for op in C.operations.values():
            if op['executable'] and op['write']:
                with self.subTest(operation=op['id']):
                    with self.assertRaises(Problem) as error:w.prepare({'operation_id':op['id']})
                    self.assertEqual(error.exception.code,'READ_ONLY')
                count+=1
        self.assertEqual(count,136);self.assertFalse(w.plans)
    def test_enable_and_forged_apply_blocked(self):
        w=Workspace(C,read_only=True)
        for call in [lambda:w.set_writes(True),lambda:w.apply({'plan_id':'forged','confirmed':True,'confirmation':'APPLY'})]:
            with self.assertRaises(Problem) as error:call()
            self.assertEqual(error.exception.code,'READ_ONLY')
        self.assertFalse(w.set_writes(False)['writes'])
    def test_transport_blocks_every_non_get_and_body(self):
        class Client:
            def __init__(self):self.calls=[]
            def request(self,*args):self.calls.append(args);return {'status':200}
        client=Client();t=ReadOnlyTransport(client)
        for method in ['POST','PUT','PATCH','DELETE','HEAD','OPTIONS','get']:
            with self.subTest(method=method):
                with self.assertRaises(Problem):t.request(method,'/jobs')
        with self.assertRaises(Problem):t.request('GET','/jobs',body=b'body')
        self.assertFalse(client.calls);self.assertEqual(t.request('GET','/jobs')['status'],200);self.assertEqual(len(client.calls),1)
    def test_chat_blocks_creation_and_reads_work(self):
        w=Workspace(C,read_only=True);a=Assistant(w)
        self.assertTrue(a.respond('Create a job field with label Blocked Bonus')['reply']['blocked'])
        self.assertEqual(len(w.field_search('job','Blocked Bonus')['exact_matches']),0)
        self.assertEqual(len(w.field_search('job','Salary')['exact_matches']),1)
    def test_reconnect_preserves_lock(self):
        w=Workspace(C,read_only=True);w.connect({'mode':'demo'})
        self.assertTrue(w.status()['read_only']);self.assertIsInstance(w.client,ReadOnlyTransport)
        with self.assertRaises(Problem):w.set_writes(True)
    def test_oauth_creation_blocked_before_transport(self):
        w=Workspace(C,read_only=True)
        with self.assertRaises(Problem) as error:w.connect({'auth_type':'oauth_client','client_id':'sample','secret':'sample'},factory=lambda _:self.fail('No network should be reached'))
        self.assertEqual(error.exception.code,'READ_ONLY')
    def test_http_lock_cannot_be_overridden(self):
        server=Server(('127.0.0.1',0),catalog=C,read_only=True);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            conn=http.client.HTTPConnection('127.0.0.1',server.server_address[1]);conn.request('GET','/api/session');response=conn.getresponse();cookie=response.getheader('Set-Cookie').split(';')[0];data=json.loads(response.read());self.assertTrue(data['read_only'])
            headers={'Cookie':cookie,'X-SR-CSRF':data['csrf'],'Content-Type':'application/json'}
            for path,body in [('/api/writes',{'enabled':True}),('/api/apply',{'plan_id':'forged'}),('/api/prepare',{'operation_id':'configuration:configuration.job-properties.create'})]:
                conn.request('POST',path,json.dumps(body),headers);response=conn.getresponse();self.assertEqual(response.status,403);self.assertEqual(json.loads(response.read())['code'],'READ_ONLY')
            conn.close()
        finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main()
