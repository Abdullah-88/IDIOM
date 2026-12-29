"""Validate record snapshots and independently corrupt graph/task decisions."""
import os,json,subprocess,sys,tempfile,runpy,copy
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
exe=Path(sys.argv[1]).resolve()
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
tool=root/'tools/record-graph.py'
verify=runpy.run_path(str(root/'tools/verify-r68-ir.py'))['verify']
def run(*args,status=0):
    p=subprocess.run(args,timeout=40,capture_output=True)
    if p.returncode!=status:raise RuntimeError((args,p.returncode,p.stderr[:400]))
    return p.stdout
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    src=here/'records.idiom'
    plan=json.loads(run(sys.executable,tool,exe,src,d/'records'))
    assert plan['loans']==[dict(worker='produce',view='view',path='message.body',start=18,last_use=19)]
    for n in range(3):
        expected=f'ready\n{n}\n{n+1}\nready\n{n}\n{n+10}\n'.encode()
        assert run(d/'records',*(['x']*n))==expected*(1 if n==0 else 2)
        print('PASS nested record snapshot',n)
    for old,new in [('body as info\n            sequence as saved','body as view\n            sequence as saved'),
                    ('count from view','unknown from view'),('body from message','sequence from message'),
                    ('send reply','send info'),('sequence as saved','sequence as unknown'),
                    ('label as "ready"','label as 4'),('property count','property label')]:
        bad=d/'bad.idiom'
        bad.write_text(src.read_text().replace(old,new))
        run(sys.executable,tool,exe,bad,d/'invalid',status=2)
        assert not (d/'invalid').exists()
        print('PASS reject',new.splitlines()[0])
    plans={}
    for name in ['cancel','connect','recover','locks']:
        path=d/(name+'.json')
        run(exe,'semantic','--ownership-required',here/(name+'.idiom'),path)
        plans[name]=json.loads(path.read_text())
        verify(plans[name])
        print('PASS replay',name)
    for name,table,index,key,value in [
        ('locks','graph_nodes',2,'dependencies','0000000000000002'),
        ('locks','graph_nodes',0,'dependencies','0000000000000004'),
        ('locks','graph_nodes',0,'dependencies','8000000000000000'),
        ('recover','graph_nodes',1,'name','first'),
        ('connect','connect_tasks',1,'end',7),
        ('connect','connect_tasks',0,'start',8),
        ('cancel','connect_tasks',0,'operation','forget')]:
        plan=copy.deepcopy(plans[name])
        plan[table][index][key]=value
        try:verify(plan)
        except ValueError as error:print('PASS reject',str(error))
        else:raise AssertionError((name,key,value))
