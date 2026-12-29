#!/usr/bin/env python3
"""Deterministic differential JSON navigation: Python supplies an independent tree oracle."""
import argparse,json,random,os,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();R=Path(__file__).resolve().parents[2];C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(*args):return subprocess.run(list(map(str,args)),env=E,capture_output=True,text=True,timeout=90)
seed=36001;rng=random.Random(seed);rows=[]
def tree(depth):
 kinds=['int','str','bool','null']+(['array','object'] if depth else [])
 k=rng.choice(kinds)
 if k=='int':return rng.randint(-1000000,1000000)
 if k=='str':return rng.choice(['','مرحبا','😀','é','é','a\\b','"quoted"','line\nnext','\x00'])
 if k=='bool':return bool(rng.randrange(2))
 if k=='null':return None
 if k=='array':return [tree(depth-1) for _ in range(rng.randrange(5))]
 return {f'key{i}😀':tree(depth-1) for i in range(rng.randrange(5))}
def nodes(value):
 if isinstance(value,list):return 1+sum(nodes(x) for x in value)
 if isinstance(value,dict):return 1+sum(1+nodes(x) for x in value.values())
 return 1
def dump(x,ascii):return json.dumps(x,ensure_ascii=ascii,separators=(',',':'))
inputs=[]
for i in range(64):
 value=[tree(3) for _ in range(rng.randrange(7))] if i%4 else tree(3)
 ascii=i%2==0;src=dump(value,ascii);expected=[]
 # Calculate preorder index independent of IDIOM's token representation.
 if isinstance(value,list):
  expected=[str(len(value))];pos=1
  for x in value:expected.extend([str(pos),dump(x,ascii)]);pos+=nodes(x)
 else:expected=['not-array']
 inputs.append((src,'\n'.join(expected)+'\n'))
inputs.extend((x,'malformed\n') for x in ['[1,]','[','{"a":}','[01]','[true false]','["\\q"]','[1e]','[1]]'])
c=O/'oracle.c';q=run(C,'emit','--ownership-required',R/'tests/r36_cross/json_oracle.idiom',c);assert q.returncode==0,(q.stdout,q.stderr)
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;q=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',c,'-o',exe);assert q.returncode==0,q.stderr
 for i,(src,expected) in enumerate(inputs):
  q=run(exe,src);ok=(q.returncode,q.stdout,q.stderr)==(0,expected,'');rows.append(dict(case=i,backend=cc,source=src,expected=expected,actual=q.stdout,stderr=q.stderr,passed=ok));
  if not ok:print('FAIL',cc,i,repr(src),repr(expected),repr(q.stdout),repr(q.stderr),flush=True)
summary={'seed':seed,'inputs':len(inputs),'passed':sum(x['passed'] for x in rows),'total':len(rows),'rows':rows};(O/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n');print(summary['passed'], '/',summary['total'],flush=True);raise SystemExit(summary['passed']!=summary['total'])
