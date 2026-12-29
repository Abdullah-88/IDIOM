#!/usr/bin/env python3
"""Type-directed nominal contract specialization, exact lexeme preservation and bounds."""
import json,os,subprocess,sys,random
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
def run(*cmd):return subprocess.run(list(map(str,cmd)),env=E,capture_output=True,text=True,timeout=90)
def ck(n,ok,detail=None):rows.append({'case':n,'passed':bool(ok),'detail':detail});print('PASS' if ok else 'FAIL',n,flush=True)
src=R/'tests/r47/generic_json.idiom';a=O/'ordinary.c';b=O/'strict.c';p=run(C,'emit',src,a);q=run(C,'emit','--ownership-required',src,b);ck('ordinary and strict C99 equality',p.returncode==q.returncode==0 and a.read_bytes()==b.read_bytes(),[p.stderr,q.stderr]);assert p.returncode==q.returncode==0
# Preserve raw lexical content, including duplicate keys and exact decimal spelling.
cases=[('hello',' {"a":1} ','{"a":1}'),('a"b\\c\n',' [true, null, -1.2300e+02] ','[true,null,-1.2300e+02]'),('é😀',' "a b" ','"a b"'),('',' null ','null'),('control\t','{"x":1,"x":2}','{"x":1,"x":2}'),('backslash\\','true','true'),('x','false','false'),('x','0','0'),('x','-0','-0'),('x','01',None),('x','[1,]',None),('x','{"a":}',None),('x','true false',None),('x','"bad\\q"',None),('x','',None),('x','['*33+'0'+']'*33,None),('x','['*32+'0'+']'*32,'['*32+'0'+']'*32),('x','"'+'a'*65535+'"',None)]
for cc,flags in [('gcc',['-O2']),('clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
 exe=O/cc;p=run(cc,'-std=c99','-pedantic-errors','-pthread',*flags,'-I',R/'bootstrap/user_runtime',b,'-o',exe);ck(cc+' compile',p.returncode==0,p.stderr);assert p.returncode==0
 for i,(s,raw,compact) in enumerate(cases):
  # The enclosing array/object increases depth by one.
  structural=compact is not None and not (raw.startswith('['*32) and raw.endswith(']'*32))
  want=['42',('"'+''.join(chr(92)+'u%04x'%ord(c) if ord(c)<32 else chr(92)+c if c in ('"',chr(92)) else c for c in s)+'"'),compact if compact is not None else 'absent','[42,-7]',f'[{compact},null]' if structural else 'absent',f'{{"x":{compact},"x":null}}' if structural else 'absent','[]','{}','absent']
  p=run(exe,s,raw);ck(f'{cc} case {i}',(p.returncode,p.stdout,p.stderr)==(0,'\n'.join(want)+'\n',''),None if (p.returncode,p.stdout,p.stderr)==(0,'\n'.join(want)+'\n','') else [p.returncode,p.stdout[:200],p.stderr[:200],want[1:3]])
# A nonconforming scalar cannot enter this contract. Preserve sentinel output.
for source,name in [('module NoContract contains\n    import serializeJson from StdJsonSerialize\n    routine main of type action implements\n        show serializeJson taking 42\n','scalar'),('module NoContract contains\n    import serializeJson from StdJsonSerialize\n    blueprint Item defines\n        property value of type integer\n    routine main of type action implements\n        create thing of type Item set to build Item providing\n            value as 42\n        show serializeJson taking thing\n','record')]:
 pth=O/(name+'.idiom');pth.write_text(source);dest=O/(name+'.c');dest.write_text('KEEP\n');p=run(C,'emit','--ownership-required',pth,dest);ck(name+' nonconforming rejected',p.returncode==2 and dest.read_text()=='KEEP\n',p.stderr)
summary={'total':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};(O/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['total']);raise SystemExit(summary['passed']!=summary['total'])
