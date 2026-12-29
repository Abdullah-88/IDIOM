#!/usr/bin/env python3
import json,os,sys,subprocess,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];roots=[Path(p).resolve() for p in sys.argv[1:3]];rows=[];env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_') and k not in ('PYTHONPATH','PYTHONHOME')}
def run(*args):return subprocess.run(list(map(str,args)),capture_output=True,text=True,env=env,timeout=90)
def ck(label,passed):rows.append({'name':label,'passed':bool(passed)});print('PASS' if passed else 'FAIL',label,flush=True)
for root in roots:
 tag=root.parent.name;bin=root/'bin';docs=root/'share/doc/idiom-native';lib=root/'share/idiom/stdlib';exe=bin/'idiom'
 p=run(exe,'doctor');ck(tag+' installed doctor',p.returncode==0 and 'doctor: OK' in p.stdout)
 for mode,s in [('ordinal','2024-060'),('week','2024-W09-4')]:
  p=run(exe,'run','--ownership-required',R/'tests/r46/date.idiom','--',mode,s);ck(tag+' installed '+mode,(p.returncode,p.stdout,p.stderr)==(0,'1709164800\n',''))
 p=run('python3',docs/'generate-stdlib-reference.py',lib,docs/'R46_STDLIB_REFERENCE.md','--check');ck(tag+' installed reference',p.returncode==0 and '112 exported declarations' in p.stdout)
 with tempfile.TemporaryDirectory() as td:
  t=Path(td);old={'format':'IDIOM-E3D-TYPED-SOURCE-1','modules':[{'module':'A','source_sha256':'a'*64,'exports':[]},{'module':'B','source_sha256':'b'*64,'exports':[]}]};new=json.loads(json.dumps(old));new['modules'][0]['source_sha256']='c'*64
  def graph(x):return {'format':'IDIOM-DEPENDENCIES-1','modules':{m['module']:{'source_sha256':m['source_sha256'],'imports':['A'] if m['module']=='B' else []} for m in x['modules']}}
  names=[]
  for i,x in enumerate([old,new,graph(old),graph(new)]):
   f=t/f'{i}.json';f.write_text(json.dumps(x));names.append(f)
  p=run(bin/'idiom-interface-invalidation',*names);ck(tag+' installed invalidation',p.returncode==0 and json.loads(p.stdout)['rebuild']==['A','B'])
  names[2].write_text('{"format":"a","format":"b"}');p=run(bin/'idiom-interface-invalidation',*names);ck(tag+' installed duplicate JSON rejected',p.returncode==2)
summary={'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};Path(sys.argv[3]).write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
