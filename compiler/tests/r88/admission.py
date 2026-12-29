"""Check error agreement across all three native admission paths."""
from pathlib import Path
import sys,subprocess as sp,tempfile
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
changes={
    'views':[('primary of type borrowed FileResource','primary'),('selected of type borrowed FileResource','selected'),('from pair','from missing'),('primary as leftFile','secondary as leftFile'),('secondary as rightFile','secondary as missing')],
    'mixed':[('backup of type BufferResource','backup'),('buffer containing "A"','buffer containing 10'),('set backup to move alternate','set backup to move replacement'),('alternate of type BufferResource','alternate'),('recover taking failure','recover failure')],
    'modulo':[('second of type borrowed mutex','second'),('index 0 modulo','index 64 modulo'),('modulo number','modulo missing'),('modulo number of arguments','modulo 0'),('integer from argument','argument')],
    'duplex':[('client of type TcpStream','client'),('close stream client','cancel stream missing'),('2000 milliseconds','0 milliseconds'),('receiving 65536 bytes','receiving several bytes'),('close stream client','close stream client\n            close stream client')],
    'concat':[('childrenCopy of type list of Node','childrenCopy'),('from childrenCopy into childrenCopy','from bad into childrenCopy'),('from childrenCopy into childrenCopy','from childrenCopy into bad'),('childCopy of type Node','childCopy'),('index 1 in childrenCopy','index 2 in childrenCopy')]}
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'case.idiom'
    out=f.with_suffix('.c')
    for name,pairs in changes.items():
        src=(root/'examples/r88'/f'{name}.idiom').read_text()
        for before,after in pairs:
            assert before in src
            f.write_text(src.replace(before,after))
            out.write_bytes(b'unchanged')
            results=[]
            for cmd in (['check',f],['emit',f,out],['emit','--ownership-required',f,out]):
                p=sp.run([exe,*cmd],capture_output=True,timeout=25)
                results.append((p.returncode,p.stderr.strip()))
                assert out.read_bytes()==b'unchanged',(name,before,cmd)
            assert len(set(results))==1 and results[0][0]==2,(name,before,results)
        print('PASS',name,len(pairs),'invalid source mutations with stable diagnostics and output')
