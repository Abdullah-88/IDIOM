"""Mutation retains valid slot membership but creates an impossible joint site vector."""
import json,os,re,subprocess,sys
from pathlib import Path
here=Path(__file__).resolve().parent;root=here.parents[1];compiler=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=0:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
def run(cmd):return subprocess.run(list(map(str,cmd)),env=env,capture_output=True,text=True,timeout=180)
def ok(cmd):
 q=run(cmd);assert q.returncode==0,(cmd,q.returncode,q.stdout,q.stderr);return q
src=here/'path_mutation.idiom';c=out/'program.c';j=out/'graph.json';ok([compiler,'emit','--ownership-required',src,c]);ok([compiler,'semantic','--ownership-required',src,j]);g=json.loads(j.read_text())['operation_cfg'];p=[v for v in g['resource_binding_provenance'] if v.get('owner_cell')];assert len(p)==2 and all(len(v['replacement_sites'])==2 for v in p),p
# A single source raise has two distinct exact acquisition vectors with identical live masks.
v=[v for v in g['resource_cleanup_vectors'] if v['issue']=='Fault' and v['vector']=='22'];assert len(v)==2 and v[0]['from']==v[1]['from'],v
sites={tuple(int(x['owner_sites'][i:i+10]) for i in range(0,20,10)) for x in v};assert sites==set(zip(p[1]['replacement_sites'],p[0]['replacement_sites'])),(sites,p)
# Change the second binding's first-branch operation to its alternate legitimate operation.
owner=p[1];binding=owner['binding'];text=c.read_text();calls=re.findall(rf'idiom_custom_owner_replace_token\([^\n]*?, {binding}, (\d+), ',text);assert len(calls)==2 and set(map(int,calls))==set(owner['replacement_sites']),calls;old,new=map(int,calls);pattern=rf'(idiom_custom_owner_replace_token\([^\n]*?, {binding}, ){old}(, )';mut,n=re.subn(pattern,rf'\g<1>{new}\g<2>',text);assert n==1,(pattern,n);m=out/'mutated.c';m.write_text(mut)
rows=[]
for cc in ['gcc','clang']:
 for mode in ['optimized','sanitizer']:
  flags=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];base=[cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime'),*flags]
  for label,file in [('normal',c),('corrupted',m)]:
   exe=out/f'{cc}-{mode}-{label}';ok([*base,file,'-o',exe]);q=run([exe]);exe.unlink()
   passed=(q.returncode==0 and q.stdout=='1\n2\n20\n10\ncaught\n' and not q.stderr) if label=='normal' else (q.returncode!=0 and 'resource exit state not admitted by CFG schedule' in q.stderr and 'Sanitizer' not in q.stderr and 'runtime error:' not in q.stderr and 'caught' not in q.stdout)
   rows.append({'compiler':cc,'mode':mode,'case':label,'pass':passed,'stdout':q.stdout,'stderr':q.stderr,'returncode':q.returncode});print(rows[-1],flush=True)
(out/'results.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['pass'] for r in rows),rows
