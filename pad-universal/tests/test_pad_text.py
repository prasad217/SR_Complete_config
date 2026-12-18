import unittest,sys
from pathlib import Path
from pad_text import literal,literals,mask
root=Path(__file__).resolve().parents[1]
class ClipboardTests(unittest.TestCase):
 def test_all_literal_characters_round_trip(self):
  for value in ["a'b",'a"b',r'C:\path\test',"'''",'100% %% %FrameB64%',"Ω ₹\nline\r\ntwo",'']:
   self.assertEqual(list(literals(literal(value)))[0][2],value)
 def test_legacy_unescaped_quote_is_rejected(self):
  with self.assertRaises(ValueError):list(literals("$'''function f(){return 'unsafe';}'''"))
 def test_unterminated_literal_rejected(self):
  with self.assertRaises(ValueError):list(literals("$'''unfinished"))
 def test_only_approved_transports_are_interpolated(self):
  import re
  for page in (root/'pad').glob('*.txt'):
   s=page.read_text(encoding='utf-8-sig')
   for m in re.finditer(r'%([^%\r\n]+)%',s.replace('%%','')):self.assertIn(m[1],['FrameB64','TickB64','RequestB64','ResponseB64','StatusText','RunFolder'])
 def test_pages_have_balanced_blocks_and_known_actions(self):
  prefixes=('CALL ','SET ','IF ','ELSE','END','LOOP ','EXIT ','WAIT ','WebAutomation.LaunchChrome.AttachToChromeByUrl ','WebAutomation.GoToWebPage.GoToWebPage ','WebAutomation.ExecuteJavascript ','Scripting.RunPowershellScript ','Variables.ConvertJsonToCustomObject ','Display.ShowMessageDialog.ShowMessage ')
  for page in (root/'pad').glob('*.txt'):
   stack=[]
   for line in mask(page.read_text(encoding='utf-8-sig')).splitlines():
    x=line.strip()
    if not x:continue
    self.assertTrue(x.startswith(prefixes),(page.name,x))
    if x.startswith(('IF ','LOOP ')):stack.append(x.split()[0])
    elif x=='ELSE':self.assertTrue(stack and stack[-1]=='IF')
    elif x=='END':self.assertTrue(stack);stack.pop()
   self.assertEqual(stack,[])
 def test_empty_repository_footer_is_present(self):
  import json
  for page in (root/'pad').glob('*.txt'):
   s=page.read_text(encoding='utf-8-sig');data=json.loads(s.split('# [ControlRepository][PowerAutomateDesktop]',1)[1]);self.assertEqual(data['ControlRepositorySymbols'],[]);self.assertEqual(json.loads(data['ImageRepositorySymbol']['Repository'])['Version'],1)
 def test_pages_use_windows_line_endings(self):
  for page in (root/'pad').glob('*.txt'):
   b=page.read_bytes();self.assertIn(b'\r\n',b);self.assertNotIn(b'\n',b.replace(b'\r\n',b''))
if __name__=='__main__':unittest.main()
