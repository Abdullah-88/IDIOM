"""Exact cell schedules coexist with legacy immutable scalar/file/buffer slots."""
import json,os,re,subprocess,sys
from pathlib import Path
here=Path(__file__).resolve().parent;root=here.parents[1];compiler=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=False)
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=0:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
def run(cmd):return subprocess.run(list(map(str,cmd)),env=env,capture_output=True,text=True,timeout=180)
def ok(cmd):
 q=run(cmd);assert q.returncode==0,(cmd,q.returncode,q.stdout,q.stderr);return q
c=out/'mixed.c';j=out/'mixed.json';ok([compiler,'emit','--ownership-required',here/'mixed.idiom',c]);ok([compiler,'semantic','--ownership-required',here/'mixed.idiom',j]);g=json.loads(j.read_text())['operation_cfg'];bindings=g['resource_binding_provenance'];cells=[x for x in bindings if x.get('owner_cell')];assert len(bindings)==4 and len(cells)==1,cells
for v in g['resource_cleanup_vectors']:
 seq=next(e['typed_acquisitions'] for e in g['resource_cleanup_edges'] if all(e[k]==v[k] for k in ['scope','from','to','kind','issue']));site_ids=[int(v['owner_sites'][i:i+10]) for i in range(0,len(v['owner_sites']),10)];assert len(site_ids)==len(seq)
 for state,slot,site in zip(v['vector'],seq,site_ids):
  if slot['site']!=cells[0]['acquisition_site'] or state=='1':assert site==0
  else:assert site in [cells[0]['acquisition_site'],*cells[0]['replacement_sites']]
text=c.read_text();pat=r'(idiom_issue_resource_exact_owner_sites\(\(const uint64_t\[\]\)\{)0,';mut,n=re.subn(pat,rf'\g<1>{cells[0]["acquisition_site"]},',text,count=1);assert n==1;mc=out/'bad.c';mc.write_text(mut)
rows=[]
for cc in ['gcc','clang']:
 for mode in ['optimized','sanitizer']:
  flags=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];base=[cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime'),*flags]
  for label,file in [('normal',c),('corrupted',mc)]:
   exe=out/f'{cc}-{mode}-{label}';ok([*base,file,'-o',exe]);q=run([exe]);exe.unlink();passed=(q.returncode==0 and q.stdout=='1\n0\n0\n2\n3\n2\n3\nmixed passed\n' and not q.stderr) if label=='normal' else (q.returncode!=0 and 'unexpected owner acquisition site' in q.stderr and not q.stdout and 'Sanitizer' not in q.stderr)
   rows.append({'compiler':cc,'mode':mode,'case':label,'pass':passed,'stdout':q.stdout,'stderr':q.stderr,'returncode':q.returncode});print(rows[-1],flush=True)
(out/'results.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['pass'] for r in rows),rows
