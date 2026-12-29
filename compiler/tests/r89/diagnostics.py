import json,subprocess as sp,tempfile,sys,re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
patterns=json.loads((root/'editor/idiom.tmLanguage.json').read_text())['patterns']
match=[re.compile(p['match']) for p in patterns if '.request.idiom' in p.get('name','')]
for term in ('TcpStream','start exchange on','close stream','await exchange on','start stream to','cancel stream'):
    assert any(p.fullmatch(term) for p in match)
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'case.idiom'
    target=f.with_suffix('.c')
    expected=iter(['E5-ASYNC001|7|13','E5-ASYNC001|9|13','E6C-MUTEX001|8|9','S0-P001|5|72'])
    for name,a,b in [('cancel','2000 milliseconds','0 milliseconds'),('cancel','cancel stream slow','close stream slow'),('next','argument at index 0','argument at index 65'),('nested','move replacement','move alternate')]:
        s=(root/f'examples/r89/{name}.idiom').read_text().replace(a,b)
        f.write_text(s)
        errors=[]
        for cmd in (['check',f],['emit',f,target],['emit','--ownership-required',f,target]):
            target.write_bytes(b'intact')
            result=sp.run([sys.argv[1],*cmd],timeout=30,capture_output=True,text=True)
            assert result.returncode==2 and target.read_bytes()==b'intact',result
            errors.append(result.stderr.strip())
        assert len(set(errors))==1 and re.fullmatch(r'IDIOM-S1\|[A-Z0-9-]+\|[1-9]\d*\|[1-9]\d*',errors[0]),errors
        assert errors[0]=='IDIOM-S1|'+next(expected),errors
        print('PASS',name,errors[0],'check, emit and strict emit agree')
