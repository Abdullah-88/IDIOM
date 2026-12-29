#!/usr/bin/env python3
import json,os,subprocess,sys,tarfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];P=Path(sys.argv[1]);O=Path(sys.argv[2]);O.mkdir(parents=True,exist_ok=True)
E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k!='PYTHONPATH'};rows=[]
def ck(n,p,w=None):
 ok=p.returncode==0 and (w is None or p.stdout==w);rows.append(dict(case=n,passed=ok,rc=p.returncode,stdout=p.stdout.decode()[:500],stderr=p.stderr.decode()[:500]));print(n,ok,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert ok,rows[-1]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,timeout=180,cwd=O)
for kind in ('tar','deb'):
 target=O/kind;target.mkdir()
 if kind=='tar':
  with tarfile.open(next(P.glob('*.tar.gz'))) as f:f.extractall(target,filter='data')
 else:subprocess.run(['dpkg-deb','-x',str(next(P.glob('*.deb'))),str(target)],check=True);target=target/'usr'
 C=target/'bin/idiom';ck(kind+' version',run(C,'version'),b'IDIOM 1.0-dev R52-disjoint-coexistence-preview\n');ck(kind+' doctor',run(C,'doctor'))
 # Source examples copied away from the repository; imports come from the installed stdlib.
 for name,src,argv,w in [('historical',R/'tests/r51/historical.idiom',[O.parent/'history/v1-west.tzif'],b'-2670\n'),('leap',R/'tests/r52/leaps.idiom',[O.parent/'leap/expiry-before.tzif','78796800'],b'1\n'),('disjoint',O.parent/'coexist/before.idiom',[],b'0\n5\n')]:
  f=O/(kind+'-'+name+'.idiom');f.write_bytes(src.read_bytes());ck(kind+' '+name,run(C,'run','--ownership-required',f,'--',*argv),w)
