"""Native JSON syntax differential screen, with independent Python oracle."""
import argparse,json,os,random,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rng=random.Random(56271)
    tests=['',' ','null','true','false','True','NaN','Infinity','-Infinity','[]','{}','[ ]','{ }','[1,]','{"a":1,}','{"a":1,"a":2}','{"a" 1}','{1:2}','[1 2]','[1}','[','{','"','"x"','"\\u0000"','"\\uD800"','"\\uD83D\\uDE00"','"\\u12G4"','"\\u12"','"\\x"','"\\/"','"\\b\\f\\n\\r\\t"','"é🌿"','"a\nb"','0','-0','00','01','-01','+1','1.0','1.','1e','1E+','1e-2','-1.25E+9','1e99999','1 2','nullx','\t\r\n true \t','\u00a0true','true\x0b','\ufeff{}']
    def value(depth=0):
        kind=rng.randrange(6 if depth<4 else 4)
        if kind==0:return rng.choice([None,True,False])
        if kind==1:return rng.randint(-10**22,10**22)
        if kind==2:return rng.choice([0.5,-0.25,2.3e-10,1.2e20])
        if kind==3:return ''.join(rng.choice('abc 0\\"\n\t雪🌿') for _ in range(rng.randrange(18)))
        if kind==4:return [value(depth+1) for _ in range(rng.randrange(5))]
        return {f'k{i}':value(depth+1) for i in range(rng.randrange(5))}
    for i in range(200):
        s=json.dumps(value(),ensure_ascii=bool(i%2),separators=(',',':') if i%3==0 else None);tests.append(s)
        k=rng.randrange(len(s));tests.append(s[:k]+rng.choice(['#',',','"','[',']','{','}',':',' ','0','\\'])+s[k+1:])
    tests += ['['*d+'0'+']'*d for d in [31,32,33,64]]
    tests += [' '*65535+'0',' '*65536+'0','"'+'a'*65534+'"','"'+'a'*65535+'"']
    def expected(s):
        if len(s.encode())>65536:return 'limit'
        try:json.loads(s,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        except (ValueError,RecursionError):return 'invalid'
        if s.startswith('['*33):return 'limit'
        return 'valid'
    expect=[expected(s) for s in tests]
    src='''module JsonDifferential contains
    import JsonValidation from StdJson
    import jsonValidate from StdJson
    routine main of type action implements
        create mutable i of type integer set to 0
        while i less than number of arguments loop
            create pathText of type string set to argument at index i
            create inputText of type string set to read file at pathText
            create status of type JsonValidation set to jsonValidate taking inputText
            match status with
                when JsonValid then
                    show "valid"
                when JsonInvalid then
                    show "invalid"
                when JsonLimit then
                    show "limit"
            set i to i plus 1
'''
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    rows=[]
    with tempfile.TemporaryDirectory(prefix='idiom-json-') as td:
        w=Path(td);source=w/'main.idiom';source.write_text(src);c=w/'main.c';paths=[]
        for i,s in enumerate(tests):
            f=w/f'v{i}.json';f.write_bytes(s.encode());paths.append(str(f))
        q=subprocess.run([str(exe),'emit',str(source),str(c)],env=env,capture_output=True,text=True,timeout=90)
        if q.returncode:raise RuntimeError(q.stderr)
        for cc,flags in [('gcc',[]),('clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            b=w/cc;q=subprocess.run([cc,*FLAGS,'-O2',*flags,'-I',str(BS/'user_runtime'),str(c),'-o',str(b)],env=env,capture_output=True,text=True,timeout=90)
            if q.returncode:raise RuntimeError(q.stderr)
            q=subprocess.run([str(b),*paths],env=env,capture_output=True,text=True,timeout=120);actual=q.stdout.splitlines();bad=[{'index':i,'input':s[:150],'expected':e,'actual':actual[i] if i<len(actual) else None} for i,(s,e) in enumerate(zip(tests,expect)) if i>=len(actual) or actual[i]!=e]
            rows.append({'toolchain':cc,'cases':len(tests),'matches':len(tests)-len(bad),'exit':q.returncode,'stderr':q.stderr,'mismatches':bad,'passed':not bad and len(actual)==len(tests) and q.returncode==0 and not q.stderr})
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(json.dumps(rows,indent=2));return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
