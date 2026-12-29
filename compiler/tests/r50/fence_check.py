import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
fixture='''module ConsumeProbe contains
    routine consume of type action taking f of type FileResource implements
        show read resource byte at f
        show read resource close at f
    routine main of type action implements
        attempt
            create ownedFile of type FileResource set to read resource open at "/dev/zero"
            perform consume taking ownedFile
        recover taking failure of type FileResourceFailure then
            show 0
'''
p=O/'consume.idiom';p.write_text(fixture)
for name,src,code in [('consume',p,'E6R-T002'),('managed',R/'tests/r46/managed_payload.idiom','E6B-ADM001'),('managed-multi',R/'tests/r46/multiple_managed_payload.idiom','S0-T004'),('generic-scalar',R/'tests/r46/generic_scalar_probe.idiom','S0-T004'),('recursive-nonexhaustive',R/'tests/r46/recursive_nonexhaustive.idiom','S0-P004')]:
 c=O/(name+'.c');c.write_text('KEEP\n');q=subprocess.run([str(C),'emit','--ownership-required',str(src),str(c)],capture_output=True,env=E,timeout=90);row=dict(case=name,passed=q.returncode==2 and code.encode() in q.stderr and c.read_text()=='KEEP\n',stderr=q.stderr.decode(),rc=q.returncode);rows.append(row);print(row,flush=True)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');assert all(r['passed'] for r in rows),rows
