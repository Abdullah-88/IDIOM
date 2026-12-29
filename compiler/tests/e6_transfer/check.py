"""Native transfer-sink conformance and Linux resource runtime qualification.
The runtime C tests are prerequisites, not tests of native resource syntax.
"""
import argparse, json, os, subprocess, tempfile, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests/e6_n3'))
from replay import replay
from idiom.e6b_completion_screen import validate_graph
POS = {'sinks':'transfer sinks passed', **{n:'transfer recovery passed' for n in ['arg_failure_after_move','build_failure','build_failure_before_move','callee_failure']}}
NEG = {n:'E6B-OWN001' for n in ['arg_failure_after_move_bad','build_failure_bad','callee_failure_bad','double_argument','double_build','post_argument_bad','post_build_bad','post_set_bad']}
NEG.update(loan_argument_bad='E6B-LOAN001',show_unsupported='E6B-PATH001')
ENV={**os.environ,'IDIOM_RUNTIME_DIR':str(ROOT/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(ROOT/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
ENV.pop('IDIOM_TIMINGS',None)
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O1','-I',str(ROOT/'bootstrap/user_runtime')]
SAN=['-g','-fno-omit-frame-pointer','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie']
def run(args,env=ENV):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=90)
def ok(z):assert z.returncode==0,(z.returncode,z.stdout,z.stderr)
def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--runtime',action='store_true');a=p.parse_args();exe=a.compiler.resolve();rows=[];runtime=[]
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for name in sorted(POS.keys()|NEG.keys()):
            row={'case':name,'passed':False};src=ROOT/'tests/e6_transfer'/f'{name}.idiom'
            try:
                dest=w/f'{name}.c';strict=w/f'{name}-strict.c'
                if name in POS:
                    expected=(POS[name]+'\n').encode();ok(run([exe,'emit',src,dest]));ok(run([exe,'emit','--ownership-required',src,strict]));assert dest.read_bytes()==strict.read_bytes()
                    report=w/f'{name}.json';ok(run([exe,'semantic','--ownership-required',src,report]));j=json.loads(report.read_text());validate_graph(j);row.update(replay(j))
                    for cc in ['gcc','clang']:
                        z=run([exe,'run','--ownership-required',src],{**ENV,'IDIOM_CC':cc});ok(z);assert z.stdout==expected and not z.stderr,z
                        program=w/f'{name}-{cc}-san';ok(run([cc,*FLAGS,*SAN,dest,'-o',program]));z=run([program]);ok(z);assert z.stdout==expected and not z.stderr,z
                    row.update(native_lanes=2,sanitizer_lanes=2)
                else:
                    for args,out in [([],dest),(['--ownership-required'],strict)]:
                        z=run([exe,'check',*args,src]);assert z.returncode!=0 and NEG[name].encode() in z.stdout+z.stderr,z
                        z=run([exe,'emit',*args,src,out]);assert z.returncode!=0 and not out.exists() and NEG[name].encode() in z.stdout+z.stderr,z
                    row['diagnostic']=NEG[name]
                row['passed']=True
            except Exception as e:row['error']=repr(e)
            rows.append(row)
        if a.runtime:
            for cc in ['gcc','clang']:
                for sanitizer in [False,True]:
                    row={'compiler':cc,'sanitizer':sanitizer,'passed':False};program=w/f'file-{cc}-{sanitizer}'
                    try:
                        ok(run([cc,*FLAGS,*(SAN if sanitizer else []),ROOT/'tests/e6_transfer/file_resource.c','-o',program]));z=run([program]);ok(z);assert not z.stderr,z
                        row['checks']=z.stdout.decode().splitlines();assert len(row['checks'])==13,row
                        row['passed']=True
                    except Exception as e:row['error']=repr(e)
                    runtime.append(row)
    result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'native_lanes':sum(r.get('native_lanes',0) for r in rows),'sanitizer_lanes':sum(r.get('sanitizer_lanes',0) for r in rows),'field_states':sum(r.get('field_states',0) for r in rows),'root_states':sum(r.get('root_states',0) for r in rows),'runtime_lanes':len(runtime),'runtime_passed':sum(r['passed'] for r in runtime),'rows':sorted(rows,key=lambda r:r['case']),'runtime':runtime};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k not in ('rows','runtime')});print('failures:',[r for r in rows+runtime if not r['passed']]);return int(result['passed']!=len(rows) or result['runtime_passed']!=len(runtime))
if __name__=='__main__':raise SystemExit(main())
