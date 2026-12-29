from pathlib import Path
import sys,subprocess as sp,tempfile
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'editor'))
import idiom_lsp
src=(root/'examples/r101/channel.idiom').read_text()
exe=sys.argv[1]
cases=[('create result set to receive from inbox','set'),
       ('create result of type integer set to receive channel inbox','channel'),
       ('show receive from inbox','show'),('receive channel inbox','channel'),
       ('receive from missing','missing'),('send 2 into missing','missing')]
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    for new,token in cases:
        text=src.replace('create result of type integer set to receive from inbox',new)
        file=d/'bad.idiom'
        file.write_text(text)
        for args in [('check',file),('emit',file,d/'bad.c'),('emit','--ownership-required',file,d/'bad.c')]:
            proc=sp.run([exe,*args],capture_output=True)
            assert proc.returncode==2 and proc.stderr.strip()==b'IDIOM-S1|E5-ASYNC001|9|13' and not (d/'bad.c').exists(),proc
        error=idiom_lsp.check(exe,text,None,{},'file:///bad.idiom')[0]
        start=text.splitlines()[8].index(token)
        assert error['range']==idiom_lsp.span(8,start,start+len(token)),error
print('PASS six channel grammar mutations, check and both emit modes, exact editor token ranges')
