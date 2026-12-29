#!/usr/bin/env python3
"""Bounded feasibility probes and executable regression cases; not new compiler admission."""
import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True);E=dict(os.environ,IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=90)
def ck(name,ok,detail):rows.append({'name':name,'passed':bool(ok),'detail':detail});print('PASS' if ok else 'FAIL',name,flush=True)
for name,code in [('generic_scalar_probe','S0-T004'),('tzif_probe','E6B-ADM002'),('managed_payload','E6B-ADM001'),('multiple_managed_payload','S0-T004'),('recursive_nonexhaustive','S0-P004')]:
 out=O/(name+'.c');out.write_text('sentinel\n');p=run(C,'emit','--ownership-required',R/'tests/r46'/f'{name}.idiom',out);ck(name+' fenced',p.returncode==2 and code in p.stderr and out.read_text()=='sentinel\n',p.stderr)
for name,strict,want in [('recursive_patterns',True,'7\n'),('managed_payload',False,'first\n42\n')]:
 out=O/(name+'-positive.c');p=run(C,'emit',*(['--ownership-required'] if strict else []),R/'tests/r46'/f'{name}.idiom',out);ck(name+' emission',p.returncode==0,p.stderr)
 if p.returncode:continue
 for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
  exe=O/(name+'-'+cc);p=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',out,'-o',exe);ck(name+' '+cc+' compile',p.returncode==0,p.stderr)
  if p.returncode:continue
  p=run(exe);ck(name+' '+cc+' run',(p.returncode,p.stdout,p.stderr)==(0,want,''),[p.returncode,p.stdout,p.stderr])
summary={'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};(O/'feasibility-summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
