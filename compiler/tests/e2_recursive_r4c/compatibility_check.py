"""Preserve raw earlier rejection expectations and execute all newly accepted declarations."""
from pathlib import Path
import json,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[2]; EXE=Path(sys.argv[1]).resolve(); P=Path(sys.argv[2]); LANE=sys.argv[3]; OUT=Path(sys.argv[4])
expected={
 'e2_recursive_native':{'mutual reject','recursive_optional reject','recursive_layout reject'},
 'e2_recursive_r2':{'tests/e2_recursive_r2/back_edge.idiom reject','tests/e2_recursive_native/mutual.idiom reject','tests/e2_optional/recursive_optional.idiom reject','tests/e2_recursive_r2/nested_self_with_self.idiom reject','tests/e2/recursive_layout.idiom reject'},
 'e2_optional':{'recursive_optional reject'},'r4b':{'nested_mutual reject'}}
for suite,wanted in expected.items():
 rows=json.loads((P/f'{suite}-{LANE}.json').read_text());bad=[r for r in rows if not r.get('passed',r.get('pass',False))]
 assert {r['case'] for r in bad}==wanted,(suite,[r['case'] for r in bad]);assert len(bad)==len(wanted)
 for r in bad:
  got=r.get('got',r.get('observed'));assert got[:3]==[0,'',False] and 'static void idiom_family_walk(' in got[3],r['case']
 print(LANE,suite,len(rows)-len(bad),'/',len(rows),'raw; all differences expected')
files={'tests/e2_recursive_native/mutual.idiom':'not admitted\n','tests/e2_recursive_r2/back_edge.idiom':'not admitted\n','tests/e2_optional/recursive_optional.idiom':'not yet supported\n','tests/e2_recursive_r2/nested_self_with_self.idiom':'not admitted\n','tests/e2/recursive_layout.idiom':'bad\n','tests/e2_recursive_r4b/nested_mutual.idiom':'not admitted in R4b\n'}
rows=[]
def run(cmd):
 r=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=90);return [r.returncode,r.stdout,r.stderr]
with tempfile.TemporaryDirectory() as td:
 w=Path(td)
 for f,stdout in files.items():
  c=w/'unit.c';c.unlink(missing_ok=True);b=w/'program';q=run([EXE,'emit',ROOT/f,c]);assert q==[0,'',''],(f,q)
  q=run(['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O2','-I',ROOT/'bootstrap/user_runtime',c,'-o',b]);assert q==[0,'',''],(f,q)
  q=run([b]);assert q==[0,stdout,''],(f,q);rows.append({'fixture':f,'stdout':stdout,'passed':True})
OUT.write_text(json.dumps(rows,indent=2)+'\n');print('PASS 6 declarations (three newly legal in R4c, three inherited from R4b)')
