"""Verify embedded HTML, PAD transport and server validation contracts without Windows/PAD."""
from pathlib import Path
import base64,gzip,hashlib,json,re,unittest
HERE=Path(__file__).resolve().parent
BUNDLE=HERE.parent/'bundled-startup'
if not BUNDLE.is_dir(): BUNDLE=HERE.parent/'no-manual-runtime'
PAGE=HERE.parent/'pages'/'WorkbookReader.txt'
if not PAGE.is_file():PAGE=HERE/'WorkbookReader.txt'
page=PAGE.read_text(encoding='ascii')
base=(BUNDLE/'WorkbookReader.txt').read_text(encoding='ascii')
helper=(HERE/'direct-selector.ps1').read_text(encoding='ascii')
html=(HERE/'operation-selector.html').read_bytes()
manifest=json.loads((HERE/'direct-selector-manifest.json').read_text())
def escape(s):return s.replace('\\','\\\\').replace("'", "\\'").replace('"','\\"').replace('%','%%')
class SimplifiedSelector(unittest.TestCase):
    def test_exact_only_bootstrap_changed(self):
        clean=page[:page.index('WebAutomation.LaunchChrome.')]+page[page.index('SET BootJson TO'):]
        clean=''.join(l for l in clean.splitlines(True) if 'Restart with tenant ID.' not in l)
        self.assertIn(escape((HERE/'detect.js').read_text().strip()),page)
        self.assertIn('%DetectedBanner%',page)
        self.assertIn("$j.modules -contains 'access_groups' -and !$tenant",helper)
        self.assertEqual(clean.replace(escape(helper).replace('%%DetectedBanner%%','%DetectedBanner%')+'\n','',1).replace('$settings=Show-SRDirectSettings $book;','$settings=Show-SRSettings $book;',1),base)
    def test_page_asset_identical(self):
        m=re.search(r"\$bytes=\[Convert\]::FromBase64String\('([A-Za-z0-9+/=]+)'\)",helper)
        self.assertEqual(gzip.decompress(base64.b64decode(m[1],validate=True)),html)
    def test_no_dialog_or_extra_fields(self):
        self.assertEqual(page.count('Display.SelectFileDialog.SelectFile'),1)
        for text in ['Choose downloaded SR selection JSON','Download run selection','Advanced workbook settings','type="checkbox"','type=\'checkbox\'','id="confirmed"','id="authorized"','id="visibleLabel"','id="tenantId"']:
            self.assertNotIn(text,html.decode())
        self.assertIn('OK - Continue',html.decode())
        self.assertIn('id="tenant"',html.decode())
    def test_loopback_and_approval_guards_unchanged(self):
        prior=(HERE.parent/'direct-selector'/'direct-selector.ps1').read_text()
        a=prior[prior.index('function Read-SRDirectRequest'):prior.index('function Convert-SRDirectSelection')]
        b=helper[helper.index('function Read-SRDirectRequest'):helper.index('function Convert-SRDirectSelection')]
        self.assertEqual('\n'.join(l.strip() for l in a.splitlines() if not l.lstrip().startswith('#')),b.rstrip('\n'))
        for sentinel in ('[Net.IPAddress]::Loopback,0',"$headers['host'] -cne $Authority","$headers['origin'] -cne ('http://'+$Authority)","$path -cne $Route","$length -gt 16384","$listener.Stop()"):
            self.assertIn(sentinel,helper)
        self.assertIn('Save-SRCheckpoint $frame',page)
    def test_binding_and_defaults(self):
        self.assertIn("$j.intent -cne 'AUTHORIZED_TARGET_AND_INTEGRATION'",helper)
        self.assertIn("return New-SRRunSettings $j.modules $j.mode $tenant $label $true $true 'AUTO' $false 0",helper)
        self.assertIn("$tenant=$Matches[1];$label=$value",helper)
        self.assertIn("elseif($value -cmatch '^[A-Za-z0-9_-]{3,100}$'){$tenant=$value}",helper)
        self.assertIn("$value.Length -le 180",helper)
    def test_manifest(self):
        self.assertEqual(hashlib.sha256(PAGE.read_bytes()).hexdigest(),manifest['pageSha256'])
        self.assertEqual(PAGE.stat().st_size,manifest['pageBytes'])
        self.assertLess(manifest['decodedBootstrapChars']+280,17541)
if __name__=='__main__':unittest.main(verbosity=2)
