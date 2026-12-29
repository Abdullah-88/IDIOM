"""Three-level nested decisions. Compare native dispatch with a finite oracle."""
import itertools,json,os,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
os.environ['IDIOM_RUNTIME_DIR']=str(root/'bootstrap/user_runtime')
source=(here/'nested.idiom').read_text()
rows=[]
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'matrix.idiom'
    out=Path(tmp)/'matrix.c'
    for inner,mid,outer in itertools.product(('named','otherwise','hole'),repeat=3):
        modes=(inner,mid,outer)
        complete='hole' not in modes
        program=source
        for n,(tag,mode) in enumerate(zip(('BlueCase','Blank','Missing'),modes)):
            pad=' '*(20-4*n)
            arm=f'{pad}when {tag} then\n{pad}    show {n+2}\n'
            assert arm in program
            if mode=='hole':program=program.replace(arm,'')
            elif mode=='otherwise':program=program.replace(arm,arm.replace('when '+tag,'otherwise'))
        for choice in range(1,5) if complete else [1]:
            case=program
            if choice==2:case=case.replace('set to choice RedCase','set to choice BlueCase')
            if choice==3:case=case.replace('choice Painted taking hue','choice Blank')
            if choice==4:case=case.replace('choice Packed taking picture','choice Missing')
            path.write_text(case)
            out.write_bytes(b'KEEP')
            args=[exe,'run',path] if complete else [exe,'emit',path,out]
            p=subprocess.run(args,capture_output=True,timeout=30)
            ok=(p.returncode==0 and p.stdout==f'{choice}\n'.encode()) if complete else (p.returncode==2 and out.read_bytes()==b'KEEP')
            rows.append(dict(modes=modes,choice=choice,passed=ok,diagnostic=p.stderr.decode()[:200]))
Path(sys.argv[2]).write_text(json.dumps(rows,indent=2)+'\n')
print('three-level decisions',sum(r['passed'] for r in rows),len(rows))
assert all(r['passed'] for r in rows)
