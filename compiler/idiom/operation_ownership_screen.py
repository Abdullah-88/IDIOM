"""Replay accepted mandatory-gate programs using the independent operation solver."""
from __future__ import annotations
import argparse, concurrent.futures, json, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT
from .operation_ownership_diff import compare

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--history',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--require-complete',action='store_true');p.add_argument('--require-native-states',action='store_true');a=p.parse_args()
    exe=a.compiler.resolve();h=json.loads(a.history.read_text());cases=[r['case'] for r in h['results'] if r.get('ordinary_gate')]
    def one(case):
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/'semantic.json';q=subprocess.run([str(exe),'semantic','--expressions',str(ROOT/case),str(out)],capture_output=True,text=True,timeout=45)
            if q.returncode or q.stdout or q.stderr:return {'case':case,'error':[q.returncode,q.stdout,q.stderr],'passed':False}
            try:
                r=compare(json.loads(out.read_text()));return {'case':case,**r,'passed':not r['violations'] and (r['complete'] or not a.require_complete) and (r['native_states_matched'] or not a.require_native_states)}
            except (ValueError,KeyError,TypeError,IndexError,AssertionError,RecursionError) as e:return {'case':case,'error':repr(e),'passed':False}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool: rows=list(pool.map(one,cases))
    out={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'complete':sum(x.get('complete',False) and x['passed'] for x in rows),'partial':sum(x['passed'] and not x.get('complete',False) for x in rows),'native_state_matches':sum(x.get('native_states_matched',False) and x['passed'] for x in rows),'state_comparisons':sum(x.get('state_comparisons',0) for x in rows),'states':sum(x.get('states',0) for x in rows),'accesses':sum(x.get('reachable_accesses',0) for x in rows),'rows':rows}
    a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print({k:v for k,v in out.items() if k!='rows'});print('failures:',[r['case'] for r in rows if not r['passed']]);return int(out['cases']!=out['passed'])
if __name__=='__main__':raise SystemExit(main())
