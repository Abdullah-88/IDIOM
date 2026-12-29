"""Replay every admitted historical gate report and check additive report compatibility."""
import argparse, collections, concurrent.futures, json, subprocess, tempfile
from pathlib import Path
from idiom.operation_ownership_diff import compare
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--history',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
compiler=a.compiler.resolve();parent=a.parent.resolve();history=json.loads(a.history.read_text())
cases=[r['case'] for r in history['results'] if r.get('candidate_exit')==0]
def one(case):
    row={'case':case,'passed':False}
    try:
        with tempfile.TemporaryDirectory() as d:
            w=Path(d)
            def report(exe,mode,out):
                z=subprocess.run([str(exe),'semantic',*mode,str(ROOT/case),str(out)],capture_output=True,timeout=45);assert (z.returncode,z.stdout,z.stderr)==(0,b'',b''),z
                return out.read_bytes()
            assert report(compiler,[],w/'a')==report(parent,[],w/'b'),'base report drift'
            new=json.loads(report(compiler,['--expressions'],w/'c')); old=json.loads(report(parent,['--expressions'],w/'d')); row['gate']=new['operation_cfg']['ordinary_gate']
            expr={e['id']:e for e in new['expressions']}; count=0
            for e in new['expressions']:
                if e['kind']!='Field':continue
                path=e.pop('ownership_path'); count+=1
                cur=e; depth=0
                while cur['kind']=='Field':depth+=1;cur=expr[cur['children'][0]]
                if cur['kind']=='Name': assert path and path['binding']==cur['binding'] and len(path['fields'])==depth and all(path['fields']), (e,path,cur)
                else: assert path is None,(e,path)
            new['operation_cfg'].pop('field_access_states', None)
            assert new==old,'non-additive report drift'
            row['field_paths']=count
            if row['gate']:
                r=compare(new); assert r['complete'] and r['native_states_matched'] and not r['violations'],r;row['access_comparisons']=r['state_comparisons']
            row['passed']=True
    except Exception as exc:row['error']=repr(exc)
    return row
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool: rows=list(pool.map(one,cases))
s={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'gated':sum(r.get('gate',False) for r in rows),'field_paths':sum(r.get('field_paths',0) for r in rows),'access_comparisons':sum(r.get('access_comparisons',0) for r in rows),'rows':rows};a.output.write_text(json.dumps(s,indent=2)+'\n');print({k:v for k,v in s.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);raise SystemExit(s['passed']!=s['cases'])
