#!/usr/bin/env python3
import argparse, json, os, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();a.output.mkdir(parents=True);root=Path(__file__).resolve().parents[2];src=Path(__file__).with_name('main.idiom');expected=b'quote: "x"; slash: \\; tab: \t; newline: \n\n';rows=[]
for name,cc,extra in [('gcc','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
    c=a.output/(name+'.c');exe=a.output/name
    q=subprocess.run([a.compiler.resolve(),src,c],capture_output=True);assert q.returncode==0,(q.returncode,q.stderr)
    q=subprocess.run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread',*extra,'-I',root/'bootstrap/user_runtime',c,'-o',exe],capture_output=True);assert q.returncode==0,(q.returncode,q.stderr)
    q=subprocess.run([exe.resolve()],capture_output=True,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'});assert (q.returncode,q.stdout,q.stderr)==(0,expected,b''),(q.returncode,q.stdout,q.stderr)
    rows.append({'lane':name,'passed':True,'bytes':list(q.stdout)})
(a.output/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print('3/3 byte-exact literal execution lanes')
