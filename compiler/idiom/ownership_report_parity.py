"""Check all accepted historical semantic reports modulo explicit additive fields."""
from __future__ import annotations
import argparse, concurrent.futures, copy, json, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT
from .operation_ownership_diff import compare
from .semantic_audit import audit

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--history',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    exe=a.compiler.resolve();parent=a.parent.resolve();h=json.loads(a.history.read_text());cases=[r['case'] for r in h['results'] if r['candidate_exit']==0]
    def one(case):
        row={'case':case,'passed':False}
        try:
            with tempfile.TemporaryDirectory() as td:
                w=Path(td);src=ROOT/case
                def get(c,ext,name):
                    out=w/name;args=[str(c),'semantic']+(['--expressions'] if ext else [])+[str(src),str(out)]
                    q=subprocess.run(args,capture_output=True,timeout=45);assert (q.returncode,q.stdout,q.stderr)==(0,b'',b''),(q.returncode,q.stdout,q.stderr)
                    return out.read_bytes()
                base=get(exe,False,'base');old_base=get(parent,False,'old-base');assert base==old_base,'base semantic report drift'
                current=json.loads(get(exe,True,'new'));prior=json.loads(get(parent,True,'old'));row['gate']=current['operation_cfg']['ordinary_gate'];row['field_targets']=0
                normalized=copy.deepcopy(current);native=normalized['operation_cfg'].pop('ownership_access_states',None);row['native_access_rows']=len(native or [])
                bindings={b['id']:b for b in current['bindings']};types={t['name']:t for t in current['types']}
                for b in normalized['blocks']:
                    if b['kind']=='SetField':
                        owner=bindings[b.pop('binding_id')];assert owner['name']==b['binding'] and owner['routine']==b['routine'],'owner identity mismatch';assert b.pop('field') in {f['name'] for f in types[owner['type']]['properties']},'unknown field';b['binding']='';row['field_targets']+=1
                assert normalized==prior,'extended report projection drift'
                if row['gate']:
                    r=compare(current);assert r['complete'] and r['native_states_matched'] and not r['violations'],'incomplete native state replay'
                else:assert native is None,'unexpected state inventory on non-gated report'
                row['passed']=True
        except (AssertionError,KeyError,ValueError,OSError,subprocess.TimeoutExpired) as e:row['error']=str(e)
        return row
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(one,cases))
    r={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'field_targets':sum(x.get('field_targets',0) for x in rows),'native_access_rows':sum(x.get('native_access_rows',0) for x in rows),'rows':rows};a.output.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print({k:v for k,v in r.items() if k!='rows'});print('failures:',[x for x in rows if not x['passed']]);return int(r['passed']!=r['cases'])
if __name__=='__main__':raise SystemExit(main())
