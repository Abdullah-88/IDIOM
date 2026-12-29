#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];src=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True);rows=[]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
for cc in ('gcc','clang'):
 exe=out/cc;flags=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'];z=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime'),*flags,'-DR56_EMISSION="'+str(src)+'"',str(Path(__file__).with_name('fault_driver.c')),'-o',str(exe)],env=env,capture_output=True,timeout=120);assert z.returncode==0,(z.stdout,z.stderr)
 for mode,limit in [(0,1),(1,3),(2,2),(3,2),(4,2)]:
  for pos in range(1,limit+1):
   expected=b'-1\n0\n0\n0\ndone\n' if not mode else (b'-1\n' if mode==3 and pos==2 else b'-1\n0\n'+(b'0\n' if pos==2 else b'') if mode==4 else b'')+b'caught\ndone\n';z=subprocess.run([str(exe),str(mode),str(pos)],env=env,capture_output=True,timeout=120);ok=z.returncode==0 and z.stdout==expected*40 and not z.stderr;rows.append(dict(cc=cc,mode=mode,position=pos,repetitions=40,passed=ok,rc=z.returncode,stderr=z.stderr.decode(errors='replace')[:500]));print(rows[-1],flush=True)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
