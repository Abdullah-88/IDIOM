#!/usr/bin/env python3
"""Cross-module nominal resource identity replay for the final platform."""
import importlib.util,json,os,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('replay',ROOT/'tools/replay-resource-effects.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
compiler=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(ROOT/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(args):
 z=subprocess.run(list(map(str,args)),capture_output=True,timeout=90,env=env);assert z.returncode==0,(args,z.returncode,z.stdout,z.stderr);return z
src=ROOT/'tests/e6_native_managed/modules.idiom';report=out/'report.json';c=out/'out.c'
run([compiler,'semantic','--ownership-required',src,report]);j=json.loads(report.read_text());result=m.replay(j);facts=j['operation_cfg']['resource_effects'];nominals={x['nominal_type'] for x in facts};assert len(nominals)==2 and nominals=={x['nominal'] for x in j['resource_contracts']};assert all(x['cleanup_policy']=='custom-dispose-if-live' for x in facts)
run([compiler,'emit','--ownership-required',src,c]);exe=out/'app';run(['clang','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-fsanitize=address,undefined','-fno-sanitize-recover=all','-fno-omit-frame-pointer','-no-pie','-I',ROOT/'bootstrap/user_runtime',c,'-o',exe]);z=run([exe]);assert z.stdout==b'17\n23\nbeta\nalpha\n' and not z.stderr;exe.unlink()
result['nominals']=sorted(nominals);result['passed']=True;(out/'summary.json').write_text(json.dumps(result,indent=2)+'\n');print(result)
