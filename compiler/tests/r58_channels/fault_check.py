#!/usr/bin/env python3
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2];src=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True);rows=[]
env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
for cc in ('gcc','clang'):
 for profile in ('fifo','cancel'):
  exe=out/(cc+'-'+profile);flags=['-O2'] if cc=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie'];flags+=['-DR58_CANCEL_PROFILE'] if profile=='cancel' else [];z=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(root/'bootstrap/user_runtime'),*flags,'-DR58_CHANNEL_EMISSION="'+str(src/(profile+'.c'))+'"',str(Path(__file__).with_name('fault_driver.c')),'-o',str(exe)],env=env,capture_output=True,timeout=120);assert z.returncode==0,(z.stdout,z.stderr)
  for mode in (0,1,2):
   expected=(b'0\n0\n' if profile=='cancel' else b'7\n-3\n0\n2147483647\n-2147483648\n0\n')*100 if not mode else b''
   z=subprocess.run([str(exe),str(mode)],env=env,capture_output=True,timeout=120);ok=z.returncode==0 and z.stdout==expected and not z.stderr;rows.append(dict(cc=cc,profile=profile,mode=mode,repetitions=100,passed=ok,rc=z.returncode,stderr=z.stderr.decode(errors='replace')[:500]));print(rows[-1],flush=True)
(out/'summary.json').write_text(json.dumps(dict(cases=len(rows),passed=sum(r['passed'] for r in rows),rows=rows),indent=2)+'\n');raise SystemExit(not all(r['passed'] for r in rows))
