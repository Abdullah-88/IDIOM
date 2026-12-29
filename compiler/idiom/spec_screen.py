"""Probe historical/design gaps without treating candidate spellings as normative."""
import argparse, json, pathlib, tempfile, hashlib
from .__main__ import ROOT,select,run,FLAGS,BS

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=pathlib.Path,default=ROOT/'build/native');p.add_argument('--output',type=pathlib.Path,required=True);a=p.parse_args()
    exe,_=select(a.build);folder=ROOT/'tests/spec_gaps';rows=[]
    for name,origin in json.loads((folder/'CASES.json').read_text()).items():
        src=folder/(name+'.idiom')
        with tempfile.TemporaryDirectory() as td:
            d=pathlib.Path(td);out=d/'out.c';q=run([exe,src,out],d)
            row={'case':name,'origin':origin,'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'exit':q.returncode,'stderr':q.stderr.decode('utf8','replace'),'output_created':out.exists()}
            if q.returncode==0:
                for cc in ('gcc','clang'):
                    b=run([cc,*FLAGS,'-O0','-I',BS/'user_runtime',out,'-o',d/cc],d);row[cc+'_build']=b.returncode
                    if name in ('positive_control','boolean_list','interpolation','break','continue','nested_list') and b.returncode==0:
                        r=run([d/cc],d);row[cc+'_stdout']=r.stdout.decode();row[cc+'_exit']=r.returncode
            rows.append(row)
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(r['exit']==0 for r in rows),'accepted');assert rows[-1]['case']=='positive_control' and rows[-1]['gcc_stdout']=='7\n' and rows[-1]['clang_stdout']=='7\n'
if __name__=='__main__':main()
