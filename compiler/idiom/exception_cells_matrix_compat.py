"""Reclassify only the three formerly rejected outer-mutation matrix cases."""
import argparse, json, tempfile
from pathlib import Path
from .e6b_recovery_matrix import cases,TYPES
from .exception_cells_screen import run,LANES
from .__main__ import BS,FLAGS

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[]
 def check(case,stage,observed,expected):
  rows.append(dict(case=case,stage=stage,observed=observed,expected=expected,passed=observed==expected));return observed==expected
 with tempfile.TemporaryDirectory() as td:
  w=Path(td)
  for name,source,_,diagnostic in cases():
   if not name.endswith('_outer_protected'):continue
   assert diagnostic=='E4B-P002';typ=name.split('_')[0];expected='7\n'+TYPES[typ][3];s=w/(name+'.idiom');s.write_text(source);c=w/(name+'.c');old=w/'old.c';old.write_text('KEEP\n');q=run(parent,'emit',s,old)
   check(name,'original rejection',q[0]==2 and diagnostic in q[2] and old.read_text()=='KEEP\n',True)
   if not check(name,'new emission',run(exe,'emit',s,c),[0,'','']):continue
   for cc,lane,extra in LANES:
    b=w/'test';opt='-O1' if extra else '-'+lane
    if check(name,cc+' '+lane+' build',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',c,'-o',b),[0,'','']):check(name,cc+' '+lane+' execute',run(b),[0,expected,''])
 r=dict(checks=len(rows),passed=sum(x['passed'] for x in rows),rows=rows);a.output.write_text(json.dumps(r,indent=2)+'\n');print(r['passed'],r['checks']);return int(r['passed']!=r['checks'])
if __name__=='__main__':raise SystemExit(main())
