"""Generated C99 sanitizer execution for the positive native field fixtures."""
import argparse, json, os, subprocess, tempfile
from pathlib import Path
from check import POS as NAMES,ROOT
POS={name:"nested restored" for name in NAMES}

def main():
 p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();compiler=a.compiler.resolve();rows=[]
 with tempfile.TemporaryDirectory() as td:
  work=Path(td)
  for name,stdout in POS.items():
   src=ROOT/'tests/e6_nested'/f'{name}.idiom';cfile=work/f'{name}.c'
   e=subprocess.run([str(compiler),'emit','--ownership-required',str(src),str(cfile)],capture_output=True,timeout=60)
   for cc in ('gcc','clang'):
    row={'case':name,'cc':cc,'passed':False}
    try:
     assert e.returncode==0,e
     exe=work/f'{name}-{cc}';z=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O1','-g','-fno-omit-frame-pointer','-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-I',str(ROOT/'bootstrap/user_runtime'),str(cfile),'-o',str(exe)],capture_output=True,timeout=90);assert z.returncode==0,z
     z=subprocess.run([str(exe)],env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'},capture_output=True,timeout=60);assert z.returncode==0 and z.stdout==(stdout+'\n').encode() and not z.stderr,z
     row['passed']=True
    except Exception as e2:row['error']=repr(e2)
    rows.append(row)
 result={'cases':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print({k:v for k,v in result.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(result['passed']!=len(rows))
if __name__=='__main__':raise SystemExit(main())
