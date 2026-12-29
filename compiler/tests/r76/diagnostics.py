"""Check the published subset of R76 locations and error classes."""
from pathlib import Path
import os,sys,subprocess as sp,tempfile,json,re
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
cases=[
 ('r76/views','create first','create mutable first','E6B-REF001',11,17),
 ('r76/views','perform forwardFile taking second','show read resource close at source','E6B-REF002',13,17),
 ('r70/messages','integer set to receive','string set to receive','E6C-SCOPE001',8,13),
 ('r76/equality','rhs of type Self','rhs of type integer','S0-C003',3,9),
 ('r76/equality','rhs of type Product','rhs of type string','S0-C006',8,9),
 ('r76/equality','value and wanted','value and 3','S0-C007',12,41),
 ('r76/equality','containsValue of type Product taking','containsValue taking','S0-G002',27,14)]
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'negative.idiom'
    out=path.with_suffix('.c')
    out.write_bytes(b'unchanged')
    for example,before,after,code,line,col in cases:
        text=(root/'examples'/f'{example}.idiom').read_text()
        assert before in text
        path.write_text(text.replace(before,after))
        for args in [['check',path],['emit',path,out],['emit','--ownership-required',path,out]]:
            env=dict(os.environ,IDIOM_DIAGNOSTICS='machine')
            p=sp.run([exe,*args],text=True,capture_output=True,env=env,timeout=20)
            assert p.returncode==2 and p.stderr.strip()==f'IDIOM-S1|{code}|{line}|{col}',(args,code,p.stderr)
            assert out.read_bytes()==b'unchanged'
        if code!='S0-G002':
            env['IDIOM_DIAGNOSTICS']='human'
            p=sp.run([exe,'check',path],env=env,capture_output=True,text=True,timeout=20)
            assert p.returncode==2 and p.stderr.startswith(f'line {line}, column {col} [{code}] '),p.stderr
patterns=json.loads((root/'editor/idiom.tmLanguage.json').read_text())['patterns']
for word in ('under shared lock','under lock','borrowed','contract','conforms to','Self','TcpResource','TcpListener'):
    assert any(re.fullmatch(rule['match'],word) for rule in patterns if 'match' in rule),word
print('PASS seven diagnostic locations across check and both emit modes, six human hints and eight editor tokens')
