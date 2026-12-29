"""Strict-mode native path integration tests, comparing exact generated C with N1."""
import argparse, json, os, subprocess, tempfile
from pathlib import Path
from replay import replay
ROOT=Path(__file__).resolve().parents[2]
def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();compiler=a.compiler.resolve();parent=a.parent.resolve()
    rows=[];env={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib')}
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        def call(exe,*args,cc=None):return subprocess.run([str(exe),*map(str,args)],env={**env,**({'IDIOM_CC':cc} if cc else {})},capture_output=True,timeout=60)
        def ok(r):assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
        def record(name,f):
            row={'case':name,'passed':False}
            try:row.update(f());row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
        for name,stdout in [('field_reset',b'field reset\n'),('exception_write',b'exception field write\n'),('nested_shared',b'nested shared\n')]:
            def positive():
                src=ROOT/'tests/e6_n2'/f'{name}.idiom';old=w/f'{name}-old.c';new=w/f'{name}-new.c';jfile=w/f'{name}.json';ok(call(parent,'emit','--ownership-required',src,old));ok(call(compiler,'emit','--ownership-required',src,new));assert old.read_bytes()==new.read_bytes(),'C99 drift';ok(call(compiler,'semantic','--ownership-required',src,jfile));j=json.loads(jfile.read_text());f,r=replay(j);assert f>0
                fs=j['operation_cfg']['field_access_states'];keys={x['path_key'] for x in fs}
                if name=='field_reset':assert {'/left','/left/value','/right/value','/leftmost/value'}<=keys
                if name=='exception_write':
                    writes={x['id'] for x in j['blocks'] if x['kind']=='SetField'};assert len(writes)==2
                    # Failing call must enter handler without traversing its write commit.
                    g=j['operation_cfg'];call_edges=[e for e in g['edges'] if e['kind']=='exception-call'];assert len(call_edges)==1
                    def reachable(start,target):
                        todo=[start];seen=set()
                        while todo:
                            n=todo.pop()
                            if n==target:return True
                            if n in seen or n<0:continue
                            seen.add(n);todo.extend(e['to'] for e in g['edges'] if e['from']==n)
                        return False
                    assert not reachable(call_edges[0]['to'],min(writes)),call_edges
                for cc in ('gcc','clang'):
                    exe=w/f'{name}-{cc}';ok(call(compiler,'build','--ownership-required',src,'-o',exe,cc=cc));z=call(exe);ok(z);assert z.stdout==stdout,z
                return {'native_lanes':2,'field_states':f,'root_states':r}
            record(name,positive)
        for file,code in [('tests/e6_n2/nested_conflict.idiom','S0-B001'),('tests/e6b_cells/borrow_move_bad.idiom',None),('tests/e6b_cells/move_then_throw_bad.idiom',None),('tests/e6b_cells/shared_reject.idiom',None)]:
            def negative():
                src=ROOT/file;old=call(parent,'check','--ownership-required',src);new=call(compiler,'check','--ownership-required',src);assert old.returncode!=0 and (old.returncode,old.stdout,old.stderr)==(new.returncode,new.stdout,new.stderr),(old,new)
                if code:assert code.encode() in new.stdout+new.stderr,new
                dest=w/'rejected.c';z=call(compiler,'emit','--ownership-required',src,dest);assert z.returncode!=0 and not dest.exists(),z
                return {'native_lanes':0}
            record(file,negative)
    summary={'cases':len(rows),'passed':sum(x['passed'] for x in rows),'native_lanes':sum(x.get('native_lanes',0) for x in rows),'field_states':sum(x.get('field_states',0) for x in rows),'root_states':sum(x.get('root_states',0) for x in rows),'rows':rows};a.output.write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2));return int(summary['passed']!=summary['cases'])
if __name__=='__main__':raise SystemExit(main())
