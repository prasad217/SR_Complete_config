"""Create readable HTML and build the compact, embedded HTML transport for PAD."""
from pathlib import Path
import re, gzip, base64, hashlib
HERE=Path(__file__).resolve().parent
RUNTIME=HERE.parents[1]/'runtime'
if not RUNTIME.is_dir(): RUNTIME=HERE.parent/'repo'/'pad-universal'/'runtime'
source=(RUNTIME/'operation-selector.html').read_text(encoding='utf-8')
template=(HERE/'page-function.ps1').read_text(encoding='ascii')
head=source[:source.index('<body>')]
spec=source[source.index('const modules=['):source.index('const $=id=>')]
styling=re.search(r"\$head=\$head.Replace\('</style>','(.*?)'\)",template)[1]
head=head.replace('</style>',styling)
body=template.split("$body=@'\n",1)[1].split("\n'@",1)[0]
js=template.split("$js=@'\n",1)[1].split("\n'@",1)[0]
html=head+body+'\n'+spec+'\n'+js
data=html.encode('utf-8')
(HERE/'operation-selector.html').write_bytes(data)
packed=base64.b64encode(gzip.compress(data,compresslevel=9,mtime=0)).decode('ascii')
# Only HTML is compressed, NOT the PowerShell receiver. It is inert until served to the browser.
helper=f"""# Embedded original selection webpage (gzip-compressed HTML asset, no executable PowerShell payload).
function Get-SRDirectWebPage([string]$Path) {{
    $bytes=[Convert]::FromBase64String('{packed}')
    $mem=[IO.MemoryStream]::new($bytes,$false)
    $zip=[IO.Compression.GZipStream]::new($mem,[IO.Compression.CompressionMode]::Decompress)
    $reader=[IO.StreamReader]::new($zip,[Text.Encoding]::UTF8)
    try{{$html=$reader.ReadToEnd();if($html.Length -gt 32768){{throw 'Embedded selection page exceeds limit.'}};return $html}}finally{{$reader.Dispose();$mem.Dispose()}}
}}
"""
receiver=(HERE/'receiver.ps1').read_text(encoding='ascii')
receiver='\n'.join(line for line in receiver.splitlines() if not line.lstrip().startswith('#'))+'\n'
(HERE/'direct-selector.ps1').write_text(helper+receiver,encoding='ascii')
print(f'HTML: {len(data)} bytes; gzip base64: {len(packed)} chars; SHA-256: {hashlib.sha256(data).hexdigest()}')
