"""Exhaust all access vectors over two locks and three tasks."""
import itertools,json,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
head=(root/'examples/r79/mixed.idiom').read_text().split('            start')[0]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'access.idiom'
    out=src.with_suffix('.json')
    modes=list(itertools.product(range(3),repeat=2))
    total=0
    for access in itertools.product(modes,repeat=3):
        lines=[]
        expected=[]
        for i,row in enumerate(access):
            clause=''.join((' under shared lock ' if mode==1 else ' under lock ')+name for name,mode in zip(('leftKey','rightKey'),row) if mode)
            lines.append(f'            start calculate as worker{i}'+clause+'\n')
            expected.append(sum(1<<j for j in range(i) if any(x*y>=2 for x,y in zip(row,access[j]))))
        src.write_text(head+''.join(lines))
        subprocess.run([sys.argv[1],'semantic','--resource-cfg-check',src,out],check=True,timeout=10)
        actual=[int(node['dependencies'],16) for node in json.loads(out.read_text())['graph_nodes']]
        assert actual==expected,(access,expected,actual)
        total+=1
    print('PASS',total,'shared/exclusive/absent combinations compared with independent conflict calculation')
