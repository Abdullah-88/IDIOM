"""Check final Clang-built compiler against the GCC-built compiler's saved corpus outputs."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,json,tempfile,hashlib
from .language_screen import call
from .__main__ import ROOT,select

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--compiler',choices=['gcc','clang'],default='clang');p.add_argument('--baseline',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe,_=select(a.build,a.compiler);rows=json.loads(a.baseline.read_text())
    def one(r):
        raw=(ROOT/r['case']).read_bytes();assert hashlib.sha256(raw).hexdigest()==r['source_sha256'];
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);src=d/'input.idiom';dst=d/'output.c';src.write_bytes(raw);dst.write_bytes(b'KEEP\n');q=call([exe,src,dst],d);h=hashlib.sha256(dst.read_bytes()).hexdigest();return {'case':r['case'],'same':q==r['native'] and h==r['native_sha256'],'actual':q,'sha256':h}
    with ThreadPoolExecutor(max_workers=3) as pool:result=list(pool.map(one,rows))
    a.output.write_text(json.dumps(result,indent=2)+'\n');print(len(result),sum(r['same'] for r in result));assert all(r['same'] for r in result)
if __name__=='__main__':main()
