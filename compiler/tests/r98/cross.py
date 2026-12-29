import subprocess as sp,tempfile,sys,os,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[2]
src=root/'examples/r98'
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for side,(producer,consumer) in enumerate((sys.argv[1:],sys.argv[1:][::-1])):
        env=dict(os.environ,IDIOM_CC=('clang','gcc')[side])
        def run(*args,fail=False):
            p=sp.run(args,env=env,capture_output=True,timeout=60)
            assert (p.returncode>0 if fail else p.returncode==0),p
            return p.stdout
        provider=d/'source.idiom'
        for op,condition in [('greater than',lambda n:n>2),('less than',lambda n:n<2),('at least',lambda n:n>=2),('at most',lambda n:n<=2),('is',lambda n:n==2)]:
            path=d/'selector'
            provider.write_text((src/'select.idiom').read_text().replace('greater than 0',op+' 2'))
            run(producer,'borrow-export',provider,path)
            provider.unlink()
            raw=path.read_bytes()
            assert raw.startswith(b'BORROW2') and b'first' not in raw
            out=d/'program'
            run(consumer,'borrow-use',path,src/'client.idiom','build',out)
            for n in (0,2,3):
                assert run(out,*['x']*n)==(b'-1\n' if condition(n) else b'0\n')
            out.unlink()
            bad=bytearray(raw)
            bad[138]=8
            bad[-65:-1]=hashlib.sha256(bad[:-65]).hexdigest().encode()
            path.write_bytes(bad)
            run(consumer,'borrow-use',path,src/'client.idiom','build',out,fail=True)
            assert not out.exists()
            path.unlink()
        for op,cond in [('is not',lambda n:n!=4),('greater than',lambda n:n>4),('at most',lambda n:n<=4)]:
            folder=d/(op.replace(' ','')+str(side))
            folder.mkdir()
            provider.write_text((src/'choose.idiom').read_text().replace('is not',op))
            run(producer,'resource-binary-template',provider,folder,'observe')
            provider.unlink()
            out=folder/'app'
            run(consumer,'resource-instantiate',root/'examples/r97/client.idiom',folder,out,'observe','observe:Owned=FileResource,Witness=FileResource')
            for n in (3,4,5):
                assert run(out,*['x']*n)==(b'0' if cond(n) else b'-1')+b'\n-1\n0\n0\n0\n'
        print('PASS conditional returns, invalid ordinal refusal and generic predicates',side)
