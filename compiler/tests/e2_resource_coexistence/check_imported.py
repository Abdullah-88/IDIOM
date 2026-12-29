#!/usr/bin/env python3
"""Imported generic optional alongside mutable custom and immutable built-in resources."""
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];compiler=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir();src=Path(__file__).resolve().parent/'imported/Start.idiom'
env={**os.environ,'IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib'),'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'}
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime')]
def run(cmd):
 q=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=180,env=env);assert q.returncode==0 and not q.stderr,(q.returncode,q.stdout,q.stderr);return q
c=out/'program.c';j=out/'graph.json';strict=out/'strict.c';run([compiler,'emit',src,c]);run([compiler,'emit','--ownership-required',src,strict]);assert c.read_bytes()==strict.read_bytes();run([compiler,'semantic','--ownership-required',src,j]);g=json.loads(j.read_text())['operation_cfg'];bindings=g['resource_binding_provenance'];assert len(bindings)==4 and sum(bool(x.get('owner_cell')) for x in bindings)==1
rows=[]
for cc in ('gcc','clang'):
 for mode in ('optimized','sanitizer'):
  ex=out/f'{cc}-{mode}';run([cc,*flags,*(['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie']),c,'-o',ex]);r=run([ex]);assert r.stdout=='45\n1\n0\n0\n2\n3\n2\n3\nmixed passed\n';ex.unlink();rows.append({'compiler':cc,'mode':mode,'passed':True,'stdout':r.stdout})
(out/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print('4/4 imported mixed-resource execution lanes passed')
