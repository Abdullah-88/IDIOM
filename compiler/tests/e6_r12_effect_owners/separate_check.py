"""Developer-only independent ordinary routine with private mutable handoff."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from idiom.e3d_separate import build
p=argparse.ArgumentParser();p.add_argument('--compiler',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();entry=Path(__file__).resolve().parent/'separate/main.idiom';rows=[]
with tempfile.TemporaryDirectory() as d:
 for cc,san,opt in [('gcc',False,'2'),('clang',True,'0')]:
  r=dict(cc=cc,passed=False)
  try:
   dest=Path(d)/cc;res=build(a.compiler.resolve(),entry,dest,None,cc,san,opt)
   q=subprocess.run([dest/'program'],capture_output=True,timeout=90,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'});assert(q.returncode,q.stdout,q.stderr)==(0,b'42\n42\n43\n43\n43\n42\n42\n',b''),(q.returncode,q.stdout,q.stderr);assert len(res['stages'])==3;r['passed']=True;r['stages']=[x['stage'] for x in res['stages']]
  except Exception as e:r['error']=repr(e)
  rows.append(r);print(r,flush=True)
a.output.write_text(json.dumps(dict(cases=len(rows),passed=sum(x['passed'] for x in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
