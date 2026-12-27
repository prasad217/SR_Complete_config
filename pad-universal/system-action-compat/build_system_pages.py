"""Produce PAD compatibility pages by changing only the PowerShell action namespace.

Never change script bodies, other action identifiers, variable references, or guards.
Use on a PAD installation where the native action is registered as System.RunPowershellScript.
"""
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parent
OLD='Scripting.RunPowershellScript'
NEW='System.RunPowershellScript'
def transform(data):
    text=data.decode('utf-8-sig')
    # Match only actual action lines, not text inside an unrelated script.
    matches=re.findall(r'^([ \t]*)Scripting\.RunPowershellScript(?= Script:)',text,re.M)
    text=re.sub(r'^([ \t]*)Scripting\.RunPowershellScript(?= Script:)',lambda m:m[1]+NEW,text,flags=re.M)
    assert OLD not in text
    assert text.isascii()
    return text.replace('\r\n','\n').replace('\n','\r\n').encode('ascii'),len(matches)
def build(compact,one):
    out=ROOT/'pages';out.mkdir(exist_ok=True)
    for n,count in [('MAIN.txt',0),('WorkbookReader.txt',1),('LibraryLookupEngine.txt',1),('DispatchRequest.txt',2),('ReportEngine.txt',1)]:
        result,actual=transform((compact/n).read_bytes());assert actual==count,(n,actual)
        (out/n).write_bytes(result)
    for n,count in [('MAIN_FULL_PAGE.txt',2),('00_PASTE_SMOKE.txt',0),('01_POWERSHELL_SMOKE.txt',1)]:
        result,actual=transform((one/n).read_bytes());assert actual==count,(n,actual)
        (ROOT/n).write_bytes(result)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--compact',type=Path,required=True)
    p.add_argument('--one-flow',type=Path,required=True)
    a=p.parse_args()
    build(a.compact,a.one_flow)
