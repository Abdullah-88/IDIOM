"""Exercise every nonempty proper subset of four nested choices with
a final catch-all. Every uncovered subset must fail without that arm."""
import json,sys,subprocess,tempfile
import os
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2])
root=Path(__file__).resolve().parents[2]
rows=[]
def source(mask,choice,fallback):
    names=['RedCase','BlueCase','GoldCase','GreyCase']
    decls=''.join(f'        choice {x}\n' for x in names)
    arms=''.join(f'                when {name} then\n                    show {i+1}\n'
                 for i,name in enumerate(names) if mask&(1<<i))
    if fallback:arms+='                otherwise\n                    show 99\n'
    return f'''module Matrix contains
    choices Tone enumerate
{decls}    choices Painting enumerate
        choice Painted taking Tone
        choice Blank
    routine main of type action implements
        create hue of type Tone set to choice {names[choice]}
        create picture of type Painting set to choice Painted taking hue
        match picture with
            when Painted as colour matching with
{arms}            otherwise
                show 100
'''
with tempfile.TemporaryDirectory() as d:
    work=Path(d)
    src=work/'matrix.idiom';c=work/'matrix.c';binary=work/'matrix'
    for mask in range(1,15):
        for option in [-1,0,1,2,3]:
            src.write_text(source(mask,max(option,0),option>=0));c.write_text('keep')
            proc=subprocess.run([exe,'emit',src,c],capture_output=True,timeout=15)
            if option<0:
                ok=proc.returncode==2 and c.read_text()=='keep'
            else:
                if proc.returncode:raise ValueError(proc.stderr)
                subprocess.run([os.environ.get('IDIOM_CC','gcc'),'-std=c99','-O0','-pthread','-I',root/'bootstrap/user_runtime',c,'-o',binary],check=True,timeout=30)
                expected=option+1 if mask&(1<<option) else 99
                ok=subprocess.check_output([binary],timeout=5)==f'{expected}\n'.encode()
            rows.append(dict(mask=mask,variant=option,passed=ok))
out.write_text(json.dumps(rows,indent=2)+'\n')
assert all(row['passed'] for row in rows)
print(len(rows),'passed')
