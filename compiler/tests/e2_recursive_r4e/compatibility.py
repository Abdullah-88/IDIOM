"""Preserve R4d raw expectations; validate the sole newly legal declaration."""
import json,sys,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; exe,parent,raw,out=map(lambda x:Path(x).resolve(),sys.argv[1:5]);rows=json.loads(raw.read_text());bad=[r for r in rows if not r['passed']]
assert len(rows)==160 and len(bad)==1 and bad[0]['case']=='mutual preserved rejection',bad
assert bad[0]['got'][:2]==[2,[0,'','']],bad
assert bad[0]['want']==[2,[2,'','IDIOM-S1|S0-T012|2|5\n'],'KEEP\n'],bad
checks=[]
def check(name,got,want):
 checks.append(dict(case=name,got=got,want=want,passed=got==want));assert got==want,(name,got,want)
def run(*args):
 p=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=120);return [p.returncode,p.stdout,p.stderr]
with tempfile.TemporaryDirectory() as tmp:
 c=Path(tmp)/'x.c';b=Path(tmp)/'x';c.write_text('KEEP\n');s=ROOT/'tests/e2_recursive_r4e/unused.idiom'
 check('parent rejection',run(parent,'emit',s,c),[2,'','IDIOM-S1|S0-T012|2|5\n']);check('preserve output',c.read_text(),'KEEP\n');check('new acceptance',run(exe,'emit',s,c),[0,'','']);check('raw acceptance exact C99',c.read_text(),bad[0]['got'][2]);check('strict build',run('gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-I',ROOT/'bootstrap/user_runtime',c,'-o',b),[0,'','']);check('run',run(b),[0,'1\n',''])
out.write_text(json.dumps(checks,indent=2)+'\n');print(f'{len(checks)}/{len(checks)} explained acceptance checks passed')
