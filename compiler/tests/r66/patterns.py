"""Nested closed choice matrices, with and without inner and outer fallback."""
import json,subprocess,sys,tempfile
from pathlib import Path
exe=Path(sys.argv[1]).resolve()
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'matrix.idiom'
    dest=Path(tmp)/'matrix.c'
    for mask in range(1,8):
        for fallback in (False,True):
            for outer in ('Blank','otherwise',None):
                for reverse in (False,True):
                    names=['RedCase','BlueCase','GoldCase']
                    arms=''.join(f'                when {names[i]} then\n                    show {i}\n'
                                 for i in (range(2,-1,-1) if reverse else range(3)) if mask&(1<<i))
                    if fallback:arms+='                otherwise\n                    show 99\n'
                    if outer:arms+=('            when Blank then\n' if outer=='Blank' else '            otherwise\n')+'                show 100\n'
                    src.write_text('''module Matrix contains
    choices Tone enumerate
        choice RedCase
        choice BlueCase
        choice GoldCase
    choices Painting enumerate
        choice Painted taking Tone
        choice Blank
    routine main of type action implements
        create hue of type Tone set to choice RedCase
        create picture of type Painting set to choice Painted taking hue
        match picture with
            when Painted as colour matching with
'''+arms)
                    dest.write_bytes(b'keep')
                    p=subprocess.run([exe,'emit',src,dest],capture_output=True,timeout=15)
                    accepted=outer is not None and (mask==7 or fallback) and not (mask==7 and fallback)
                    rows.append(dict(mask=mask,fallback=fallback,outer=outer,reverse=reverse,
                                     accepted=accepted,diagnostic=p.stderr.decode().strip(),
                                     passed=p.returncode==(0 if accepted else 2) and (accepted or dest.read_bytes()==b'keep')))
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
print('Nested patterns',sum(x['passed'] for x in rows),len(rows))
if not all(x['passed'] for x in rows):raise SystemExit(1)
