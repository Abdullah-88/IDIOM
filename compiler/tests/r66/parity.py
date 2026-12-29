"""Compare compiler check status and complete diagnostics across raw fixtures."""
import json,os,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]
executables=[Path(x).resolve() for x in sys.argv[1:4]]
assert len(executables)==3
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
def check(exe,path):
    p=subprocess.run([exe,'check',path],cwd=root,capture_output=True,timeout=30)
    if p.returncode not in (0,2,3):raise ValueError((path,p.returncode))
    return [p.returncode,p.stdout.decode(errors='replace'),p.stderr.decode(errors='replace')]
rows=[]
for path in sorted((root/'tests').rglob('*.idiom')):
    name=str(path.relative_to(root))
    results=[check(exe,name) for exe in executables]
    rows.append(dict(file=name,baseline=results[0],equal=results[0]==results[1]==results[2],
                     differences=[] if results[0]==results[1]==results[2] else results[1:]))
Path(sys.argv[4]).write_text(json.dumps(rows,indent=2)+'\n')
print(len(rows),sum(r['equal'] for r in rows))
if not all(r['equal'] for r in rows):raise SystemExit(1)
