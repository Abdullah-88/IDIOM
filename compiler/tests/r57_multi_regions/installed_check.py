#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
pkg=Path(sys.argv[1]).resolve();fixtures=Path(sys.argv[2]).resolve();out=Path(sys.argv[3]).resolve();out.mkdir(parents=True,exist_ok=True)
env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k!='PYTHONPATH'};rows=[]
def good(args):
 z=subprocess.run(list(map(str,args)),cwd=out,env=env,capture_output=True,timeout=120);assert z.returncode==0,(z.stdout,z.stderr);return z
for fmt in ('tar','deb'):
 dest=out/fmt;dest.mkdir();good(['tar','xf',next(pkg.glob('*.tar.gz')),'-C',dest] if fmt=='tar' else ['dpkg-deb','-x',next(pkg.glob('*.deb')),dest]);prefix=dest if fmt=='tar' else dest/'usr';c=prefix/'bin/idiom'
 def check(name,fn):
  try:fn();rows.append(dict(format=fmt,case=name,passed=True))
  except Exception as e:rows.append(dict(format=fmt,case=name,passed=False,error=repr(e)))
  print(rows[-1],flush=True)
 def version():assert b'R57-multi-region-preview' in good([c,'version']).stdout
 def doctor():assert b'doctor: OK' in good([c,'doctor']).stdout
 def execute():assert good([c,'run','--ownership-required',fixtures/'2owners-2regions.idiom']).stdout==b'start\n0\n0\n0\n0\nafter0\n0\n0\n0\n0\nafter1\ndone\n'
 def eight():assert good([c,'run','--ownership-required',fixtures/'2owners-8regions.idiom']).stdout==('start\n'+''.join('0\n'*4+f'after{i}\n' for i in range(8))+'done\n').encode()
 def report():
  p=out/(fmt+'.json');good([c,'semantic','--resource-cfg-check',fixtures/'2owners-2regions.idiom',p]);j=json.loads(p.read_text());assert j['executable_admission'] and len(j['cfg']['call_phases'])==2
 def fence():
  p=out/(fmt+'-reject.c');p.write_text('sentinel');z=subprocess.run([str(c),'emit','--ownership-required',str(fixtures/'duplicate.idiom'),str(p)],cwd=out,env=env,capture_output=True,timeout=120);assert z.returncode==2 and p.read_text()=='sentinel'
 def result():
  r=Path(__file__).resolve().parents[1]/'r57_resource_result';d=out/(fmt+'-result');good(['gcc','-D_POSIX_C_SOURCE=200809L','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-I',prefix/'share/idiom/runtime','-I',r,r/'driver.c','-o',d]);assert b'PASS 480' in good([d]).stdout
 for name,fn in [('version',version),('doctor',doctor),('two regions',execute),('eight regions',eight),('CFG certificate',report),('duplicate rejection',fence),('installed result ABI',result)]:check(name,fn)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
