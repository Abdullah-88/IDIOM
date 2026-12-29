#!/usr/bin/env python3
import argparse,json,os,re,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);a=p.parse_args();root=Path(__file__).resolve().parents[1];tests=root/'tests/e4_exact_reconciled';compiler=a.compiler.resolve();rows=[]
env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1','IDIOM_RUNTIME_DIR':str(root/'bootstrap/user_runtime'),'IDIOM_STDLIB_DIR':str(root/'stdlib')}
def run(cmd,rc=0):
 q=subprocess.run([str(x) for x in cmd],capture_output=True,text=True,env=env,timeout=180);assert q.returncode==rc,(cmd,q.returncode,q.stdout[-1000:],q.stderr[-2000:]);return q
def record(name,fn):
 try: fn();rows.append({'case':name,'pass':True});print('PASS',name,flush=True)
 except Exception as e:rows.append({'case':name,'pass':False,'error':repr(e)});print('FAIL',name,repr(e),flush=True)
def flags(cc,san):return [cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',root/'bootstrap/user_runtime',*(['-O1','-fsanitize=address,undefined','-fno-omit-frame-pointer','-no-pie'] if san else ['-O2'])]
with tempfile.TemporaryDirectory() as d:
 w=Path(d)
 for cc in ['gcc','clang']:
  for san in [False,True]:
   def direct():
    exe=w/'direct';run([*flags(cc,san),tests/'runtime.c','-o',exe]);assert '600' in run([exe]).stdout
    for mode in ['wrong-origin','wrong-issue','wrong-vector','missing-marker','bad-mark','wrong-count']:
     q=run([exe,mode],70);assert 'IDIOM-RUNTIME-ERROR' in q.stderr
   record(f'runtime-{cc}-{san}',direct)
 for name,output in [('raises','101\nfirst\n101\nsecond\n'),('calls','202\npayload failed\n'),('exception_contract','202\n101\nrecovered\n')]:
  def src():
   source=tests/(name+'.idiom') if name!='exception_contract' else root/'tests/e6_custom/exception_contract.idiom';c=w/(name+'.c');j=w/(name+'.json');run([compiler,'emit','--ownership-required',source,c]);run([compiler,'semantic','--ownership-required',source,j]);text=c.read_text();assert 'idiom_issue_resource_exact_exception(' in text and 'idiom_issue_note_origin(' in text
   g=json.loads(j.read_text())['operation_cfg'];pairs={(str(v['from']),v['issue']) for v in g['resource_cleanup_vectors'] if v['issue']};assert pairs
   for site,issue in pairs:assert re.search(r'idiom_issue_note_origin\(_idiom_issue_frame_mark, '+site+r'\)',text),(site,issue)
   for cc in ['gcc','clang']:
    for san in [False,True]:
     exe=w/'source';run([*flags(cc,san),c,'-o',exe]);q=run([exe]);assert q.stdout==output,(q.stdout,output);assert not q.stderr
   if name=='raises':
    fault_origins=[str(v['from']) for v in g['resource_cleanup_vectors'] if v['issue']=='Fault'];assert len(set(fault_origins))==2
    # Remove only one origin's marker, retaining identical vector/issue rows.
    marker=f'idiom_issue_note_origin(_idiom_issue_frame_mark, {fault_origins[0]});';assert marker in text
    for mode,mut in [('missing-marker',text.replace(marker,'',1)),('wrong-issue',text.replace('"Fault","Fault",','"Other","Other",',1))]:
     assert mut!=text,mode;bad=w/'bad.c';bad.write_text(mut);exe=w/'bad';run([*flags('gcc',False),bad,'-o',exe]);q=run([exe],70);assert 'resource exit state not admitted by CFG schedule' in q.stderr
  record('source-'+name,src)
a.output.write_text(json.dumps(rows,indent=2)+'\n');print(sum(r['pass'] for r in rows),'/',len(rows));raise SystemExit(not all(r['pass'] for r in rows))
