#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
pkg=Path(sys.argv[1]).resolve();channels=Path(sys.argv[2]).resolve();results=Path(sys.argv[3]).resolve();out=Path(sys.argv[4]).resolve();out.mkdir(parents=True,exist_ok=True)
env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k!='PYTHONPATH'};rows=[]
def run(args):return subprocess.run(list(map(str,args)),cwd=out,env=env,capture_output=True,timeout=120)
def good(args):
 z=run(args);assert z.returncode==0,(args,z.stdout,z.stderr);return z
for fmt in ('tar','deb'):
 dest=out/fmt;dest.mkdir();good(['tar','xf',next(pkg.glob('*.tar.gz')),'-C',dest] if fmt=='tar' else ['dpkg-deb','-x',next(pkg.glob('*.deb')),dest]);prefix=dest if fmt=='tar' else dest/'usr';c=prefix/'bin/idiom'
 def check(name,fn):
  try:fn();rows.append(dict(format=fmt,case=name,passed=True))
  except Exception as e:rows.append(dict(format=fmt,case=name,passed=False,error=repr(e)))
  print(rows[-1],flush=True)
 def version():assert b'R58-resource-channel-preview' in good([c,'version']).stdout
 def doctor():assert b'doctor: OK' in good([c,'doctor']).stdout
 def resource():assert good([c,'run','--ownership-required',results/'explicit.idiom']).stdout==b'start\n0\n0\ndone\n'
 def resourcefail():assert good([c,'run','--ownership-required',results/'missing.idiom']).stdout==b'start\ncaught\ndone\n'
 def channel():assert good([c,'run','--ownership-required',channels/'fifo.idiom']).stdout==b'7\n-3\n0\n2147483647\n-2147483648\n0\n'
 def cancel():assert good([c,'run','--ownership-required',channels/'cancel.idiom']).stdout==b'0\n0\n'
 def report():
  for f,kind in [(channels/'fifo.idiom','IDIOM-CHANNEL-PROFILE-1'),(results/'explicit.idiom','IDIOM-RESOURCE-RESULT-PROOF-1')]:
   p=out/(fmt+'-'+kind+'.json');good([c,'semantic','--ownership-required',f,p]);r=json.loads(p.read_text());assert r['format']==kind and r['executable_admission']
 def rejection():
  p=out/(fmt+'-reject.c');p.write_text('sentinel');z=run([c,'emit','--ownership-required',channels/'no-join.idiom',p]);assert z.returncode==2 and p.read_text()=='sentinel'
 for name,fn in [('version',version),('doctor',doctor),('native result',resource),('result acquisition failure',resourcefail),('native FIFO',channel),('native cancellation',cancel),('strict semantic reports',report),('lifetime rejection',rejection)]:check(name,fn)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
