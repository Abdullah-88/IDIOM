"""Differential tests for native StdJsonQuery, using independent Python tree oracle."""
import argparse,json,os,random,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS
from .e1_e5_tree_screen import expected

def want(source,index,key):
    parsed=expected(source)
    if parsed in ('invalid\n','limit\n'):return parsed
    rows=[(kind,int(a),int(b),int(p)) for kind,a,b,p in (line.split(':') for line in parsed.splitlines())]
    def display(row):return 'none\n' if row is None else ':'.join(map(str,row))+'\n'
    if not 0<=index<len(rows):return 'none\n'*3
    node=rows[index];first=next((r for r in rows[index+1:] if r[3]==index),None);value=None
    if node[0]=='object':
        data=source.encode()
        for i,r in enumerate(rows[index+1:],index+1):
            if r[0]=='key' and r[3]==index and data[r[1]:r[2]]==key.encode():
                value=rows[i+1];break
    return display(node)+display(first)+display(value)

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rng=random.Random(309)
    docs=['{}','[]','{"a":7,"a":null,"nested":[true]}',' {"雪": {"a": 1},"\\u96ea":2} ','{"x\\\"y": [1,2]}','null','[1,]', '['*33+'0'+']'*33, '{"a":1,"b":2}']
    def gen(d=0):
        if d>3 or rng.randrange(3)==0:return rng.choice([None,True,False,0,-4,'雪','a:b'])
        if rng.randrange(2):return [gen(d+1) for _ in range(rng.randrange(4))]
        return {k:gen(d+1) for k in rng.sample(['a','b','雪','x"y'],rng.randrange(5))}
    docs.extend(json.dumps(gen(),ensure_ascii=bool(i%2)) for i in range(32))
    cases=[]
    for source in docs:
        parsed=expected(source)
        count=0 if parsed in ('invalid\n','limit\n') else len(parsed.splitlines())
        cases.extend((source,i,key) for i,key in [(-1,'"a"'),(0,'"a"'),(count,'"missing"')])
        if count:cases.append((source,rng.randrange(count),rng.choice(['"a"','"雪"','"\\u96ea"','"missing"'])))
    cases += [(docs[3],0,'"雪"'),(docs[3],0,'"\\u96ea"'),(docs[3],2,'"a"'),(docs[4],0,'"x\\\"y"'),(docs[2],0,'"nested"'),(docs[2],9223372036854775807,'"a"'),(docs[2],-9223372036854775808,'"a"')]
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1');results=[]
    def checked(args):
        q=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=120)
        if q.returncode or q.stderr or q.stdout:raise RuntimeError(f'{args}: {q.returncode} {q.stdout} {q.stderr}')
    with tempfile.TemporaryDirectory() as tmp:
        w=Path(tmp);c=w/'query.c';checked([exe,'emit',ROOT/'tests/e2_optional/json_query_driver.idiom',c]);inp=w/'input.json'
        for name,cc,extra in [('gcc','gcc',[]),('clang-san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
            binary=w/name;checked([cc,*FLAGS,'-O2',*extra,'-I',BS/'user_runtime',c,'-o',binary]);bad=[]
            for source,index,key in cases:
                inp.write_bytes(source.encode());q=subprocess.run([str(binary),str(inp),str(index),key],env=env,capture_output=True,text=True,timeout=40);exp=want(source,index,key)
                if (q.returncode,q.stdout,q.stderr)!=(0,exp,''):bad.append({'source':source[:100],'index':index,'key':key,'exit':q.returncode,'observed':q.stdout,'stderr':q.stderr,'expected':exp})
            results.append({'lane':name,'cases':len(cases),'matches':len(cases)-len(bad),'mismatches':bad,'passed':not bad})
    a.output.write_text(json.dumps(results,indent=2)+'\n');print(results);return int(not all(r['passed'] for r in results))
if __name__=='__main__':raise SystemExit(main())
