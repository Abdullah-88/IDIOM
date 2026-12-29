import subprocess as sp,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'editor'))
import idiom_lsp
exe=sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    f=d/'main.idiom'
    def reject(text):
        f.write_text(text)
        messages=[]
        for args in [('check',f),('emit',f,d/'bad.c'),('emit','--ownership-required',f,d/'bad.c')]:
            p=sp.run([exe,*args],capture_output=True,timeout=30)
            assert p.returncode>0 and not (d/'bad.c').exists(),(text,args)
            messages.append(p.stderr.strip())
        assert len(set(messages))==1 and messages[0].startswith(b'IDIOM-S1|'),messages
        return idiom_lsp.check(exe,text,None,{},'file:///main.idiom')[0]
    first=(root/'examples/r100/first.idiom').read_text()
    for bad in ['0','0000','123456789','-1','untyped']:
        text=first.replace('first request within 2000','first request within '+bad)
        error=reject(text)
        row=next(i for i,r in enumerate(text.splitlines()) if 'first request' in r)
        start=text.splitlines()[row].index(bad,text.splitlines()[row].index('within'))
        assert error['code']=='E5-WAIT100' and error['range']==idiom_lsp.span(row,start,start+len(bad))
    graph=(root/'examples/r100/graph.idiom').read_text()
    for bad in ['by','by dependencies','by dependency again','via dependency']:
        assert reject(graph.replace('by dependency',bad))['code']=='E6C-GRAPH099'
    tree=(root/'examples/r100/tree.idiom').read_text()
    reject(tree.replace('                attempt\n','                attempt scope protects\n'))
    reject(tree.replace('position of type integer','position'))
    print('PASS 11 negative source mutations across check, emit and strict emit with graph and timeout editor spans')
