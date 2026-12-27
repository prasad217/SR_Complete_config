"""Offline exact PAD transport and selector transformation checks."""
from pathlib import Path
import hashlib, json, re, unittest
HERE=Path(__file__).resolve().parent
BUNDLE=HERE.parent/'bundled-startup'
if not BUNDLE.is_dir(): BUNDLE=HERE.parent/'no-manual-runtime'
RUNTIME=HERE.parents[1]/'runtime'
if not RUNTIME.is_dir():RUNTIME=HERE.parent/'repo'/'pad-universal'/'runtime'
PAGE=HERE/'WorkbookReader.txt'
if not PAGE.is_file():raise SystemExit('Run build_direct_selector.py first to test this historical candidate.')
page=PAGE.read_text(encoding='ascii')
base=(BUNDLE/'WorkbookReader.txt').read_text(encoding='ascii')
helper=(HERE/'direct-selector.ps1').read_text(encoding='ascii')
manifest=json.loads((HERE/'direct-selector-manifest.json').read_text())
def escape(s):return s.replace('\\','\\\\').replace("'", "\\'").replace('"','\\"').replace('%','%%')
def transformed_html():
    html=(RUNTIME/'operation-selector.html').read_text(encoding='utf-8')
    html=html[:html.index("document.addEventListener('input',update);document.addEventListener('change',update);")]
    # Extract actual single-quoted Replace operands from the PowerShell source.
    for a,b in re.findall(r"\.Replace\('((?:[^']|'')*)','((?:[^']|'')*)'\)",helper):
        a=a.replace("''","'");b=b.replace("''","'")
        html=html.replace(a,b)
    js=helper.split("return $html+@'\n",1)[1].split("\n'@",1)[0]
    return html+js
class DirectSelector(unittest.TestCase):
    def test_exact_only_bootstrap_changed(self):
        self.assertEqual(page.replace(escape(helper)+'\n','',1).replace('$settings=Show-SRDirectSettings $book;','$settings=Show-SRSettings $book;',1),base)
    def test_no_legacy_file_handoff(self):
        self.assertEqual(page.count('Display.SelectFileDialog.SelectFile'),1)
        for text in ['Choose downloaded SR selection JSON','Download run selection','Import operation selection']:
            self.assertNotIn(text,transformed_html())
        self.assertIn('OK - Continue',transformed_html())
        self.assertNotIn('URL.createObjectURL',transformed_html())
    def test_loopback_security(self):
        for guard in ('[Net.IPAddress]::Loopback,0','[Guid]::NewGuid()',"$headers['host'] -cne $Authority","$headers['origin'] -cne ('http://'+$Authority)","$path -cne $Route","$length -gt 16384","$watch.Elapsed.TotalSeconds -gt 5","$listener.Stop()", "frame-ancestors 'none'"):
            self.assertIn(guard,helper)
        self.assertNotIn('0.0.0.0',helper)
        self.assertNotIn('Access-Control-Allow-Origin',helper)
        self.assertNotIn('smartrecruiters.com',helper)
    def test_validation_and_fallback(self):
        self.assertIn('return New-SRRunSettings $j.modules',helper)
        self.assertIn('if(!$j.confirmed -or !$j.authorized',helper)
        self.assertIn("$script:SRSelectorPath=$null",helper)
        self.assertIn("try{return Show-SRSettings $Book}",helper)
        self.assertIn('Save-SRCheckpoint $frame',page)
    def test_manifest(self):
        self.assertEqual(hashlib.sha256(PAGE.read_bytes()).hexdigest(),manifest['pageSha256'])
        self.assertEqual(PAGE.stat().st_size,manifest['pageBytes'])
        self.assertLess(manifest['decodedBootstrapChars'],17541)
if __name__=='__main__':
    (HERE/'direct-selector-test.html').write_text(transformed_html(),encoding='utf-8')
    unittest.main(verbosity=2)
