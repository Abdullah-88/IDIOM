"""Rebuild clients from independent contracts on the opposite toolchain."""
import os,sys,tempfile,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r97'
hosts=sys.argv[1:]
assert len(hosts)==2
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    exports=[]
    for k,host in enumerate(hosts):
        out=d/str(k)
        out.mkdir()
        provider=d/'unit.idiom'
        provider.write_bytes((src/'choose.idiom').read_bytes())
        sp.run([host,'resource-binary-template',provider,out,'observe'],check=True)
        provider.write_bytes((src/'provider.idiom').read_bytes())
        sp.run([host,'borrow-export',provider,out/'pair.idb'],check=True)
        provider.unlink()
        exports.append(out.rename(d/f'package{k}'))
    assert (exports[0]/'pair.idb').read_bytes()==(exports[1]/'pair.idb').read_bytes()
    for k,(host,package) in enumerate(zip(hosts,reversed(exports))):
        binary=d/f'client{k}'
        env=dict(os.environ,IDIOM_CC=['gcc','clang'][k])
        sp.run([host,'resource-instantiate',src/'client.idiom',package,binary,'observe','observe:Owned=FileResource,Witness=FileResource'],env=env,check=True)
        for n in range(12):
            assert sp.check_output([binary]+['a']*n)==(b'0' if n==4 else b'-1')+b'\n-1\n0\n0\n0\n'
        assert sp.check_output([host,'borrow-use',package/'pair.idb',root/'examples/r93/client.idiom','run'],env=env)==b'-1\n-1\n'
    print('PASS relocated generic equality opcode and borrowed alias chains, both producer/consumer directions')
