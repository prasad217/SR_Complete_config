"""Browser test of the actual generated HTML using a simulated local PAD receiver.
The PowerShell TCP listener itself is not executed by this test."""
import json, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
HTML=(HERE/'direct-selector-test.html').read_bytes()
class Handler(BaseHTTPRequestHandler):
    calls=[];reject=False
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path!='/run/test':self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(HTML)
    def do_POST(self):
        b=json.loads(self.rfile.read(int(self.headers['content-length'])))
        Handler.calls.append((self.path,self.headers.get('Origin'),b))
        r={'ok':not Handler.reject,'message':'Invalid settings' if Handler.reject else ''}
        self.send_response(400 if Handler.reject else 200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(r).encode())
class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        threading.Thread(target=cls.server.serve_forever,daemon=True).start()
        cls.origin='http://127.0.0.1:'+str(cls.server.server_port)
        cls.p=sync_playwright().start();cls.browser=cls.p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    @classmethod
    def tearDownClass(cls): cls.browser.close();cls.p.stop();cls.server.shutdown();cls.server.server_close()
    def setUp(self):
        Handler.calls=[];Handler.reject=False;self.page=self.browser.new_page(viewport={'width':1366,'height':768})
        self.page.goto(self.origin+'/run/test')
    def tearDown(self):self.page.close()
    def ready(self):
        self.page.locator('input[value="job_specific_questions"]').check()
        self.page.locator('#tenantId').fill('tenant123')
        self.page.locator('#visibleLabel').fill('Example - Test (tenant123)')
        self.page.locator('#confirmed').check();self.page.locator('#authorized').check()
    def test_blank_and_ok(self):
        self.assertTrue(self.page.locator('#download').is_disabled())
        self.assertEqual(self.page.locator('input[name=module]:checked').count(),0)
        self.ready();self.assertTrue(self.page.locator('#download').is_enabled())
        self.page.screenshot(path=str(HERE/'selector-preview.png'))
        self.assertEqual(self.page.locator('#download').text_content(),'OK - Continue')
        self.page.locator('#download').click()
        self.page.wait_for_function("document.getElementById('feedback').textContent.includes('Selection accepted')")
        self.assertEqual(len(Handler.calls),1)
        path,origin,body=Handler.calls[0]
        self.assertEqual(path,'/run/test');self.assertEqual(origin,self.origin)
        self.assertEqual(body['modules'],['job_specific_questions'])
        self.assertEqual(body['mode'],'Analyze');self.assertEqual(body['tenantId'],'tenant123')
        self.assertTrue(self.page.locator('#download').is_disabled())
    def test_cancel(self):
        self.page.locator('#cancel').click()
        self.page.wait_for_function("document.getElementById('feedback').textContent.includes('Run cancelled')")
        self.assertEqual(Handler.calls[0][2],{'cancel':True})
    def test_error_retry(self):
        Handler.reject=True;self.ready();self.page.locator('#download').click()
        self.page.wait_for_function("document.getElementById('feedback').textContent.includes('Invalid settings')")
        self.assertTrue(self.page.locator('#download').is_enabled())
        Handler.reject=False;self.page.locator('#download').click()
        self.page.wait_for_function("document.getElementById('feedback').textContent.includes('Selection accepted')")
        self.assertEqual(len(Handler.calls),2)
if __name__=='__main__':unittest.main(verbosity=2)
