"""Generate independent nested-choice dispatch and coverage oracles."""
import json, os, subprocess, sys, tempfile
from pathlib import Path
os.environ['IDIOM_RUNTIME_DIR']=str(Path(__file__).resolve().parents[2]/'bootstrap/user_runtime')
def source(depth,stop,missing,fallback):
    out=['module Depth contains']
    for n in range(depth):
        out.extend([f'    choices Layer{n} enumerate',
                    f'        choice Wrap{n}'+(f' taking Layer{n-1}' if n else ''),f'        choice Stop{n}'])
    out.append('    routine main of type action implements')
    for n in range(depth):
        choice=f'Stop{n}' if n==stop else f'Wrap{n}'+(f' taking item{n-1}' if n else '')
        out.append(f'        create item{n} of type Layer{n} set to choice {choice}')
    out.append(f'        match item{depth-1} with')
    for n in reversed(range(depth)):
        pad='    '*(depth+2-n)
        out.append(pad+f'when Wrap{n}'+(f' as payload{n} of type Layer{n-1} matching with' if n else ' then'))
    out.append(pad+'    show 0')
    for n in range(depth):
        if n==missing:continue
        pad='    '*(depth+2-n)
        out.append(pad+('otherwise' if n==fallback else f'when Stop{n} then'))
        out.append(pad+f'    show {n+1}')
    return '\n'.join(out)+'\n'
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/'depth.idiom'
    out=src.with_suffix('.c')
    for depth in (10,11,12):
        cases=[(stop,-1,fb) for stop in range(-1,depth) for fb in (depth//2,)]
        cases.extend([(-1,missing,-1) for missing in range(depth)])
        for stop,missing,fb in cases:
            src.write_text(source(depth,stop,missing,fb))
            out.write_bytes(b'KEEP')
            args=['run',src] if missing<0 else ['emit',src,out]
            p=subprocess.run([Path(sys.argv[1]).resolve(),*args],capture_output=True,timeout=20)
            ok=(p.returncode==0 and p.stdout==f'{stop+1}\n'.encode()) if missing<0 else (p.returncode==2 and out.read_bytes()==b'KEEP')
            rows.append(dict(depth=depth,stop=stop,hole=missing,fallback=fb,passed=ok,diagnostic=p.stderr.decode()[:160]))
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
print('Depth 10 through 12',sum(r['passed'] for r in rows),len(rows))
assert all(r['passed'] for r in rows)
