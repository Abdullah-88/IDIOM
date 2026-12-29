#!/usr/bin/env python3
"""Focused E1/E3/E5 source, separate-object and negative admission checks."""
import argparse,datetime,json,os,re,subprocess,time,shutil
from pathlib import Path
from idiom.e3d_separate import build,verify_record_layouts
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--direct-issue',action='store_true');a=p.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir(parents=True,exist_ok=False);R=Path(__file__).resolve().parents[2];F=Path(__file__).resolve().parent
rows=[];env=dict(os.environ,IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
def run(cmd):
 q=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,text=True,timeout=180);return q.returncode,q.stdout,q.stderr
def check(name,ok,observed=None):
 rows.append(dict(case=name,passed=bool(ok),observed=observed));print(name,'PASS' if ok else 'FAIL',observed if not ok else '',flush=True)
def clock_ok(s):
 try:
  utc,epoch,m1,m2,error=s.splitlines();stamp=datetime.datetime.fromisoformat(utc.replace('Z','+00:00'));return abs(stamp.replace(tzinfo=datetime.timezone.utc).timestamp()-time.time())<120 and abs(int(epoch)-time.time())<120 and bool(re.fullmatch(r'\d+\.\d{9}',m1)) and bool(re.fullmatch(r'\d+\.\d{9}',m2)) and float(m2)>=float(m1) and error=='unsupported clock selector'
 except (ValueError,OverflowError):return False
cases={'interpolation':'7:12:true:true\n4:4:true\n{4}\n','json':'{"a":[17,null,true,false,"x\\n",-0.5e+2],"a":{},"b":[]}\nabsent\nabsent\nabsent\n','clock':clock_ok,'json_conversion':'-9223372036854775808\n9223372036854775807\nabsent\nabsent\nabsent\nabsent\nabsent\nabsent\n0\ntrue\nfalse\nabsent\n'}
if a.direct_issue:cases['direct_issue']='41\ndirect\ntrue\nnote\n'
for name,expected in cases.items():
 c=O/(name+'.c');q=run([C,'emit',F/(name+'.idiom'),c]);check(name+'-emit',q[0]==0,q)
 if q[0]:continue
 forced=O/(name+'-forced.c');forced.write_text(c.read_text().replace('idiom_gc_maybe_collect();','if (!idiom_context_current()->in_resource_callback) idiom_gc_collect();'))
 for lane,cc,flags,src in [('gcc','gcc',['-O2'],c),('clang','clang',['-O2'],c),('san','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'],c),('forced','clang',['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer'],forced)]:
  b=O/(name+'-'+lane);q=run([cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',R/'bootstrap/user_runtime',*flags,src,'-o',b]);check(name+'-'+lane+'-build',q[0]==0,q)
  if q[0]==0:
   q=run([b]);check(name+'-'+lane+'-run',q[0]==0 and not q[2] and (expected(q[1]) if callable(expected) else q[1]==expected),q)
base='module Reject contains\n    routine main of type action implements\n        create n of type integer set to 4\n'
neg={'unknown':'{missing plus 1}','move':'{move n}','call':'{unknown taking n}','unclosed':'{n plus 1','bad-op':'{n plus}','quoted':'{n plus \\"x\\"}'}
for name,expr in neg.items():
 s=O/(name+'.idiom');s.write_text(base+'        show interpolate "'+expr+'"\n');c=O/(name+'.c');c.write_text('KEEP\n');q=run([C,'emit',s,c]);check('interpolation-reject-'+name,q[0]==2 and c.read_text()=='KEEP\n',q)
for lane,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:
 dest=O/('separate-'+lane)
 try:
  receipt=build(C,F/'recursive_abi/main.idiom',dest,None,cc,san,'1' if san else '2');q=run([dest/'program']);check('recursive-abi-'+lane,q==(0,'78\n167\n78\n11\n',''),q)
  q=run(['nm','-u',dest/'application/module.o']);check('recursive-abi-'+lane+'-unresolved',q[0]==0 and 'idiom_e3d_export_5_Trees_branch' in q[1],q)
 except (ValueError,RuntimeError,subprocess.SubprocessError) as e:check('recursive-abi-'+lane,False,str(e))
# A conflicting local record with the same name must not silently cross incompatible tagged types.
proj=O/'collision';shutil.copytree(F/'recursive_abi',proj);entry=proj/'main.idiom';entry.write_text(entry.read_text().replace('    import Tree from Trees','    import Tree from Trees as Imported').replace('    routine main','    blueprint Tree defines\n        property unrelated of type integer\n    routine main').replace('type Tree','type Tree from Imported').replace('list of Tree','list of Tree from Imported'))
try:build(C,entry,O/'collision-build',None,'gcc',False);check('recursive-abi-collision-rejected',False)
except (ValueError,RuntimeError):check('recursive-abi-collision-rejected',not (O/'collision-build').exists())
if a.direct_issue:
 issuebase='module BadIssue contains\n    issue Fault carries\n        property code of type integer\n        property detail of type string\n    routine main of type action implements\n'
 for name,raw in {'wrong-payload':issuebase+'        raise Fault taking 1\n','missing-payload':issuebase+'        raise Fault\n','duplicate':issuebase.replace('property detail','property code')+'        show 1\n','nested-list':issuebase.replace('type string','type list of list of string')+'        show 1\n','wrong-field':issuebase+'        create v of type Fault set to build Fault providing\n            code as true\n            detail as "text"\n        raise Fault taking v\n'}.items():
  src=O/('issue-'+name+'.idiom');src.write_text(raw);c=O/('issue-'+name+'.c');c.write_text('KEEP\n');q=run([C,'emit',src,c]);check('direct-issue-reject-'+name,q[0]==2 and c.read_text()=='KEEP\n',q)
 for lane,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:
  dest=O/('issue-separate-'+lane)
  try:
   receipt=build(C,F/'direct_issue_abi/main.idiom',dest,None,cc,san,'1' if san else '2');q=run([dest/'program']);check('direct-issue-abi-'+lane,q==(0,'23\nmanaged\n',''),q)
   q=run(['nm','-u',dest/'leaf-Faults/module.o']);check('direct-issue-abi-'+lane+'-shared-box',q[0]==0 and 'idiom_issue_raise_box' in q[1],q)
  except (ValueError,RuntimeError,subprocess.SubprocessError) as e:check('direct-issue-abi-'+lane,False,str(e))
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(sum(r['passed'] for r in rows),'/',len(rows),flush=True);raise SystemExit(not all(r['passed'] for r in rows))
