"""Native N3 focused conformance. Python is test-only."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from replay import replay
from idiom.e6b_completion_screen import validate_graph
ROOT=Path(__file__).resolve().parents[2]
POS={
 'partial_restore':'partial restored','partial_exception':'partial recovered','branch_restore':'branch restored',
 'disjoint_loans':'disjoint loans','disjoint_move':'disjoint move','join_restore':'join restored','loop_restore':'loop restored',
 'nested_shared_field':'nested field shared','two_moves':'two moves','field_loan_exception':'loan released on recovery',
 'failed_restore_recover':'failed restore recovered','string_list_move':'string and list moved','shadowed_paths':'shadowed paths','unsupported_context':'partial restored'}
NEG={
 'aggregate_read':'E6B-OWN001','borrow_aggregate_bad':'E6B-OWN001','borrow_moved_bad':'E6B-OWN001','branch_bad':'E6B-OWN001',
 'double_move':'E6B-OWN001','exception_moved_bad':'E6B-OWN001','exception_read_bad':'E6B-OWN001','failed_restore_bad':'E6B-OWN001',
 'field_loan_move_bad':'E6B-LOAN001','immutable_move':'S0-T006','loop_bad':'E6B-OWN001','root_move':'E6B-OWN001',
 'same_exclusive_bad':'E6B-LOAN001','scalar_move':'S0-T011','shared_exclusive_bad':'E6B-LOAN001','shared_field_write_bad':'E6B-LOAN001',
 'unknown_field':'S0-T010','unknown_loan_bad':'S0-T010','use_after_move':'E6B-OWN001',
 'whole_loan_conflict_bad':'E6B-LOAN001','whole_move_loan_bad':'E6B-LOAN001','wrong_type':'S0-T004',
 'root_reset_loan_bad':'E6B-LOAN001','whole_borrow_move_bad':'S0-B003','unsupported_unit':'E6B-PATH001'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--reports',type=Path);a=p.parse_args();compiler=a.compiler.resolve()
    env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib')}; rows=[]
    if a.reports:a.reports.mkdir(parents=True,exist_ok=True)
    def call(*args,cc=None):return subprocess.run([str(compiler),*map(str,args)],env={**env,**({'IDIOM_CC':cc} if cc else {})},capture_output=True,timeout=90)
    def ok(z):assert z.returncode==0,(z.returncode,z.stdout,z.stderr)
    with tempfile.TemporaryDirectory() as td:
        work=Path(td)
        for name in sorted(POS.keys()|NEG.keys()):
            row={'case':name,'passed':False};src=ROOT/'tests/e6_n3'/f'{name}.idiom'
            try:
                if name in POS:
                    dest=work/f'{name}.c';strict=work/f'{name}-strict.c';rep=work/f'{name}.json';ok(call('emit',src,dest));ok(call('emit','--ownership-required',src,strict));assert dest.read_bytes()==strict.read_bytes()
                    ok(call('semantic','--ownership-required',src,rep));j=json.loads(rep.read_text());validate_graph(j);row.update(replay(j))
                    if a.reports:(a.reports/rep.name).write_bytes(rep.read_bytes())
                    for cc in ('gcc','clang'):
                        z=call('run','--ownership-required',src,cc=cc);ok(z);assert z.stdout==(POS[name]+'\n').encode(),z
                    row['native_lanes']=2
                else:
                    for flags in ([],['--ownership-required']):
                        z=call('check',*flags,src);assert z.returncode!=0 and NEG[name].encode() in z.stdout+z.stderr,z
                        dest=work/f'{name}-reject.c';z=call('emit',*flags,src,dest);assert z.returncode!=0 and not dest.exists(),z
                    row['diagnostic']=NEG[name]
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'native_lanes':sum(r.get('native_lanes',0) for r in rows),'field_states':sum(r.get('field_states',0) for r in rows),'root_states':sum(r.get('root_states',0) for r in rows),'moved_restores':sum(r.get('moved_restores',0) for r in rows),'join_restores':sum(r.get('join_restores',0) for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=len(rows))
if __name__=='__main__':raise SystemExit(main())
