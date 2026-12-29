import json,subprocess as sp,tempfile,sys,re
from pathlib import Path
root=Path(__file__).resolve().parents[2]
patterns=json.loads((root/'editor/idiom.tmLanguage.json').read_text())['patterns']
match=[re.compile(p['match']) for p in patterns if '.request.idiom' in p.get('name','')]
for term in ("append all moving","send all items from","exclusive or","cancel all requests"):
    assert any(p.fullmatch(term) for p in match)
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'case.idiom'
    target=f.with_suffix('.c')
    expected=iter(["S0-P001|2|14","S0-P001|16|24","S0-P001|5|71","E5-ASYNC001|3|1","E5-ASYNC001|15|13"])
    for name,a,b in [("guard","                    reverse data\n",""),("tree","into merged","into nodes"),("channel","from combined","from absent"),("functions","exclusive or right","exclusive or unknown"),("functions","cancel all requests","cancel all requests\n            cancel all requests")]:
        s=(root/f'examples/r95/{name}.idiom').read_text().replace(a,b)
        f.write_text(s)
        errors=[]
        for cmd in (['check',f],['emit',f,target],['emit','--ownership-required',f,target]):
            target.write_bytes(b'intact')
            result=sp.run([sys.argv[1],*cmd],timeout=30,capture_output=True,text=True)
            assert result.returncode==2 and target.read_bytes()==b'intact',result
            errors.append(result.stderr.strip())
        assert len(set(errors))==1 and re.fullmatch(r'IDIOM-S1\|[A-Z0-9-]+\|[1-9]\d*\|[1-9]\d*',errors[0]),errors
        assert errors[0]=="IDIOM-S1|"+next(expected)
        print('PASS',name,errors[0],'check, emit and strict emit agree')
