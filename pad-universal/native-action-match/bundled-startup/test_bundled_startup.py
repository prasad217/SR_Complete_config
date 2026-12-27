"""Offline transport and archive tests; never executes PAD or changes a tenant."""
import base64, hashlib, io, json, re, unittest, zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
RUNTIME=HERE.parents[1]/'runtime'
if not RUNTIME.is_dir(): RUNTIME=HERE.parent/'repo'/'pad-universal'/'runtime'
PAGE=HERE/'WorkbookReader.txt'
if not PAGE.is_file(): raise SystemExit('Run build_no_manual_runtime.py first to test the original bundled baseline.')
raw=PAGE.read_bytes()
page=raw.decode('ascii').replace('\r\n','\n')
old=(HERE/'source-WorkbookReader.txt').read_text()
m=json.loads((HERE/'bundled-manifest.json').read_text())
def hash_bytes(b): return hashlib.sha256(b).hexdigest()
actions=re.findall(r"^\s*Scripting\.RunPowershellScript\.RunScript Script: \$'''([\s\S]*?)''' ScriptOutput=> (\w+)$",page,re.M)
def decode(s):
    return re.sub(r"\\([\\'\"])",r"\1",s).replace("%%","%")
chunks=[decode(s) for s,name in actions if name=='InstallResult']
parts=[base64.b64decode(re.search(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",s)[1],validate=True) for s in chunks]
payload=b''.join(parts)
def verify_archive(data):
    if len(data)!=m['archiveBytes'] or hash_bytes(data)!=m['archiveSha256']:
        raise ValueError('archive hash')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sorted(z.namelist())!=sorted(m['runtimeSha256']): raise ValueError('archive names')
        files={n:z.read(n) for n in z.namelist()}
    if any(hash_bytes(v)!=m['runtimeSha256'][k] for k,v in files.items()): raise ValueError('file hash')
    return files
class BundledStartup(unittest.TestCase):
    def test_picker_first_only(self):
        self.assertTrue(page.startswith('Display.SelectFileDialog.SelectFile'))
        self.assertEqual(page.count('Display.SelectFileDialog.SelectFile'),1)
        self.assertNotIn('RuntimeSourceFile',page)
        self.assertNotIn('RuntimeButton',page)
        self.assertNotIn('First use only: choose',page)
    def test_native_action_shape(self):
        self.assertEqual(len(actions),m['chunkCount']+3)
        self.assertNotIn('ScriptError=>',page)
        self.assertTrue(all(len(s)<12000 for s in chunks))
        self.assertTrue(raw.count(b'\n')==raw.count(b'\r\n'))
        self.assertEqual(len(raw),m['pageBytes'])
    def test_exact_chunk_order_and_guard(self):
        self.assertEqual(len(chunks),m['chunkCount'])
        self.assertEqual([len(p) for p in parts],m['chunkSizes'])
        for i,script in enumerate(chunks):
            self.assertIn(f'part-{i:03d}.bin',script)
            self.assertIn('%InstallToken%',script)
        self.assertEqual(page.count("IF InstallResult = $'''''' THEN"),len(chunks))
        self.assertEqual(page.count("IF InstallStatus['status'] <> $'''READY''' THEN"),len(chunks))
    def test_all_runtime_files_exact(self):
        files=verify_archive(payload)
        self.assertEqual(m['runtimeSha256'],json.loads((RUNTIME/'SHA256SUMS.json').read_text()))
        for name, data in files.items():
            self.assertEqual(data,(RUNTIME/name).read_bytes())
    def test_corrupted_archive_rejected(self):
        bad=bytearray(payload); bad[100]^=1
        for data in (bad,payload[:-1],b''.join(parts[::-1])):
            with self.assertRaises(ValueError): verify_archive(data)
    def test_existing_bootstrap_unchanged(self):
        self.assertEqual(page[page.index('SET BootJson TO'):],old[old.index('SET BootJson TO'):])
    def test_installer_checks_before_runtime_write(self):
        final=decode([s for s,name in actions if name=='RuntimeCheck'][-1])
        self.assertIn(m['archiveSha256'],final)
        self.assertLess(final.index('Embedded runtime hash differs'),final.index('CreateDirectory($runtime)'))
        self.assertIn('Refusing to overwrite differing runtime',final)
        self.assertIn('[IO.FileMode]::CreateNew',final)
        self.assertIn('[IO.File]::Move($temp,$dest)',final)
        self.assertIn('Installed runtime hash differs',final)
        self.assertNotIn('Invoke-WebRequest',final)
        self.assertNotIn('Invoke-Expression',final)
if __name__=='__main__': unittest.main(verbosity=2)
