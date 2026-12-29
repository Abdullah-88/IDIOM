"""Check exact historical semantic-report parity with N2 and replay old path states."""
import argparse, concurrent.futures, importlib.util, json, subprocess, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('n2_replay',ROOT/'tests/e6_n2/replay.py');n2=importlib.util.module_from_spec(spec);spec.loader.exec_module(n2)
def main():
 p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--history',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();compiler=a.compiler.resolve();parent=a.parent.resolve();cases=[r['case'] for r in json.loads(a.history.read_text())['results'] if r['candidate_exit']==0]+['tests/e6_native_closure/paths.idiom','tests/e6_n2/field_reset.idiom']
 def check(case):
  row={'case':case,'passed':False}
  try:
   with tempfile.TemporaryDirectory() as td:
    d=Path(td)
    for exe,name in ((parent,'old'),(compiler,'new')):
     z=subprocess.run([str(exe),'semantic','--expressions',str(ROOT/case),str(d/name)],capture_output=True,timeout=90);assert z.returncode==0,z
    assert (d/'old').read_bytes()==(d/'new').read_bytes(),'report drift'
    j=json.loads((d/'new').read_text());row['gate']=j['operation_cfg']['ordinary_gate']
    if row['gate']:row['field_states'],row['root_states']=n2.replay(j)
    row['passed']=True
  except Exception as e:row['error']=repr(e)
  return row
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(check,cases))
 result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'gated':sum(r.get('gate',False) for r in rows),'field_states':sum(r.get('field_states',0) for r in rows),'root_states':sum(r.get('root_states',0) for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=result['cases'])
if __name__=='__main__':raise SystemExit(main())
