import json,sys,tempfile,subprocess as sp
from pathlib import Path
root=Path(__file__).resolve().parents[2]
cases={
 'guard':[('perform flushData','invoke flushData'),('perform flushData','perform missing'),('taking value of type Ledger','taking value'),('show value','show other'),('clear value','perform flushData taking value'),('of type Ledger implements','of type Journal implements'),('otherwise','otherwise then'),('show length of value','show length of absent')],
 'metadata':[('tag as position','tag as -1'),('tag as number of arguments','tag as position'),('tag of type integer','tag'),('tag as position','tag as input'),('tag as position','tag as move input'),('tag of type integer','document of type integer'),('tag from root','missing from root'),('mirror as move backup','mirror as move other')],
 'channel':[('reverse of combined','reverse of missing'),('from reverse of combined','from reverse of leaf'),('items from','items of'),('title as argument at index 0','title as argument at index -1')],
 'functions':[('bitwise and right','bitwise or other'),('bitwise and right','bitwise or left'),('mask taking reply and other','mask taking reply'),('cancel all requests','cancel all requests\n            cancel all requests')]}
expected=json.loads((root/'tests/r97/errors.json').read_text())
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'test.idiom'
    target=f.with_suffix('.c')
    found={}
    for name,changes in cases.items():
        src=(root/f'examples/r97/{name}.idiom').read_text()
        for i,(old,new) in enumerate(changes):
            assert old in src
            key=f'{name}-{i}'
            f.write_text(src.replace(old,new))
            target.write_bytes(b'intact')
            errors=[]
            for args in (['check',f],['emit',f,target],['emit','--ownership-required',f,target]):
                p=sp.run([sys.argv[1],*args],capture_output=True,timeout=15)
                assert p.returncode==2 and target.read_bytes()==b'intact',(key,p)
                errors.append(p.stderr.decode().strip())
            assert len(set(errors))==1 and errors[0].startswith('IDIOM-S1|'),(key,errors)
            found[key]=errors[0]
    assert expected==found
    print('PASS',len(found),'invalid forms with pinned check, emit and strict emit diagnostics')
