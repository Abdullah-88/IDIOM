"""Binary forwarding of a witness through two independently encoded routines."""
from pathlib import Path
import tempfile,sys,os,subprocess as sp
root=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=d/'provider.idiom'
    code=(root/'examples/r77/observe.idiom').read_text()
    leaf=code.replace('observe','inspectOwner').replace('        create nextOwner of type Owned set to relay taking input\n        give back nextOwner','        give back input')
    top=code.replace('show read resource byte at inspection','for counter of type integer from 9 down to 3 stepping by 3 loop\n            for passIndex of type integer from 7 down to 1 stepping by 2 loop\n                show read resource byte at inspection\n                show read resource byte at witness').replace('relay taking input','inspectOwner taking input and inspection')
    top=top.replace("from 9 down to 3 stepping by 3","from 1 plus 2 times 4 down to 3 stepping by (1 plus 2)").replace("from 7 down to 1 stepping by 2","from (2 plus 1) times 2 plus 1 down to 1 stepping by 2")
    for name,text,dependencies in [('inspectOwner',leaf,[]),('observe',top,['inspectOwner'])]:
        src.write_text(text)
        sp.run([sys.argv[1],'resource-binary-template',src,d,name,*dependencies],timeout=30,check=True)
        src.unlink()
    store=d/'moved'
    store.mkdir()
    for file in d.glob('*.idt'):
        assert b'inspection' not in file.read_bytes()
        file.rename(store/file.name)
    assert len(list(store.glob('*.idt')))==2
    for cc,exe in zip(('gcc','clang'),sys.argv[1:]):
        out=d/cc
        sp.run([exe,'resource-instantiate',root/'examples/r75/providers/client.idiom',store,out,'observe','observe:Owned=FileResource,Witness=FileResource','inspectOwner:Owned=FileResource,Witness=FileResource'],env=dict(os.environ,IDIOM_CC=cc),check=True,timeout=60)
        assert sp.check_output([out],timeout=5)==b'0\n'*25+b'-1\n0\n0\n'
        print('PASS',cc,'nested stepped loop and witness forwarded in relocated source-independent templates')
    for old,new in [('2 times 4','9999 times 2'),('1 plus 2 times 4','1 minus 2'),('by (1 plus 2)','by (1 minus 1)'),('by (1 plus 2)','by (1 plus 2'),('by 2 loop','by input loop'),('counter of type integer','counter')]:
        src.write_text(top.replace(old,new))
        p=sp.run([sys.argv[1],'resource-binary-template',src,d,'observe','inspectOwner'],capture_output=True,timeout=30)
        assert p.returncode and not list(d.glob('*.idt')),(old,new,p)
    print('PASS rejected overflow, underflow, zero step, unmatched parentheses, nonconstant and implicit types')
