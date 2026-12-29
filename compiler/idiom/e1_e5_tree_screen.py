"""Independent tokenizer + recursive tree oracle for the flat native JSON AST."""
import argparse,json,os,random,re,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS
TOKEN=re.compile(r'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|true|false|null|[{}\[\],:]')
def expected(s):
    if len(s.encode())>65536:return 'limit\n'
    try:json.loads(s,parse_constant=lambda c:(_ for _ in ()).throw(ValueError(c)))
    except ValueError:return 'invalid\n'
    tokens=list(TOKEN.finditer(s));i=0;rows=[];offset=lambda p:len(s[:p].encode())
    def parse(parent,depth=0,key=False):
        nonlocal i
        t=tokens[i];i+=1;v=t.group();j=len(rows)
        kind='key' if key else {'{':'object','[':'array','true':'true','false':'false','null':'null'}.get(v,'string' if v.startswith('"') else 'number')
        rows.append([kind,offset(t.start()),offset(t.end()),parent])
        if v in ('{','['):
            if depth>=32:raise OverflowError
            closer='}' if v=='{' else ']'
            if tokens[i].group()!=closer:
                while True:
                    if v=='{':parse(j,depth+1,True);assert tokens[i].group()==':';i+=1
                    parse(j,depth+1)
                    if tokens[i].group()==closer:break
                    assert tokens[i].group()==',';i+=1
            rows[j][2]=offset(tokens[i].end());i+=1
    try:parse(-1)
    except OverflowError:return 'limit\n'
    assert i==len(tokens)
    if len(rows)>2048:return 'limit\n'
    return ''.join(':'.join(map(str,r))+'\n' for r in rows)
def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rng=random.Random(561)
    cases=[' {} ','[]','{"a":[1,true,null,"é"],"a":{}}','"\\uD800"','-1.25e-8','["a:b",{"a:b":"x"}]','[1,]','{"a" 1}','false','null','['*32+'true'+']'*32,'['*33+'true'+']'*33,'['+','.join(['0']*2047)+']','['+','.join(['0']*2048)+']',' '*65536+'0']
    def gen(d=0):
        if d>4 or rng.randrange(3)==0:return rng.choice([None,True,False,-33,1.25e-6,'a:b','\\"雪🌿',''])
        if rng.randrange(2):return [gen(d+1) for _ in range(rng.randrange(4))]
        return {f'{i}雪':gen(d+1) for i in range(rng.randrange(4))}
    cases.extend(json.dumps(gen(),ensure_ascii=bool(i%2),indent=2 if i%3==0 else None) for i in range(65))
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');rows=[]
    with tempfile.TemporaryDirectory(prefix='idiom-tree-') as td:
        w=Path(td);c=w/'tree.c';q=subprocess.run([str(exe),'emit',str(ROOT/'tests/e1_e5_closure/json_tree.idiom'),str(c)],env=env,capture_output=True,text=True,timeout=90)
        if q.returncode:raise RuntimeError(q.stderr)
        for cc,flags in [('gcc',[]),('clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            binary=w/cc;q=subprocess.run([cc,*FLAGS,'-O2',*flags,'-I',str(BS/'user_runtime'),str(c),'-o',str(binary)],env=env,capture_output=True,text=True,timeout=90)
            if q.returncode:raise RuntimeError(q.stderr)
            bad=[]
            for i,s in enumerate(cases):
                inp=w/'case.json';inp.write_bytes(s.encode());q=subprocess.run([str(binary),str(inp)],env=env,capture_output=True,text=True,timeout=40);want=expected(s)
                if q.returncode or q.stderr or q.stdout!=want:bad.append({'case':i,'input':s[:100],'exit':q.returncode,'stderr':q.stderr,'observed':q.stdout[:200],'expected':want[:200]})
            rows.append({'toolchain':cc,'cases':len(cases),'matches':len(cases)-len(bad),'mismatches':bad,'passed':not bad})
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print(rows);return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
