"""E2 executable advanced data tests; no untrusted programs are executed."""
from __future__ import annotations
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS
POSITIVE={'recursive_layout':'42\n','choices':'green\n','payload':'ok=42\nbad\npending\n','maybe':'absent\nhello\n','nested_match':'start\ndone\n','moved_choice':'old\ngreen\n','deep_lists':'1\n8\n1\n','nested_records':'4\n9\npear\n','optional_scalars':'none\n7\nfalse\nno name\n','aggregate_payload':'box\n1\n9\n','payload_gc':'2999\n','generic_nested':'11\n','nested_match_return':'13\n','single_return':'1\n','direct_optional':'5\n','depth32':'0\n','contextual_names':'9\nordinary name\n'}
NEGATIVE={'nonexhaustive','wrong_payload','forged','mixed_families','duplicate_arm','wrong_subject','missing_payload','duplicate_variant','escaped_payload_binding','forged_interpolation','optional_type_mismatch','direct_cycle','depth_limit','depth_constructor_limit'}
def main():
 p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
 env=dict(os.environ,IDIOM_RUNTIME_DIR=str(BS/'user_runtime'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
 def call(args,w):
  q=subprocess.run(list(map(str,args)),cwd=w,env=env,capture_output=True,timeout=40);return q.returncode,q.stdout.decode('utf8','replace'),q.stderr.decode('utf8','replace')
 def test(label,obs,exp):
  passed=obs==exp;rows.append({'case':label,'observed':obs,'expected':exp,'pass':passed});print(('PASS ' if passed else 'FAIL ')+label+(' '+str(obs) if not passed else ''),flush=True)
 with tempfile.TemporaryDirectory(prefix='idiom-e2-') as td:
  w=Path(td)
  for name,expected in POSITIVE.items():
   src=ROOT/f'tests/e2/{name}.idiom';c=w/f'{name}.c';q=call([exe,'emit',src,c],w);test(name+' emit',q,(0,'',''))
   if q[0]:continue
   for tag,cc,extra in [('gcc','gcc',[]),('clang','clang',[]),('san','clang',['-fsanitize=address,undefined','-fno-omit-frame-pointer'])]:
    out=w/f'{name}-{tag}';q=call([cc,*FLAGS,'-O0',*extra,'-I',BS/'user_runtime',c,'-o',out],w);test(name+' '+tag+' build',q,(0,'',''))
    if q[0]==0:test(name+' '+tag+' runtime',call([out],w),(0,expected,''))
  for name in sorted(NEGATIVE):
   c=w/'invalid.c';c.write_text('KEEP\n');q=call([exe,'emit',ROOT/f'tests/e2/{name}.idiom',c],w);test(name+' rejection',(q[0],q[1],q[2].startswith('IDIOM-S1|'),c.read_text()),(2,'',True,'KEEP\n'))
 a.output.write_text(json.dumps(rows,indent=2)+'\n');print(len(rows),sum(x['pass'] for x in rows),flush=True);return int(not all(x['pass'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
