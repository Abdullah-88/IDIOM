"""Move and alias chains, graph capacity and template constraints."""
import tempfile,sys,json,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
head=(root/'examples/r80/mutex.idiom').read_text().split('            create')[0]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'test.idiom'
    out=d/'proof'
    def graph(n,move,invalid=False):
        decl=['create gate0 of type mutex set to new mutex']
        for k in range(1,n):
            spec='mutex set to move ' if k<move else 'borrowed mutex set to '
            decl.append(f'create gate{k} of type '+spec+f'gate{k-1}')
        target=0 if invalid else move-1
        unit.write_text(head+''.join('            '+line+'\n' for line in decl+[f'start calculate as a under shared lock gate{n-1}',f'start calculate as b under lock gate{target}']))
        out.write_text('KEEP')
        p=sp.run([sys.argv[1],'semantic','--resource-cfg-check',unit,out],capture_output=True,timeout=15)
        if invalid or n>64:
            assert p.returncode==2 and out.read_text()=='KEEP',(n,move,invalid,p.stderr)
        else:
            assert p.returncode==0,(n,move,p.stderr)
            data=json.loads(out.read_text())
            assert [v['identity'] for v in data['mutex_bindings']]==[-1]*(move-1)+[0]*(n-move+1)
            assert int(data['graph_nodes'][1]['dependencies'],16)==1
    for n in [2,4,8,16,32,64,65]:
        for move in sorted({1,n//2,n}):
            graph(n,move)
            if move>1:graph(n,move,True)
    print('PASS mutex moves, alias chains and 64-slot boundary')
    raw=(root/'examples/r80/descend.idiom').read_text()
    for k,(constraint,family,good) in enumerate([('ByteStream','FileResource',True),('ByteStream','TcpListener',False),('Unknown','FileResource',False),('Resource','FileResource',True)]):
        unit.write_text(raw.replace('conforms to Resource','conforms to '+constraint))
        store=d/str(k);store.mkdir()
        cmd=[sys.argv[1],'resource-pack',unit,store,'descend','--type=Count=integer,Owned='+family]
        p=sp.run(cmd,capture_output=True,timeout=40)
        assert (p.returncode==0)==good and bool(list(store.iterdir()))==good,(constraint,family,p.stderr)
    unit.write_text(raw.replace('remaining minus 1','remaining'))
    store=d/'unsafe';store.mkdir()
    p=sp.run([sys.argv[1],'resource-pack',unit,store,'descend','--type=Count=integer,Owned=FileResource'],capture_output=True,timeout=40)
    assert p.returncode!=0 and not list(store.iterdir()),p.stderr
    print('PASS family membership, unknown constraints and non-decreasing recursion refusal')
