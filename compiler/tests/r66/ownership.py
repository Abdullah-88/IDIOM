"""Independent oracle for disjoint owners across mixed calls and nested scalars."""
import itertools,json,os,runpy,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
verify=runpy.run_path(str(root/'tools/verify-r61-ir.py'))['verify']
provider=(root/'tests/r65/mixed.idiom').read_text()
client=(root/'tests/r65/client.idiom').read_text().split('\n',1)[1]
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'case.idiom'
    plan=Path(tmp)/'plan.json'
    for a,b,c in itertools.product('abc',repeat=3):
        for scalar in ['42','40 plus 2','40 plus a','a plus 2']:
            tail=client.split('            show read resource close at a')[0]
            tail=tail.replace('a and 42 and b and c',f'{a} and {scalar} and {b} and {c}')
            for name in 'abc':
                if name!=b:tail+=f'            show read resource close at {name}\n'
            tail+=client[client.index('            show read resource close at d'):]
            src.write_text(provider+tail)
            plan.write_text('keep')
            result=subprocess.run([exe,'semantic','--ownership-required',src,plan],capture_output=True,timeout=20)
            valid=len({a,b,c})==3 and 'a' not in scalar
            if valid:
                assert result.returncode==0,(src.read_text(),result.stderr)
                verify(json.loads(plan.read_text()))
            else:
                assert result.returncode==2 and plan.read_text()=='keep',(a,b,c,scalar,result.stderr)
            rows.append(dict(arguments=[a,scalar,b,c],valid=valid,passed=True))
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
print('PASS ownership cases',len(rows))
