"""Differential test of recursive IDIOM JSON values, using Python's independent JSON parser."""
from pathlib import Path
import json,os,random,re,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[2]; EXE=Path(sys.argv[1]).resolve(); OUT=Path(sys.argv[2]); rows=[]
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
LANES=[('gcc','-O2'),('clang','-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer')]
ENV=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=90,env=ENV);return [p.returncode,p.stdout,p.stderr]
def ck(case,got,want):
 ok=got==want;rows.append(dict(case=case,got=got,want=want,passed=ok));print('PASS' if ok else 'FAIL',case,'' if ok else got,flush=True);return ok
rng=random.Random(20261209)
def val(d):
 choices=[None,True,False,0,-123,1.2e-9,'','a\nb','"\\','é','😀']
 if d>0:
  if rng.randrange(4)==0:return [val(d-1) for _ in range(rng.randrange(5))]
  if rng.randrange(4)==0:return {rng.choice(['x','y','z','é','a"b','😀']):val(d-1) for _ in range(rng.randrange(5))}
 return rng.choice(choices)
inputs=['null','true','false','-0','-12.340e+005','"\\u0000"','"\\ud800"','{}','[]','[[],{},null,[],{}]','{"a":1,"a":2,"\\u0061":3}',' { "x" : [ { "y" : ["é",-1,true,false,null] } ] } ','['*32+'0'+']'*32,'['*33+'0'+']'*33,'[0,]','{"a":}','"\\x"','[true false]','{"a":1,}','01','1e','-','', ' '*65537+'null','['+','.join('0' for _ in range(2048))+']']
inputs.extend(json.dumps(val(5),ensure_ascii=bool(i%2),separators=(',',':') if i%3 else (', ',': ')) for i in range(75))
# Standard Python decoder validates grammar; an independent lexer retains raw key/string/number spellings.
lex=re.compile(r'"(?:[^"\\\x00-\x1f]|\\.)*"|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null|[\[\]{}:,]')
def expected(s):
 if len(s.encode())>65536:return 'limit\n'
 try:json.loads(s)
 except (ValueError,RecursionError):return 'invalid\n'
 depth=0;count=0;tokens=[]
 for t in lex.findall(s):
  if t in ('{','['):
   depth+=1;count+=1
   if depth>32:return 'limit\n'
  elif t in ('}',']'):depth-=1
  elif t not in (':',','):count+=1
  if t not in (':',','):tokens.append(t)
 if count>2048:return 'limit\n'
 return '\n'.join(tokens)+'\n'
with tempfile.TemporaryDirectory() as td:
 w=Path(td);c=w/'tree.c';src=ROOT/'tests/e2_recursive_r4c/json_tree.idiom';q=run([EXE,'emit',src,c]);ck('emit',q,[0,'',''])
 if q[0]==0:
  for n,(cc,*args) in enumerate(LANES):
   b=w/f'tree-{n}';q=run([cc,*FLAGS,*args,'-I',ROOT/'bootstrap/user_runtime',c,'-o',b])
   if ck(f'lane {n} build',q,[0,'','']):
    for i,s in enumerate(inputs):
     f=w/'input.json';f.write_bytes(s.encode());ck(f'lane {n} input {i}',run([b,f]),[0,expected(s),''])
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
