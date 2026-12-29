"""All directed three-node dependency sets and reader masks for two overlapping locks."""
import itertools,json,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
head=(root/'examples/r76/locks.idiom').read_text().split('            start')[0]
names=['alpha','beta','gamma']
locks=[{'leftKey'},{'leftKey','rightKey'},{'rightKey'}]
pairs=list(itertools.permutations(range(3),2))
accepted=0
with tempfile.TemporaryDirectory() as td:
    src=Path(td)/'graph.idiom'
    report=src.with_suffix('.json')
    for mask,edges in itertools.product(range(8),range(64)):
        code=head
        deps=[set() for _ in names]
        for i,name in enumerate(names):
            shared='shared ' if mask>>i&1 else ''
            code+=f'            start calculate as {name} under {shared}lock '+ ' and '.join(sorted(locks[i]))
            deps[i]={j for k,(u,j) in enumerate(pairs) if u==i and edges>>k&1}
            if deps[i]:code+=' after '+' and '.join(names[j] for j in sorted(deps[i]))
            code+='\n'
            deps[i].update(j for j in range(i) if locks[i]&locks[j] and not (shared and mask>>j&1))
        valid=any(all(order.index(j)<order.index(i) for i in range(3) for j in deps[i]) for order in itertools.permutations(range(3)))
        src.write_text(code)
        report.write_text('KEEP')
        p=subprocess.run([sys.argv[1],'semantic','--resource-cfg-check',src,report],capture_output=True,timeout=10)
        if valid:
            assert not p.returncode,(code,p.stderr)
            assert [int(node['dependencies'],16) for node in json.loads(report.read_text())['graph_nodes']]==[sum(1<<j for j in d) for d in deps],code
            accepted+=1
        else:
            assert p.returncode==2 and report.read_text()=='KEEP',(code,p.stderr)
print('PASS 512 dependency graphs checked against all six serial orders,',accepted,'admitted,',512-accepted,'cycles rejected')
