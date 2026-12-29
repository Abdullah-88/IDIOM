#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
pkg=Path(sys.argv[1]).resolve();src=Path(sys.argv[2]).resolve();out=Path(sys.argv[3]).resolve();out.mkdir(parents=True,exist_ok=True)
env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k!='PYTHONPATH'};rows=[]
def run(args):return subprocess.run(list(map(str,args)),cwd=out,env=env,capture_output=True,timeout=120)
def good(args):
 z=run(args);assert z.returncode==0,(z.returncode,z.stdout,z.stderr);return z
for fmt in ('tar','deb'):
 dest=out/fmt;dest.mkdir();good(['tar','xf',next(pkg.glob('*.tar.gz')),'-C',dest] if fmt=='tar' else ['dpkg-deb','-x',next(pkg.glob('*.deb')),dest]);c=dest/('bin/idiom' if fmt=='tar' else 'usr/bin/idiom')
 def check(name,fn):
  try:fn();rows.append(dict(format=fmt,case=name,passed=True))
  except Exception as e:rows.append(dict(format=fmt,case=name,passed=False,error=repr(e)))
  print(rows[-1],flush=True)
 def version():assert b'R56-native-multi-experimental' in good([c,'version']).stdout
 def doctor():assert b'doctor: OK' in good([c,'doctor']).stdout
 def execute():assert good([c,'run','--ownership-required',src/'two.idiom']).stdout==b'start\n0\n0\nafter0\n-1\n0\nafter1\ndone\n'
 def report():
  p=out/(fmt+'.json');good([c,'semantic','--resource-cfg-check',src/'two.idiom',p]);j=json.loads(p.read_text());assert j['executable_admission'] and len(j['cfg']['call_phases'])==2
 def fence():
  p=out/(fmt+'-reject.c');p.write_text('sentinel');z=run([c,'emit','--ownership-required',src/'nine.idiom',p]);assert z.returncode!=0 and p.read_text()=='sentinel'
 for name,fn in [('version',version),('doctor',doctor),('strict execution',execute),('CFG certificate',report),('negative output preservation',fence)]:check(name,fn)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
