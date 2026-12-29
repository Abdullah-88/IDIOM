#!/usr/bin/env python3
import json,os,subprocess,sys,tarfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];P=Path(sys.argv[1]);O=Path(sys.argv[2]);O.mkdir(parents=True,exist_ok=True);evidence=O.parent
E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k!='PYTHONPATH'};rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=180,cwd=O)
def ck(n,p,w=None):
 ok=p.returncode==0 and (w is None or p.stdout==w);row=dict(case=n,passed=ok,rc=p.returncode,stdout=p.stdout.decode(errors='replace')[:400],stderr=p.stderr.decode(errors='replace')[:400]);rows.append(row);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(row,flush=True);assert ok,row
for kind in ('tar','deb'):
 target=O/kind;target.mkdir()
 if kind=='tar':
  with tarfile.open(next(P.glob('*.tar.gz'))) as f:f.extractall(target,filter='data')
 else:subprocess.run(['dpkg-deb','-x',str(next(P.glob('*.deb'))),str(target)],check=True);target=target/'usr'
 C=target/'bin/idiom';ck(kind+' version',run(C,'version'),b'IDIOM 1.0-dev R53-overlap-coexistence-preview\n');ck(kind+' doctor',run(C,'doctor'))
 for name,src,argv,w in [('overlap',evidence/'overlap-gcc/live.idiom',[],b'0\n0\n5\n'),('civil',R/'tests/r53/leap_civil.idiom',[evidence/'civil-final/34-positive.tzif','78796800'],b'1972\n6\n30\n23\n59\n60\n')]:
  f=O/(kind+'-'+name+'.idiom');f.write_bytes(src.read_bytes());ck(kind+' '+name,run(C,'run','--ownership-required',f,'--',*argv),w)
