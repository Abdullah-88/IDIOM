#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];src=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
for cc in ('gcc','clang'):
 exe=out/cc;opt=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer']
 z=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime'),*opt,'-DR55_EMISSION="'+str(src)+'"',str(Path(__file__).with_name('fault_driver.c')),'-o',str(exe)],env=env,capture_output=True,timeout=120);assert z.returncode==0,(z.stdout,z.stderr)
 for target in range(1,4):
  for mode in range(6):
   values=['0\n0\n']*3
   if mode:values[target-1]=('0\n' if mode==4 else '')+f'caught{target-1}\n'
   expected=(''.join(values)+'done\n').encode()*40
   z=subprocess.run([str(exe),str(target),str(mode)],env=env,capture_output=True,timeout=120);ok=z.returncode==0 and z.stdout==expected and not z.stderr;rows.append(dict(cc=cc,region=target,mode=mode,passed=ok,repetitions=40,rc=z.returncode,stderr=z.stderr.decode(errors='replace')[:500]));print(rows[-1],flush=True)
(out/'summary.json').write_text(json.dumps(dict(passed=sum(r['passed'] for r in rows),cases=len(rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
