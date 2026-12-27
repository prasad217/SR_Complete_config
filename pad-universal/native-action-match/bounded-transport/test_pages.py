"""Offline structure, literal/size, guard and pinned-runtime checks."""
from pathlib import Path
import hashlib,json,re,sys,unittest
HERE=Path(__file__).resolve().parent
RUNTIME=HERE.parents[1]/'runtime'
if not RUNTIME.is_dir(): RUNTIME=HERE.parent/'repo'/'pad-universal'/'runtime'
PAGES=HERE.parent/'pages'
if not (PAGES/'LibraryLookupEngine.txt').is_file():PAGES=HERE/'pages'
T=(PAGES/'LibraryLookupEngine.txt').read_text()
R=(PAGES/'ReportEngine.txt').read_text()
D=(PAGES/'DispatchRequest.txt').read_text()
def scripts(s):
    return [re.sub(r"\\([\\'\"])",r"\1",m).replace('%%','%') for m in re.findall(r"Scripting\.RunPowershellScript\.RunScript Script: \$'''(.*?)''' ScriptOutput=>",s,re.S)]
class Pages(unittest.TestCase):
    def test_all_page_literals(self):
        sys.path.insert(0,str(RUNTIME.parent/'tests'))
        from pad_text import mask, literals
        for page in [T,R,D]:
            mask(page)
        timeout = D.split('SET PollJson TO ',1)[1]
        self.assertEqual(json.loads(next(literals(timeout))[2])['lastIndex'],-1)
    def test_exact_native_actions(self):
        for s in [T,R,D]:
            self.assertNotIn('ScriptError=>',s)
            self.assertIn('Scripting.RunPowershellScript.RunScript Script:',s)
            self.assertIn('WebAutomation.ExecuteJavascript BrowserInstance: Browser Javascript:',s)
            self.assertIn('ProgressText',s)
    def test_full_workbook_not_a_PAD_input(self):
        self.assertEqual(T.count('%FrameB64%'),1)
        self.assertIn('IF EngineCycle = 1 THEN',T)
        self.assertIn('Expand-SRContext $f',T)
        self.assertNotIn('%FrameB64%',D)
        self.assertNotIn('%TickB64%',R)
        self.assertNotIn('%ResponseB64%',D)
        self.assertIn("transport-context-required.flag",R)
    def test_max_substituted_action_size(self):
        for s in [T,R,D]:
            for code in scripts(s):
                size=len(code)+max(12000 if '%ReceiveInline%' in code or '%ReceiveChunk%' in code else 0,0)
                self.assertLess(size,17541)
    def test_checkpoint_and_write_receipt(self):
        self.assertIn('Save-SRCheckpoint $fresh',T)
        self.assertIn("Enter-SRTenantLock $fresh",T)
        self.assertIn("Invoke-SRProcessTick $b64 $template",R)
        self.assertIn("Enter-SRTenantLock $f",D)
        self.assertIn("Invoke-SRCompleteRequest (ConvertTo-SRB64 $f) $response",D)
        self.assertIn("PendingNonce",D)
        self.assertIn("pending.nonce -cne",D)
        self.assertIn("WAIT 0.2",D)
        self.assertIn("TO 160 STEP 1",D)
    def test_bounded_and_checked_transfer(self):
        self.assertIn('65536.0',T)
        self.assertIn('Staged frame hash differs',T)
        self.assertIn('Frame chunk order differs',T)
        self.assertIn('Incomplete frame upload',T)
        for s in [R,D]:
            for text in [('536870912' if s==R else '67108864'),'12000','Output packet chunk order differs','Incomplete automation response packet','FileMode]::CreateNew']:
                self.assertIn(text,s)
    def test_pinned_runtime(self):
        pins=json.loads((RUNTIME/'SHA256SUMS.json').read_text())
        for name,sha in pins.items():
            self.assertEqual(hashlib.sha256((RUNTIME/name).read_bytes()).hexdigest(),sha)
        for s in [T,R,D]:self.assertIn(pins['windows.ps1'],s)
        self.assertIn(pins['LibraryLookupEngine.js'],T);self.assertIn(pins['dashboard.html'],R);self.assertIn(pins['DispatchRequest.js'],D)
    def test_adapter_wrappers_start_with_native_signature(self):
        for s in [T,D]:self.assertIn('script=(\\"function ExecuteScript() {',s)
if __name__=='__main__':unittest.main(verbosity=2)
