#!/usr/bin/env python3
"""Native executable resource-call profile, plus independent exact schedule checks.
No C lowering edits: test wrappers instrument allocator and Linux descriptors only.
"""
import json, os, re, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]; compiler=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
rt=root/'bootstrap/user_runtime';env=dict(os.environ,IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(*args,**kw):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120,**kw)
def good(*args,**kw):
 z=run(*args,**kw);assert z.returncode==0,(args,z.returncode,z.stdout,z.stderr);return z

def check(name,fn):
 try: extra=fn() or {};rows.append(dict(case=name,passed=True,**extra));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
 (out/'summary.json').write_text(json.dumps(dict(passed=sum(r['passed'] for r in rows),cases=len(rows),rows=rows),indent=2)+'\n')

def source(body='show read resource byte at f\n        show read resource close at f',path='/dev/zero',call='perform consume taking owner',tail='show "done"',recover='show "caught"'):
 return f'''module Probe contains
    routine consume of type action taking f of type FileResource implements
        {body}
    routine main of type action implements
        attempt
            create owner of type FileResource set to read resource open at {json.dumps(path)}
            {call}
        recover taking failure of type FileResourceFailure then
            {recover}
        {tail}
'''

def fixture(name,s):
 p=out/(name+'.idiom');p.write_text(s);return p

def positive(name,s,expected):
 p=fixture(name,s);a=out/(name+'.c');b=out/(name+'-strict.c');j=out/(name+'.json')
 good(compiler,'emit',p,a);good(compiler,'emit','--ownership-required',p,b);assert a.read_bytes()==b.read_bytes();c=a.read_text();assert 'idiom_rabi_enter_planned_file_staged(' in c and 'r54_consume(owner)' in c
 good(compiler,'semantic','--resource-cfg-check',p,j);report=json.loads(j.read_text());assert report['post_type_checked'] and report['executable_admission'] and report['admission_profile']=='R54-single-file-consuming';q=report['cfg'];assert all(r['verified'] for r in q['parameters']+q['callers']);e=q['callers'][0]['bindings'][0]['exit_edges'];phase=q['call_phases'][0]
 actual=re.search(r'idiom_issue_resource_exit_plan\(\(const unsigned char\[\]\)\{([^}]*)\},\(const int64_t\[\]\)\{([^}]*)\},\(const unsigned char\[\]\)\{([^}]*)\},4\)',c);assert actual,c
 mask,origin,mode=([int(x) for x in g.strip(',').split(',')] for g in actual.groups());assert set(zip(mask,origin,mode))=={(x['exit_mask'],x['from'],int(bool(x['issue']))) for x in e};assert phase['preflight']!=phase['commit'];assert len(e)==4
 for tool in ('gcc','clang'):
  exe=out/(name+'-'+tool);opt=['-O2'] if tool=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'];good(tool,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',rt,*opt,a,'-o',exe);z=good(exe);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
 return dict(generated_schedule_rows=4,native_execution_lanes=2,ordinary_strict_equal=True)
for name,s,w in [('read_close',source(),b'0\n0\ndone\n'),('implicit_finish',source('show read resource byte at f'),b'0\ndone\n'),('close_only',source('show read resource close at f'),b'0\ndone\n'),('open_failure',source(path=str(out/'nonexistent')),b'caught\ndone\n'),('postcommit_read_failure',source(path=str(out)),b'caught\ndone\n'),('eof',source(path='/dev/null'),b'-1\n0\ndone\n'),('literals',source('show "hello \\\"world\\\""\n        show true\n        show read resource byte at f\n        show 7'),b'hello "world"\ntrue\n0\n7\ndone\n')]:
 check(name,lambda name=name,s=s,w=w:positive(name,s,w))
for name,s in [('use_after_close',source('show read resource close at f\n        show read resource byte at f')),('double_close',source('show read resource close at f\n        show read resource close at f')),('double_call',source(call='perform consume taking owner\n            perform consume taking owner')),('use_after_call',source(call='perform consume taking owner\n            show read resource byte at owner')),('wrong_argument',source(call='perform consume taking 7')),('unsupported_branch',source('if true then\n            show read resource byte at f')),('escape',source('show f')),('dynamic_path',source().replace('"/dev/zero"','argument at index 0')),('mutable_owner',source().replace('create owner of','create mutable owner of')),('extra_resource_blueprint',source().replace('module Probe contains\n','module Probe contains\n    blueprint Hidden defines\n        property hidden of type FileResource\n')),('extra_plain_blueprint',source().replace('module Probe contains\n','module Probe contains\n    blueprint Hidden defines\n        property hidden of type integer\n')),('multiple_params',source().replace('taking f of type FileResource implements','taking f of type FileResource and v of type integer implements').replace('taking owner\n','taking owner and 7\n')),('recovery_uses_payload',source(recover='show message from failure')),('ordinary_resource_result',source().replace('routine consume of type action','routine consume of type calculation').replace('taking f of type FileResource implements','taking f of type FileResource giving back FileResource implements').replace('show read resource byte at f\n        show read resource close at f','give back f'))]:
 def negative(name=name,s=s):
  p=fixture(name,s);dest=out/(name+'.c')
  for flags in ([],['--ownership-required']):
   dest.write_text('sentinel');z=run(compiler,'emit',*flags,p,dest);assert z.returncode==2 and dest.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  return dict(rejection_lanes=2)
 check(name,negative)
raise SystemExit(not all(r['passed'] for r in rows))
