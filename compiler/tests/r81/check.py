"""R81 compiler integration."""
import json,sys,subprocess as sp,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r81'
exe=Path(sys.argv[1]).resolve()
def run(*args,fail=False):
    p=sp.run([exe,*args],text=True,timeout=45,capture_output=True)
    assert p.returncode in ((2,3) if fail else (0,)),(args,p.returncode,p.stderr[:300])
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'bad.idiom'
    out=d/'output'
    def reject(s):
        unit.write_text(s)
        out.write_bytes(b'keep')
        for args in ([],['--ownership-required']):
            run('emit',*args,unit,out,fail=True)
            assert out.read_bytes()==b'keep'
    f=src/'critical.idiom'
    assert run('run',f)=='0\n'*3
    run('semantic','--resource-cfg-check',f,out)
    nodes=json.loads(out.read_text())['graph_nodes']
    assert [int(x['dependencies'],16) for x in nodes]==[0,0,3],nodes
    for old,new in [('moved and entries','indexData and moved'),('moved and entries','gate and totals'),('taking moved and entries','taking moved'),('lock writer','lock reader'),('taking moved and entries','taking moved and missing'),('            send','        send'),('writer of type borrowed mutex','writer of type mutex')]:
        reject(f.read_text().replace(old,new))
    print('PASS typed mutex formals, canonical shared and exclusive dependencies, moved and duplicate refusal')
    f=src/'multiple.idiom'
    assert run('run',f)=='0\n-1\n'
    assert run('run',f,'--','x')=='-1\n0\n'
    for name in ['rightFile','leftFile']:
        reject(f.read_text().replace('create other',f'show read resource close at {name}\n            create other'))
    reject(f.read_text().replace('taking rightFile and leftFile','taking rightFile and absent'))
    print('PASS repeated dynamic projections and closure conflicts')
    f=src/'failure.idiom'
    assert run('run',f)=='before\ntrue\n1\nbefore\nfalse\n1\nbefore\ntrue\n1\n'
    assert run('run',f,'--','fail')=='stop\n'
    reject(f.read_text().replace('set available from content from current to flag','set content from current to second'))
    reject(f.read_text().replace('raise TaskFailure','raise AsyncFailure'))
    reject(f.read_text().replace('type TaskFailure then','type AsyncFailure then'))
    print('PASS nested field loans, disjoint updates and graph rollback on typed worker failure')
    bundle=d/'bundle'
    run('debug','--build',f,bundle)
    line=next(i for i,s in enumerate(f.read_text().splitlines(),1) if 'send current' in s)
    mapped=run('debug','--source',bundle,str(line))
    assert mapped.count('send current')==3,mapped
    assert 'start produce' in run('debug','--source',bundle)
    assert run('review',src/'critical.idiom',src/'multiple.idiom').count('fmt=0 lint=0')==2
    print('PASS multi-site source mapping and batch review')
    f=src/'duplex.idiom'
    assert run('run',f)=='missing process argument\n'
    for arg in ['', 'a b; $PATH', 'a'*100000]:
        assert run('run',f,'--',arg)=='started\n'+arg
    reject(f.read_text().replace('index 0','index missing'))
    f=src/'dns.idiom'
    assert set(run('run',f).splitlines())=={'127.0.0.1'}
    reject(f.read_text().replace('await','cancel'))
    print('PASS finite process stdin, captured output, missing input recovery and numeric DNS results')
    store=d/'store';cache=d/'cache'
    store.mkdir();cache.mkdir()
    text=(root/'examples/r80/descend.idiom').read_text()
    unit.write_text(text.replace('Owned and Count where','Owned and Count and Alias where').replace('where Owned','where Alias is same type as Owned and Owned').replace('giving back Owned','giving back Alias'))
    run('resource-template',unit,store,'descend')
    plan=d/'contract'
    binding='descend:Count=integer,Owned=FileResource,Alias=FileResource'
    run('resource-contract',store,plan,'descend',binding)
    path=Path(run('resource-consume',store,cache,plan).strip())
    assert run('resource-specialize',store,cache,'descend',binding).strip()==str(path)
    run('resource-specialize',store,cache,'descend',binding.replace('Alias=FileResource','Alias=TcpResource'),fail=True)
    raw=plan.read_bytes()
    for data in [b'',raw[:-1],raw+b'x',raw[:10]+b'!'+raw[11:]]:
        plan.write_bytes(data)
        run('resource-consume',store,cache,plan,fail=True)
    plan.write_bytes(raw)
    (store/'descend.idt').unlink()
    run('resource-template',root/'examples/r80/descend.idiom',store,'descend')
    run('resource-consume',store,cache,plan,fail=True)
    run('resource-link',root/'examples/r80/client.idiom',path,d/'exe','descend')
    assert sp.check_output([d/'exe'],timeout=5)==b'0\n'
    print('PASS binary binding contract, type equality, changed provider and corrupt contract refusal, independent link')
    f=src/'restore.idiom'
    assert run('run',f)=='-1\ndone\n'
    reject(f.read_text().replace('taking replacement','taking original'))
    reject(f.read_text().replace('perform inspectInput taking replacement','show read resource close at replacement\n            perform inspectInput taking replacement'))
    unit.write_text(f.read_text().replace('/dev/null/absent','/dev/null'))
    assert run('run',unit)=='0\ndone\n'
    unit.write_text(f.read_text().replace('"/dev/null"','"/dev/null/missing"'))
    failed=sp.run([exe,'run',unit],timeout=30,capture_output=True)
    assert failed.returncode==1 and not failed.stdout and b'cannot open file' in failed.stderr,failed
    print('PASS fresh recovery frame, invalid owner refusal, successful join and secondary failure')
