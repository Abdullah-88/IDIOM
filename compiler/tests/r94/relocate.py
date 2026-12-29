"""Cross-host contract bytes and two independent origins without provider source."""
from pathlib import Path
import subprocess as sp,sys,tempfile
root=Path(__file__).resolve().parents[2]
source=(root/'examples/r89/return.idiom').read_text()
provider,main=source.split('    routine main',1)
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    p=d/'provider.idiom'
    p.write_text(provider)
    client=d/'client.idiom'
    client.write_text('module Consumer contains\n    routine main'+main)
    contracts=[d/'a.idb',d/'b.idb']
    for exe,path in zip(sys.argv[1:],contracts):
        sp.run([exe,'borrow-export',p,path],check=True)
    p.unlink()
    assert contracts[0].read_bytes()==contracts[1].read_bytes()
    for exe,path in zip(sys.argv[1:],reversed(contracts)):
        assert sp.check_output([exe,'borrow-use',path,client,'run'],timeout=60)==b'-1\n0\n'
        invalid=d/'missing.idiom'
        invalid.write_text(client.read_text().replace('taking leftFile and rightFile','taking leftFile'))
        out=d/'bad'
        result=sp.run([exe,'borrow-use',path,invalid,'build',out],capture_output=True)
        assert result.returncode and not out.exists()
    print('PASS byte-identical exported contracts, two opposite field origins, cross-toolchain consumers and missing argument rejection')
