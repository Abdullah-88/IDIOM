"""Native nested move checks, independent graph replay, strict formatter checks."""
import argparse, json, os, subprocess, tempfile, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests/e6_n3'))
from replay import replay
from idiom.e6b_completion_screen import validate_graph
POS=['nested_restore','disjoint_loan','exception_restore','nested_disjoint_loans','nested_shared_loans','nested_loan_disjoint_move','nested_join_restore','deep_values','nested_unsupported_context']
NEG={k:'E6B-OWN001' for k in ['ancestor_bad','whole_bad','nested_double_bad','nested_read_bad','nested_descendant_bad','overlap_loan_bad','exception_bad']}
NEG['unknown_nested_bad']='S0-T010'
NEG.update(ancestor_moved_bad='E6B-OWN001',nested_unknown_intermediate_bad='S0-T010')
NEG.update(nested_loan_overlap_bad='E6B-LOAN001',nested_loan_move_bad='E6B-LOAN001',nested_loan_unknown_bad='S0-T010',nested_loan_moved_bad='E6B-OWN001',nested_loan_ancestor_write_bad='E6B-LOAN001')
def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();exe=a.compiler.resolve(); rows=[]
    env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib'),'PYTHONPATH':str(ROOT)}; env.pop('IDIOM_TIMINGS',None)
    def call(args,cc='gcc'):return subprocess.run([str(exe),*map(str,args)],env={**env,'IDIOM_CC':cc},capture_output=True,timeout=90)
    def ok(r):assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
    with tempfile.TemporaryDirectory() as d:
        w=Path(d)
        for name in POS+list(NEG):
            row={'case':name,'passed':False};src=ROOT/'tests/e6_nested'/f'{name}.idiom'
            try:
                if name in POS:
                    r=w/f'{name}.json';ok(call(['semantic','--ownership-required',src,r])); j=json.loads(r.read_text());validate_graph(j);row.update(replay(j));assert any(x.get('path_key') in ('/inner/left','/inner/leaf/text_value') and x['kind'] in ('field-move','borrow-exclusive','borrow-shared') for x in j['operation_cfg']['field_access_states']);
                    for cc in ('gcc','clang'):
                        z=call(['run','--ownership-required',src],cc);ok(z);assert z.stdout==b'nested restored\n',z.stdout
                    row['lanes']=2
                else:
                    for flags in ([],['--ownership-required']):
                        dest=w/f'{name}.c';z=call(['emit',*flags,src,dest]);assert z.returncode and not dest.exists() and NEG[name].encode() in z.stderr+z.stdout,(z.returncode,z.stdout,z.stderr)
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
        for name,src,success in [('formatter_valid','nested_restore',True),('formatter_invalid','nested_read_bad',False)]:
            row={'case':name,'passed':False}
            try:
                target=w/f'{name}.idiom';target.write_bytes((ROOT/'tests/e6_nested'/f'{src}.idiom').read_bytes().replace(b'\n',b'  \n'));dest=w/f'{name}-out.idiom';z=subprocess.run([sys.executable,'-m','idiom.format_source','--native-executable',str(exe),'--ownership-required',str(target),str(dest)],env=env,capture_output=True,timeout=90);assert (z.returncode==0)==success,(z.returncode,z.stdout,z.stderr);assert dest.exists()==success
                if success:assert dest.read_bytes()==(ROOT/'tests/e6_nested'/f'{src}.idiom').read_bytes()
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    result={'total':len(rows),'passed':sum(r['passed'] for r in rows),'lanes':sum(r.get('lanes',0) for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result));return int(result['total']!=result['passed'])
if __name__=='__main__':raise SystemExit(main())
