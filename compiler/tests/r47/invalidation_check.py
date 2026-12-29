#!/usr/bin/env python3
import os,sys,json,tempfile,subprocess,copy
from pathlib import Path
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R));from idiom.interface_invalidation import capture,capture_plan,main
C=Path(sys.argv[1]).resolve();os.environ.update(IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'));rows=[]
def ck(n,x):rows.append({'case':n,'passed':bool(x)});print(n,bool(x),flush=True)
with tempfile.TemporaryDirectory() as td:
 t=Path(td);a=t/'Alpha.idiom';b=t/'Beta.idiom';c=t/'main.idiom';a.write_text('module Alpha contains\n    export valueA\n    routine valueA of type calculation taking x of type integer giving back integer implements\n        give back x plus 1\n');b.write_text('module Beta contains\n    import valueA from Alpha as A -- alias\n    export valueB\n    routine valueB of type calculation taking x of type integer giving back integer implements\n        give back valueA from A taking x\n');c.write_text('module App contains\n    import valueB from Beta\n    routine main of type action implements\n        show valueB taking 1\n')
 old=capture(C,c);
 for target in (a,b,c,C):
  before=target.read_bytes()
  try:capture(C,c,target)
  except ValueError:ck('input output alias rejected '+target.name,target.read_bytes()==before)
  else:ck('input output alias rejected '+target.name,False)
 ck('native inventory',set(old['dependencies']['modules'])=={'Alpha','Beta','App'});ck('direct edges',{n:r['imports'] for n,r in old['dependencies']['modules'].items()}=={'Alpha':[],'Beta':['Alpha'],'App':['Beta']});ck('stable capture',capture(C,c)==old)
 a.write_text(a.read_text().replace('plus 1','plus 2'));new=capture(C,c);p=capture_plan(old,new);ck('transitive captured invalidation',p['rebuild']==['Alpha','App','Beta'] and p['changed']==['Alpha']);ck('identical no rebuild',not capture_plan(new,new)['rebuild'])
 out=t/'snapshot.json';out.write_text('sentinel\n');a.write_text(a.read_text().replace('give back x plus 2','give back missing'));z=subprocess.run([sys.executable,'-m','idiom.interface_invalidation','capture',str(C),str(c),str(out)],env={**os.environ,'PYTHONPATH':str(R)},capture_output=True);ck('invalid source preserves snapshot',z.returncode==2 and out.read_text()=='sentinel\n')
 bad=copy.deepcopy(new);bad['dependencies']['modules']['Beta']['imports']=['Missing']
 try:capture_plan(old,bad)
 except ValueError:ck('bad captured edge rejected',True)
 else:ck('bad captured edge rejected',False)
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n');assert all(x['passed'] for x in rows)
