import subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for i,(producer,consumer) in enumerate([sys.argv[1:],sys.argv[1:][::-1]]):
        src=d/'source.idiom'
        src.write_text((root/'examples/r101/limit.idiom').read_text())
        blob=d/f'body{i}'
        cmd=[sys.executable,root/'tools/expression101.py','compile',producer,src]
        sp.run([*cmd,blob],check=True)
        src.unlink()
        assert b'scaled' not in blob.read_bytes() and b'left' not in blob.read_bytes()
        for a,b in ((2,3),(5,1)):
            limit=(a+1)*b+2
            contract=d/f'choice{i}_{a}'
            binary=d/f'app{i}_{a}'
            sp.run([consumer,'specialize-bound',blob,str(a),str(b),'--','borrow-export',root/'examples/r99/select.template',contract],check=True)
            sp.run([consumer,'borrow-use',contract,root/'examples/r98/client.idiom','build',binary],check=True)
            for width in (limit,limit+1):
                assert sp.check_output([binary]+['x']*width)==(b'-1\n' if width>limit else b'0\n')
        src.write_text((root/'examples/r101/limit.idiom').read_text().replace('base of type integer','base'))
        assert sp.run([*cmd,d/'bad'],capture_output=True).returncode!=0
        assert not (d/'bad').exists()
    assert (d/'body0').read_bytes()==(d/'body1').read_bytes()
print('PASS independent typed integer expression body, native specialization in both directions after deleting provider, missing type refusal')
