"""Offline checks; these are not native PAD parsing or Windows PowerShell execution."""
import unittest,json,re,hashlib,subprocess,tempfile
from pathlib import Path
from pad_text import literals,mask
root=Path(__file__).resolve().parents[1]
class CompactChecks(unittest.TestCase):
 def test_exact_runtime_hashes(self):
  m=json.loads((root/'runtime/SHA256SUMS.json').read_text())
  self.assertEqual(set(m),{'windows.ps1','dashboard.html','operation-selector.html','LibraryLookupEngine.js','DispatchRequest.js'})
  for n,h in m.items():self.assertEqual(hashlib.sha256((root/'runtime'/n).read_bytes()).hexdigest(),h)
  for n in ['windows.ps1','dashboard.html','operation-selector.html']:self.assertEqual((root/'runtime'/n).read_bytes(),(root/'src'/n).read_bytes())
 def test_compact_pages_under_4k(self):
  for p in (root/'pad-compact').glob('*.txt'):
   self.assertLess(p.stat().st_size,4096,p.name)
   b=p.read_bytes();self.assertTrue(b.startswith(b'\xef\xbb\xbf'));self.assertIn(b'\r\n',b);self.assertNotIn(b'\n',b.replace(b'\r\n',b''))
 def test_only_five_pages_exact_main(self):
  self.assertEqual({p.name for p in (root/'pad-compact').glob('*.txt')},{'MAIN.txt','WorkbookReader.txt','LibraryLookupEngine.txt','DispatchRequest.txt','ReportEngine.txt'})
  self.assertEqual((root/'pad-compact/MAIN.txt').read_bytes(),(root/'pad/MAIN.txt').read_bytes())
 def test_complete_footer_blocks(self):
  for p in [*(root/'pad-compact').glob('*.txt'),root/'00_PowerShellSmoke.txt']:
   s=p.read_text(encoding='utf-8-sig');self.assertEqual(s.count('# [ControlRepository][PowerAutomateDesktop]'),1)
   d=json.loads(s.split('# [ControlRepository][PowerAutomateDesktop]')[1]);self.assertEqual(d['ControlRepositorySymbols'],[])
   stack=[]
   for line in mask(s).splitlines():
    t=line.strip()
    if t.startswith(('IF ','LOOP ')):stack.append(t.split()[0])
    elif t=='ELSE':self.assertEqual(stack[-1],'IF')
    elif t=='END':self.assertTrue(stack);stack.pop()
   self.assertFalse(stack,p.name)
 def test_browser_templates_source_equivalent_and_parse(self):
  with tempfile.TemporaryDirectory() as d:
   for n in ['LibraryLookupEngine','DispatchRequest']:
    p=root/'pad'/f'{n}.txt';t=p.read_text(encoding='utf-8-sig')
    expected=[code for a,b,code in literals(t) if t[:a].split('\n')[-1].strip()=='WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript:']
    self.assertEqual(len(expected),1)
    templ=(root/'runtime'/f'{n}.js').read_text()
    self.assertEqual(templ.count('__SR_FRAME_PACKET__'),1)
    self.assertEqual(templ.count('__SR_REQUEST_PACKET__'),int(n=='DispatchRequest'))
    self.assertEqual(templ.replace('__SR_FRAME_PACKET__','%FrameB64%').replace('__SR_REQUEST_PACKET__','%RequestB64%'),expected[0])
    p=Path(d)/f'{n}.js';p.write_text(templ.replace('__SR_FRAME_PACKET__','e30=').replace('__SR_REQUEST_PACKET__','e30='))
    subprocess.run(['node','--check',str(p)],check=True)
 def test_guard_lease_before_dispatch_and_no_eval(self):
  d=(root/'pad-compact/DispatchRequest.txt').read_text(encoding='utf-8-sig')
  self.assertLess(d.index('Enter-SRTenantLock'),d.index('WebAutomation.ExecuteJavascript'))
  self.assertLess(d.index('WebAutomation.ExecuteJavascript'),d.index('Invoke-SRCompleteRequest'))
  self.assertIn('Javascript: DispatchScript',d)
  self.assertIn('Javascript: LibraryScript',(root/'pad-compact/LibraryLookupEngine.txt').read_text(encoding='utf-8-sig'))
  for p in (root/'pad-compact').glob('*.txt'):
   s=p.read_text(encoding='utf-8-sig')
   self.assertNotIn('ExecutionPolicy Bypass',s);self.assertNotIn('Invoke-Expression',s)
   for m in re.finditer(r'%([^%\r\n]+)%',s.replace('%%','')):self.assertIn(m[1],['FrameB64','TickB64','RequestB64','ResponseB64','StatusText','RunFolder'])
 def test_every_compact_ps_has_exact_native_editor_body(self):
  emitted=[]
  for p in (root/'pad-compact').glob('*.txt'):
   t=p.read_text(encoding='utf-8-sig')
   emitted.extend(code for a,b,code in literals(t) if t[:a].split('\n')[-1].strip()=='Scripting.RunPowershellScript Script:')
  editors=[p.read_text() for p in (root/'native-editor').glob('0[1-5]_*.ps1.txt')]
  self.assertEqual(len(emitted),5);self.assertEqual(len(editors),5)
  for code in emitted:
   e=code.replace('%','%%')
   for k in ['FrameB64','TickB64','RequestB64','ResponseB64']:e=e.replace('%%'+k+'%%','%'+k+'%')
   self.assertIn(e,editors)
if __name__=='__main__':unittest.main()
