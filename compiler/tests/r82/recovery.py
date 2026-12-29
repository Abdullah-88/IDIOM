"""Exercise live frames containing gaps and nested secondary failures."""
import sys,subprocess as sp,tempfile,json
from pathlib import Path
exe=sys.argv[1]
root=Path(__file__).resolve().parents[2]
original=(root/'examples/r82/preserve.idiom').read_text()
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    unit=d/'case.idiom'
    proof=d/'proof.json'
    for width in [2,4,8,16]:
        setup=''.join(f'            create extra{n} of type FileResource set to read resource open at "/dev/zero"\n' for n in range(width))
        setup+=''.join(f'            show read resource close at extra{n}\n' for n in range(width) if n%2==0)
        reads=''.join(f'                perform inspectFile taking extra{n}\n' for n in range(width) if n%2)
        text=original.replace('            attempt\n',setup+'            attempt\n').replace('                perform inspectFile taking stable\n',reads+'                perform inspectFile taking stable\n')
        unit.write_text(text)
        sp.run([exe,'semantic','--resource-cfg-check',unit,proof],check=True,timeout=30)
        joins=[op for op in json.loads(proof.read_text())['operations'] if op['op']=='recovery-join']
        mask=1+sum(1<<(n+1) for n in range(width) if n%2)
        assert len(joins)==1 and int(joins[0]['before'],16)==int(joins[0]['after'],16)==mask
        assert sp.check_output([exe,'run',unit],timeout=30)==b'0\n'*(width+2)
        unit.write_text(text.replace('perform inspectFile taking extra1','perform inspectFile taking extra0'))
        proof.write_bytes(b'KEEP')
        p=sp.run([exe,'emit',unit,proof],timeout=30,capture_output=True)
        assert p.returncode==2 and proof.read_bytes()==b'KEEP'
    print('PASS noncontiguous owner masks in four frames, preserved live reads and invalid released slots')
