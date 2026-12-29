"""Reuse one source-bearing generic dependency chain across two compiler builds."""
import subprocess as sp,sys,tempfile,os,json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
provider=root/'examples/r75/providers'
with tempfile.TemporaryDirectory() as tmp:
    store=Path(tmp)
    client=store/'client.idiom'
    source=store/'module.idiom'
    for name,deps in [('identity',[]),('relay',['identity'])]:
        source.write_bytes((provider/(name+'.idiom')).read_bytes())
        sp.run([sys.argv[1],'resource-binary-template',source,store,name,*deps],check=True,timeout=30)
        source.unlink()
    initial={p:p.read_bytes() for p in store.glob('*.idt')}
    for family in ('TcpListener','FileResource'):
        sp.run([sys.argv[1],'resource-contract',store,store/(family+'.idsp'),'relay','identity:T='+family,'relay:T='+family],check=True,timeout=30)
    moved=store/'moved'
    moved.mkdir()
    for path in initial:path.rename(moved/path.name)
    for compiler,cc in zip(sys.argv[1:],('gcc','clang')):
        for family,expr,op in [('TcpListener','listen at 0','port'),('FileResource','open at "/dev/zero"','byte')]:
            client.write_text(f'''module Client contains
    routine main of type action implements
        attempt
            create incoming of type {family} set to read resource {expr}
            create ready of type {family} set to relay taking incoming
            show read resource {op} at ready
            show read resource close at ready
        recover taking failure of type FileResourceFailure then
            show "failed"
''')
            out=store/(cc+family)
            env=dict(os.environ,IDIOM_CC=cc)
            folder=store/(cc+family+'Cache');folder.mkdir()
            result=sp.check_output([compiler,'resource-consume',moved,folder,store/(family+'.idsp')],env=env,timeout=60,text=True)
            compiled=Path(result.strip())
            assert {f.suffix for f in compiled.iterdir()}=={'.o','.r60','.pin'}
            moved.rename(store/'offline')
            sp.run([compiler,'resource-link',client,compiled,out,'relay'],check=True,env=env,timeout=60)
            (store/'offline').rename(moved)
            values=sp.check_output([out],timeout=5,text=True).splitlines()
            assert len(values)==2 and values[1]=='0' and (values[0]=='0' if op=='byte' else 0<int(values[0])<=65535),values
            print('PASS',cc,family,'relocated contract and source-free transitive link')
    assert all((moved/p.name).read_bytes()==data for p,data in initial.items())
    assert not list(store.glob('*.o')) and not list(store.glob('*.r60'))
