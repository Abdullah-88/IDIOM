"""Independent runtime argument-set oracle, including optional parents."""
from pathlib import Path
import itertools,subprocess as sp,sys,json,tempfile
base=Path(__file__).resolve().parents[2]
head=(base/'examples/r80/mutex.idiom').read_text().split('            start')[0]
tests=[('',set(range(7)))]
for n in [0,1,3,5]:
    for op,pred in [('at least',lambda x:x>=n),('at most',lambda x:x<=n),('is',lambda x:x==n)]:
        tests.append((f' when number of arguments {op} {n}',{x for x in range(7) if pred(x)}))
ok=bad=0
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'guards.idiom'
    out=src.with_suffix('.json')
    for (a,sa),(b,sb),optional in itertools.product(tests,tests,[True,False]):
        suffix=' if active' if optional else ''
        src.write_text(head+'\n            start calculate as alpha under shared lock moved'+a+'\n\n            start calculate as beta under shared lock indexData after alpha'+suffix+b+'\n')
        out.write_text('KEEP')
        p=sp.run([sys.argv[1],'semantic','--resource-cfg-check',src,out],timeout=15,capture_output=True)
        if optional or sb<=sa:
            assert p.returncode==0,(a,b,optional,p.stderr)
            graph=json.loads(out.read_text())['graph_nodes']
            assert [int(n['dependencies'],16) for n in graph]==[0,1]
            assert [n['line'] for n in graph]==[i for i,line in enumerate(src.read_text().splitlines(),1) if line.strip().startswith('start ')],graph
            ok+=1
        else:
            assert p.returncode==2 and out.read_text()=='KEEP',(a,b,optional,p.stderr)
            bad+=1
print('PASS guard coverage, aliases and original rows',ok,'admitted',bad,'rejected')
