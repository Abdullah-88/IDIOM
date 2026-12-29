"""Direct C99 runtime owner-cell qualification; not native IDIOM source admission."""
import subprocess,sys,json,os
from pathlib import Path
here=Path(__file__).resolve().parent; rt=here.parents[1]/'bootstrap/user_runtime'; out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=False)
rows=[]
for cc in ['gcc','clang']:
 for mode in ['optimized','sanitizer']:
  exe=out/f'{cc}-{mode}'; flags=['-O2'] if mode=='optimized' else ['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'];
  q=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread',*flags,'-I',str(rt),str(here/'runtime.c'),'-o',str(exe)],capture_output=True,text=True); assert q.returncode==0,q.stderr
  for case in ['', 'site','binding','corrupt-site','corrupt-binding','stale','raw']:
   q=subprocess.run([str(exe)]+([case] if case else []),capture_output=True,text=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=0:halt_on_error=1' if case else 'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'});
   passed=(q.returncode==0 and '400' in q.stdout and not q.stderr) if not case else (q.returncode!=0 and ('IDIOM-RUNTIME-ERROR' in q.stderr or 'IDIOM-UNHANDLED-ISSUE' in q.stderr) and 'Sanitizer' not in q.stderr and 'runtime error:' not in q.stderr)
   rows.append({'compiler':cc,'mode':mode,'case':case or 'positive','pass':passed,'returncode':q.returncode,'stdout':q.stdout,'stderr':q.stderr});print(cc,mode,case or 'positive',passed,flush=True)
  exe.unlink()
(out/'results.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['pass'] for r in rows),rows
