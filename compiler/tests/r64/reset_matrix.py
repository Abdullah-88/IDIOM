"""Exercise scalar resets over self edges and two-family rings."""
from pathlib import Path
import subprocess,tempfile,sys,os,json
root=Path(__file__).resolve().parents[2]
exe=Path(sys.argv[1]).resolve()
os.environ['IDIOM_RUNTIME_DIR']=str(root/'bootstrap/user_runtime')
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'case.idiom'
    for fixed in ('integer','boolean','string'):
        for size in (1,2):
            for indirect in (True,False):
                for reverse in range(size):
                    names='AB'[:size]
                    defs=[]
                    for i,name in enumerate(names):
                        target=names[(i+1)%size]
                        arg=fixed if i==0 else 'T'
                        typ=('list of ' if indirect else '')+target+' of '+arg
                        defs.append(f'    blueprint {name} generic over T defines\n        property value of type T\n        property children of type {typ}\n')
                    if reverse:defs.reverse()
                    src.write_text('module Ring contains\n'+''.join(defs)+f'''    routine main of type action implements
        create sample of type A of integer set to build A of integer providing
            value as 42
            children as empty list of {names[-1]} of {fixed}
        show value from sample
''')
                    r=subprocess.run([exe,'run',src],capture_output=True,timeout=20)
                    ok=(r.returncode==0 and r.stdout==b'42\n') if indirect else (r.returncode==2 and b'S0-T012' in r.stderr)
                    rows.append(dict(fixed=fixed,size=size,reverse=reverse,indirect=indirect,passed=ok,diagnostic=r.stderr.decode()[:120]))
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),sum(x['passed'] for x in rows))
assert all(x['passed'] for x in rows)
