"""Replay the historical 864 diagnostic-order cases using final native compilers."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,json,tempfile,hashlib
from test_oracle.stage1.bootstrap_reference import compile_bytes,Rejection
from .language_screen import call
from .__main__ import ROOT,select

def cases():
    m=ROOT/'tests/cases/matrix'
    def decl(n,c):
        f={'valid_branch':'branches','valid_mutable':'assign'}.get(c,c)
        return (m/'matrix_inputs'/(f+'.idiom')).read_text().split('module Flow contains\n')[1].split('    routine main')[0].replace('routine f of','routine '+n+' of')
    for row in json.loads((m/'matrix_expected.json').read_text()):
        a,b,v,pos=row['case'].split('|');defs=[decl('f',a),decl('g',b)];defs.insert(int(pos),'    routine main of type action implements\n        '+('show 1' if v=='valid' else 'show absent')+'\n');raw=('module Flow contains\n'+''.join(defs)).encode();assert hashlib.sha256(raw).hexdigest()==row['source_sha256'];yield row['case'],raw

def one(case,exes):
    name,raw=case
    try:ref=compile_bytes(raw);expected={'exit':0,'stdout':'','stderr':''}
    except Rejection as e:ref=b'KEEP\n';expected={'exit':2,'stdout':'','stderr':e.diagnostic().decode()}
    with tempfile.TemporaryDirectory() as td:
        d=Path(td);src=d/'input.idiom';src.write_bytes(raw);r={'case':name,'expected':expected,'matches':{},'sha256':hashlib.sha256(ref).hexdigest()}
        for tag,exe in exes.items():
            out=d/'output.c';out.write_bytes(b'KEEP\n');q=call([exe,src,out],d);r['matches'][tag]=q==expected and out.read_bytes()==ref
        return r

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exes={cc:select(a.build,cc)[0] for cc in ('gcc','clang')}
    with ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(lambda c:one(c,exes),cases()))
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),{cc:sum(r['matches'][cc] for r in rows) for cc in exes});assert all(all(r['matches'].values()) for r in rows)
if __name__=='__main__':main()
