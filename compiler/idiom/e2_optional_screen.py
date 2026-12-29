"""Focused native aggregate optional compiler and runtime checks."""
import pathlib,subprocess,sys,json,tempfile,os
root=pathlib.Path(__file__).resolve().parents[1]; exe=pathlib.Path(sys.argv[1]).resolve(); results=[]
flags=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
positives={'lists':'absent\n1\n7\n2\n','records':'hello\n42\nnone\n','nested':'9\n','concrete_generic':'23\n','typed_patterns':'17\ntyped\n','list_of_optionals':'none\n51\n','move_gc':'2999\n2999\nabsent\n','modules/main':'71\nseparate\n','choice_optional':'88\n','generic_identity':'19\n','generic_parameter':'41\n','../e2_recursive_r4b/recursive_optional':'30\n'}
negatives=['wrong_payload','mismatch','nonexhaustive','duplicate_pattern','wrong_pattern_type','unknown_payload','variant_collision','buffer_payload']
def run(args):
 p=subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=90,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'));return [p.returncode,p.stdout,p.stderr]
def check(case,obs,exp):
 row={'case':case,'observed':obs,'expected':exp,'pass':obs==exp};results.append(row);print('PASS' if row['pass'] else 'FAIL',case,obs if not row['pass'] else '',flush=True)
with tempfile.TemporaryDirectory() as w:
 w=pathlib.Path(w)
 for case,expected in positives.items():
  src=root/'tests/e2_optional'/f'{case}.idiom'; c=w/f'{case.replace(chr(47),chr(95))}.c'; obs=run([exe,'emit',src,c]);check(case+' emit',obs,[0,'','']);
  if obs[0]:continue
  for lane,cc,extra in [('gcc','gcc',['-O0']),('gcc-o2','gcc',['-O2']),('clang','clang',['-O2']),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
   b=w/f'{case.replace(chr(47),chr(95))}-{lane}';obs=run([cc,*flags,*extra,'-I',root/'bootstrap/user_runtime',c,'-o',b]);check(case+' '+lane+' build',obs,[0,'',''])
   if not obs[0]:check(case+' '+lane+' run',run([b]),[0,expected,''])
 for case in negatives:
  c=w/'reject.c';c.write_text('KEEP\n');obs=run([exe,'emit',root/'tests/e2_optional'/f'{case}.idiom',c]);check(case+' reject',[obs[0],obs[1],obs[2].startswith('IDIOM-S1|'),c.read_text()],[2,'',True,'KEEP\n'])
pathlib.Path(sys.argv[2]).write_text(json.dumps(results,indent=2)+'\n');sys.exit(0 if all(r['pass'] for r in results) else 1)
