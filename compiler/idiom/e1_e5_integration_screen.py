"""Cross-stage native module + typed data + checked file + task/recovery screen."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();env=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
    with tempfile.TemporaryDirectory(prefix='idiom-cross-stage-') as td:
        w=Path(td);(w/'valid.json').write_text('{"a":[1,true,null,"é"],"a":{}}');(w/'invalid.json').write_text('[1,]');c=w/'main.c';src=ROOT/'tests/e1_e5_closure/integration/main.idiom'
        q=subprocess.run([str(exe),'emit',str(src),str(c)],cwd=w,env=env,capture_output=True,text=True,timeout=90)
        if q.returncode:raise RuntimeError(q.stderr)
        report=w/'semantic.json';q=subprocess.run([str(exe),'semantic','--expressions',str(src),str(report)],cwd=w,env=env,capture_output=True,text=True,timeout=90)
        if q.returncode:raise RuntimeError(q.stderr)
        from .e6b_completion_screen import validate_graph
        graph=json.loads(report.read_text());validate_graph(graph)
        for cc,flags in [('gcc',[]),('clang',[]),('gcc',['-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie']),('clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            binary=w/(cc+str(bool(flags)));q=subprocess.run([cc,*FLAGS,'-O1',*flags,'-I',str(BS/'user_runtime'),str(c),'-o',str(binary)],cwd=w,env=env,capture_output=True,text=True,timeout=90)
            if q.returncode:raise RuntimeError(q.stderr)
            for i in range(8):
                q=subprocess.run([str(binary)],cwd=w,env=env,capture_output=True,text=True,timeout=40);ok=q.returncode==0 and q.stdout=='9\n-1\nmissing file task recovered\ndone\n' and not q.stderr
                rows.append({'toolchain':cc,'sanitized':bool(flags),'repeat':i,'stdout':q.stdout,'stderr':q.stderr,'exit':q.returncode,'passed':ok})
    a.output.write_text(json.dumps({'semantic_graph':'validated','checks':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows},indent=2)+'\n');print(len(rows),sum(r['passed'] for r in rows));return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
