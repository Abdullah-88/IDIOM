import json,os,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'));rows=[]
base=Path(__file__).with_name('coexist.idiom').read_text()
fixtures=[('mixed',base.replace('        attempt','        create mutable nums of type list of integer set to empty list of integer\n        for every n of type integer in nums loop\n            show n\n        attempt',1),'E6B-ADM001'),('local-cap','module Big contains\n    routine main of type action implements\n'+''.join(f'        create v{i} of type integer set to {i}\n' for i in range(65))+'        show v64\n','E6B-ADM002')]
for name,s,code in fixtures:
 src=O/(name+'.idiom');src.write_text(s);o=O/(name+'.c');o.write_text('KEEP\n');p=subprocess.run([str(C),'emit','--ownership-required',str(src),str(o)],env=E,capture_output=True,timeout=90);rows.append(dict(case=name,passed=(p.returncode,p.stdout,p.stderr,o.read_text())==(2,b'',f'IDIOM-S1|{code}|0|0\n'.encode(),'KEEP\n'),observed=[p.returncode,p.stdout.decode(),p.stderr.decode()]))
for name,s,want in [('no-relevant','module Small contains\n    routine main of type action implements\n        show 1\n','1\n'),('separate-routines',base,'15\n')]:
 src=O/(name+'.idiom');src.write_text(s);p=subprocess.run([str(C),'run','--ownership-required',str(src)],env=E,capture_output=True,timeout=90);rows.append(dict(case=name,passed=(p.returncode,p.stdout,p.stderr)==(0,want.encode(),b''),observed=[p.returncode,p.stdout.decode(),p.stderr.decode()]))
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(rows);assert all(r['passed'] for r in rows)
