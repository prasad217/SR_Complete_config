import unittest, re, json, hashlib, subprocess, sys
from pathlib import Path
from build_full_page import ROOT,RUNTIME,FOOTER
class FullPage(unittest.TestCase):
 def page(self,name):
  raw=(ROOT/name).read_bytes()
  self.assertTrue(raw.isascii())
  self.assertFalse(raw.startswith(b'\xef\xbb\xbf'))
  self.assertNotIn(b'\n',raw.replace(b'\r\n',b''))
  text=raw.decode().replace('\r\n','\n')
  body,footer=text.split('# [ControlRepository][PowerAutomateDesktop]\n',1)
  self.assertEqual(json.loads(footer)['ControlRepositorySymbols'],[])
  self.assertEqual(json.loads(json.loads(footer)['ImageRepositorySymbol']['Repository'])['Version'],1)
  return body
 def test_ascii_and_footer(self):
  for n in ['MAIN_FULL_PAGE.txt','00_PASTE_SMOKE.txt','01_POWERSHELL_SMOKE.txt']: self.page(n)
 def test_nesting(self):
  body=self.page('MAIN_FULL_PAGE.txt')
  stack=[]
  for line in body.splitlines():
   line=line.strip()
   if line.startswith('IF '):stack.append('IF')
   elif line.startswith('LOOP '):stack.append('LOOP')
   elif line=='END':self.assertTrue(stack);stack.pop()
   elif line=='EXIT LOOP':self.assertIn('LOOP',stack)
  self.assertFalse(stack)
 def test_two_loader_equivalence(self):
  body=self.page('MAIN_FULL_PAGE.txt')
  scripts=re.findall(r"Scripting\.RunPowershellScript Script: \$'''(.*?)''' ScriptOutput=> ControlJson ScriptError=> ScriptError",body)
  self.assertEqual(len(scripts),2)
  for text,n in zip(scripts,['01_START.ps1.txt','02_STEP.ps1.txt']):
   decoded=re.sub(r"\\([\\'\"])",r"\1",text)
   self.assertEqual(decoded,'; '.join((ROOT/n).read_text().strip().splitlines()))
   self.assertIn(hashlib.sha256((RUNTIME/'NativeOneFlow.ps1').read_bytes()).hexdigest(),decoded)
 def test_single_main_control_flow(self):
  body=self.page('MAIN_FULL_PAGE.txt')
  self.assertNotIn('CALL ',body)
  self.assertEqual(body.count('WebAutomation.ExecuteJavascript'),1)
  self.assertEqual(body.count('Scripting.RunPowershellScript'),2)
  self.assertLess(body.index("IF Control['status'] <> $'''READY'''"),body.index('WebAutomation.LaunchChrome'))
  self.assertLess(body.index('SET BrowserScript TO'),body.index('WebAutomation.ExecuteJavascript'))
  self.assertIn("IF Control['status'] = $'''READY''' THEN",body)
  self.assertIn('Processing safety boundary reached',body)
 def test_bounded_size(self):
  self.assertLess((ROOT/'MAIN_FULL_PAGE.txt').stat().st_size,4096)
 def test_reproducibility(self):
  names=['MAIN_FULL_PAGE.txt','00_PASTE_SMOKE.txt','01_POWERSHELL_SMOKE.txt']
  before=[(ROOT/n).read_bytes() for n in names]
  subprocess.run([sys.executable,str(ROOT/'build_full_page.py')],check=True,capture_output=True)
  self.assertEqual(before,[(ROOT/n).read_bytes() for n in names])
if __name__=='__main__':unittest.main(verbosity=2)
