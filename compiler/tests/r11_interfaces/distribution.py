"""Independent consumer source, export completeness and exact compiler identity."""
import argparse,json,os,shutil,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('other',type=Path);p.add_argument('output',type=Path);a=p.parse_args();C=a.compiler.resolve();other=a.other.resolve();R=Path(__file__).resolve().parents[2];rows=[]
env={**os.environ,'IDIOM_RUNTIME_DIR':str(R/'bootstrap/user_runtime'),'IDIOM_CC':'gcc'}
def run(*args):
 r=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=180);return (r.returncode,r.stdout,r.stderr)
def ck(n,ok,q=None):rows.append(dict(name=n,passed=bool(ok),observed=q));print(n,'PASS' if ok else 'FAIL',flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);producer=w/'producer';producer.mkdir();main=producer/'main.idiom';lib=producer/'Lib.idiom'
 lib.write_text('module Lib contains\n    export first\n    export second\n    routine privateCalc of type calculation taking n of type integer giving back integer implements\n        give back n plus 40\n    routine first of type calculation taking n of type integer giving back integer implements\n        give back privateCalc taking n\n    routine second of type calculation taking n of type integer giving back integer implements\n        give back privateCalc taking n plus 1\n')
 main.write_text('module Original contains\n    import first from Lib\n    routine main of type action implements\n        show first taking 1\n');bundle=w/'bundle';q=run(C,'interface-pack',main,bundle);ck('pack all exports, not just driver imports',q[0]==0 and 'export second' in (bundle/'Lib.idiom-interface').read_text() and 'privateCalc' not in (bundle/'Lib.idiom-interface').read_text(),q)
 if bundle.exists():
  consumer=w/'relocated';shutil.copytree(bundle,consumer);shutil.rmtree(producer);shutil.rmtree(bundle);src=consumer/'main.idiom';src.write_text('module NewConsumer contains\n    import second from Lib\n    routine main of type action implements\n        show second taking 1\n');q=run(C,'run','--interface-only',src);ck('relocated distinct consumer without original sources',q[0]==0 and q[1]=='42\n',q)
  q=run(other,'run','--interface-only',src);ck('different actual compiler rejected',q[0]!=0 and 'receipt or object rejected' in q[2] and not q[1],q)
  src.write_text('module NewConsumer contains\n    import privateCalc from Lib\n    routine main of type action implements\n        show privateCalc taking 1\n');q=run(C,'run','--interface-only',src);ck('private routine not importable from public interface',q[0]!=0 and not q[1],q)
summary=dict(passed=sum(x['passed'] for x in rows),total=len(rows),rows=rows);a.output.write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],summary['total']);raise SystemExit(summary['passed']!=summary['total'])
