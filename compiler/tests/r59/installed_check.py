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
 def version():assert b'R61-resource-ir-preview' in good([c,'version']).stdout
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
 examples=Path(__file__).resolve().parent
 def extension():
  assert good([c,'run','--ownership-required',examples/'relay.idiom','--','a']).stdout==b'0\n-1\n0\n'
  assert good([c,'run','--ownership-required',examples/'tasks.idiom','--','a']).stdout==b'42\n42\n0\n0\n'
 def linking():
  linker=prefix/'bin/idiom-resource-link';store=out/(fmt+'-store');demo=out/(fmt+'-client')
  def link(*args):return good([linker,*args,'--compiler',c,'--store',store])
  link('pack',examples/'leaf.idiom');link('pack',examples/'middle.idiom','--require','leaf')
  link('link',examples/'client.idiom','--require','middle','-o',demo)
  assert good([demo]).stdout==b'0\n0\n'
 def native_link():
  store=out/(fmt+'-objects');store.mkdir()
  prod=out/(fmt+'-consumer')
  good([c,'resource-pack',examples/'leaf.idiom',store,'leaf'])
  good([c,'resource-pack',examples/'middle.idiom',store,'middle','leaf'])
  good([c,'resource-link',examples/'client.idiom',store,prod,'middle'])
  assert good([prod]).stdout==b'0\n0\n'
 def typed():
  r60=examples.parent/'r60'
  assert good([c,'run','--ownership-required',r60/'text.idiom']).stdout=='مرحبا\n6\nمرحبا\n6\n'.encode()
  assert good([c,'run','--ownership-required',r60/'recur.idiom']).stdout==b'0\n'*4
  good([c,'check',r60/'mixed.idiom'])
 check('R60 native binary chain',native_link)
 check('R60 tasks and typed owners',typed)
 def r61_values():
  r=examples.parent/'r61'
  assert good([c,'run',r/'list.idiom']).stdout==b'[6]\n[6, 7]\n'*2
  assert good([c,'run',r/'issue.idiom','--','x']).stdout==b'worker stopped\n'
  assert good([c,'run',r/'mutual.idiom']).stdout==b'0\n'*4
  good([c,'build',r/'server.idiom','-o',out/(fmt+'-listener')])
 def r61_objects():
  r=examples.parent/'r61';store=out/(fmt+'-multi');store.mkdir()
  demo=out/(fmt+'-mixed-client')
  for provider in ['pick','consume']:
   good([c,'resource-pack',r/(provider+'.idiom'),store,provider])
  good([c,'resource-link',r/'client.idiom',store,demo,'pick','consume'])
  assert good([demo]).stdout==b'42\n0\n'
 check('R61 tasks, recursive loans and networking',r61_values)
 check('R61 mixed resources and actions',r61_objects)
 def window():
  data=out/(fmt+'-bytes');data.write_bytes(b'abc')
  assert good([c,'run','--ownership-required',examples/'window.idiom','--',data]).stdout==b'1\n99\n'
 for name,fn in [('R59 routines and scopes',extension),('installed resource linker',linking),('installed streams',window),('version',version),('doctor',doctor),('native result',resource),('result acquisition failure',resourcefail),('native FIFO',channel),('native cancellation',cancel),('strict semantic reports',report),('lifetime rejection',rejection)]:check(name,fn)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
