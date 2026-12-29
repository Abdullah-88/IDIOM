"""Executable E1B features; only trusted repository-owned fixtures are run."""
from __future__ import annotations
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS

POSITIVE={
 'tests/spec_gaps/break.idiom':'done\n',
 'tests/spec_gaps/continue.idiom':'2\n',
 'tests/spec_gaps/interpolation.idiom':'Erbil: 3\n',
 'tests/spec_gaps/nested_list.idiom':'0\n',
 'tests/e1b/loop_control.idiom':'1\n3\n4\n5\n1\n3\n4\n',
 'tests/e1b/loop_gc.idiom':'1\n2999\n2999\n',
 'tests/e1b/nested_loop.idiom':'12\n',
 'tests/e1b/flat_loops.idiom':'8\n',
 'tests/e1b/interpolation.idiom':'{Erbil}: -42 / true\n✓\na22b\n{plain}\nquote: " and slash: \\\ntrue\n',
 'tests/e1b/nested_lists.idiom':'1\n2\n1\n8\n',
 'tests/e1b/nested_bool_string.idiom':'false\nalive\n',
 'tests/e1b/nested_move.idiom':'5\n0\n',
 'tests/e1b/for_gc.idiom':'2999\n3000\n',
 'tests/e1b/nested_too_deep.idiom':'0\n',
 'tests/e1b/scorecard.idiom':'row 1: 7\nrow 2: 7\ntotal: 14\n',
}
NEGATIVE={
 'outside_loop':'S0-P004','continue_outside_loop':'S0-P004',
 'interpolation_unknown':'S0-T003','interpolation_aggregate':'S0-T004',
 'interpolation_bad_brace':'S0-P004','interpolation_bad_close':'S0-P004',
 'interpolation_moved':'S0-T013',
 'nested_wrong_type':'S0-T004','loop_move_reject':'S0-T014',
}
def main():
 p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
 env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
 def call(args,cwd):
  q=subprocess.run(list(map(str,args)),cwd=cwd,env=env,capture_output=True,timeout=50);return q.returncode,q.stdout.decode('utf8','replace'),q.stderr.decode('utf8','replace')
 def test(label,observed,expected):
  passed=observed==expected;rows.append({'case':label,'observed':observed,'expected':expected,'pass':passed});print(('PASS ' if passed else 'FAIL ')+label,flush=True)
 with tempfile.TemporaryDirectory(prefix='idiom-e1b-') as td:
  w=Path(td)
  for n,(name,expected) in enumerate(POSITIVE.items()):
   src=ROOT/name;c=w/f'p{n}.c';q=call([exe,'emit',src,c],w);test(name+' emit',q,(0,'',''))
   if q[0]:continue
   for tag,cc,extra in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
    out=w/f'p{n}-{tag}';q=call([cc,*FLAGS,'-O0',*extra,'-I',BS/'user_runtime',c,'-o',out],w);test(name+' '+tag+' build',q,(0,'',''))
    if q[0]==0:test(name+' '+tag+' runtime',call([out],w),(0,expected,''))
  for name,code in NEGATIVE.items():
   c=w/'invalid.c';c.write_text('KEEP\n');q=call([exe,'emit',ROOT/f'tests/e1b/{name}.idiom',c],w);test(name+' rejection',(q[0],q[1],q[2].split('|')[1] if '|' in q[2] else q[2],c.read_text()),(2,'',code,'KEEP\n'))
  test('nested bounds trap',call([exe,'run',ROOT/'tests/e1b/nested_index_trap.idiom'],w),(70,'','IDIOM-RUNTIME-ERROR: list index out of bounds\n'))
  test('native bootstrap usage',call([exe,'bootstrap'],w),(2,'','IDIOM-S1|S1-CLI001|0|0\n'))
  q=call([exe,'bootstrap',ROOT,w],w);test('bootstrap no overwrite',(q[0],w.is_dir()),(3,True))
 a.output.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(len(rows),sum(x['pass'] for x in rows),flush=True);return int(not all(x['pass'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
