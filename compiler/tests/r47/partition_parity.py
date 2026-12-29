#!/usr/bin/env python3
"""Compare resource-flow evidence and diagnostics before/after routine-local scratch allocation."""
import json, os, subprocess, sys
from pathlib import Path
R=Path(__file__).resolve().parents[2]; old,new=map(lambda s:Path(s).resolve(),sys.argv[1:3]); out=Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
def check(n,bad=False):
    src=out/f'partition-{n}-{int(bad)}.idiom'; lines=['module PartitionProbe contains']
    for i in range(n):
        lines += [f'    routine file{i} of type action implements','        attempt',f'            create f{i} of type FileResource set to read resource open at "/dev/zero"',f'            show read resource byte at f{i}',f'            show read resource close at f{i}']
        if bad and i==n-1:lines+=[f'            show read resource byte at f{i}']
        lines+=[f'        recover taking err{i} of type FileResourceFailure then','            verify false']
    lines+=['    routine main of type action implements','        show 0'];src.write_text('\n'.join(lines)+'\n')
    answers=[]
    for k,c in enumerate((old,new)):
        dest=out/f'{src.stem}-{k}.json';dest.write_text('sentinel\n');p=subprocess.run([str(c),'semantic','--ownership-required',str(src),str(dest)],env=env,capture_output=True,timeout=90);answers.append((p.returncode,p.stdout,p.stderr,dest.read_bytes()))
    same=answers[0]==answers[1]; expected=(answers[1][0]!=0 and b'E6R-OWN002' in answers[1][2] and answers[1][3]==b'sentinel\n') if bad else answers[1][0]==0
    row={'routines':n,'negative':bad,'parity':same,'expected':expected,'passed':same and expected,'diagnostic':answers[1][2].decode()}; rows.append(row);print(row,flush=True)
for n in [1,4,12,24]:
    check(n);check(n,True)
(out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows)
