from pathlib import Path
import json,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[2]; EXE=Path(sys.argv[1]).resolve(); OUT=Path(sys.argv[2]); rows=[]
def run(cmd):
 p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=90);return [p.returncode,p.stdout,p.stderr]
with tempfile.TemporaryDirectory() as td:
 w=Path(td)
 for depth in range(1,34):
  s=w/'input.idiom';c=w/'output.c';b=w/'program';c.write_text('KEEP\n');s.write_text('module DepthProbe contains\n    blueprint Node defines\n        property n of type integer\n        property children of type '+('list of '*depth)+'Node\n    routine main of type action implements\n        show 123\n')
  q=run([EXE,'emit',s,c]);row={'depth':depth,'emit':q,'passed':False}
  if depth<=32 and q==[0,'','']:
   row['build']=run(['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O0','-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);
   if row['build']==[0,'','']:row['run']=run([b]);row['passed']=row['run']==[0,'123\n','']
  elif depth==33:row['passed']=q[0]==2 and q[1]=='' and q[2].startswith('IDIOM-S1|') and c.read_text()=='KEEP\n'
  rows.append(row);print('PASS' if row['passed'] else 'FAIL',depth,row['emit'] if not row['passed'] else '',flush=True)
OUT.write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(r['passed'] for r in rows))
