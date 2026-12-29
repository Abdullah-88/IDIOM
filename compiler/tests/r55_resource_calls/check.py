#!/usr/bin/env python3
"""Multiple disjoint consuming calls, per-region independent cleanup verification."""
import json,os,re,subprocess,sys
from pathlib import Path
root=Path(__file__).resolve().parents[2]; compiler=Path(sys.argv[1]).resolve(); out=Path(sys.argv[2]).resolve();out.mkdir(parents=True,exist_ok=True)
rt=root/'bootstrap/user_runtime';env=dict(os.environ,IDIOM_RUNTIME_DIR=str(rt),IDIOM_STDLIB_DIR=str(root/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
rows=[]
def run(*args):return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=120)
def good(*args):
 z=run(*args);assert z.returncode==0,(args,z.returncode,z.stdout,z.stderr);return z

def source(paths,body='show read resource byte at f\n        show read resource close at f',markers=True):
 s=f'module Probe contains\n    routine consume of type action taking f of type FileResource implements\n        {body}\n    routine main of type action implements\n'
 if markers:s+='        show "start"\n'
 for i,p in enumerate(paths):
  s+=f'        attempt\n            create owner{i} of type FileResource set to read resource open at {json.dumps(p)}\n            perform consume taking owner{i}\n        recover taking failure{i} of type FileResourceFailure then\n            show "caught{i}"\n'
  if markers:s+=f'        show "after{i}"\n'
 return s+'        show "done"\n'
def check(name,fn):
 try: extra=fn() or {};rows.append(dict(case=name,passed=True,**extra));print(name,'PASS',flush=True)
 except Exception as e:rows.append(dict(case=name,passed=False,error=repr(e)));print(name,'FAIL',repr(e),flush=True)
 (out/'summary.json').write_text(json.dumps(dict(passed=sum(r['passed'] for r in rows),cases=len(rows),rows=rows),indent=2)+'\n')
def positive(name,paths,expected,body=None,markers=True):
 p=out/(name+'.idiom');p.write_text(source(paths,markers=markers,**({'body':body} if body else {})));a=out/(name+'.c');b=out/(name+'-strict.c');j=out/(name+'.json')
 good(compiler,'emit',p,a);good(compiler,'emit','--ownership-required',p,b);assert a.read_bytes()==b.read_bytes();c=a.read_text();n=len(paths)
 assert c.count('idiom_rabi_enter_planned_file_staged(')==n and c.count('static void r54_consume(')==1
 good(compiler,'semantic','--resource-cfg-check',p,j);report=json.loads(j.read_text());assert report['post_type_checked'] and report['executable_admission'];q=report['cfg'];assert all(r['verified'] for r in q['parameters']+q['callers']);bindings=q['callers'][0]['bindings'];assert len(bindings)==len(q['call_phases'])==n
 actual=re.findall(r'idiom_issue_resource_exit_plan\(\(const unsigned char\[\]\)\{([^}]*)\},\(const int64_t\[\]\)\{([^}]*)\},\(const unsigned char\[\]\)\{([^}]*)\},4\)',c);assert len(actual)==n
 def vector(groups):return frozenset(zip(*([int(x) for x in g.strip(',').split(',')] for g in groups)))
 expected_vectors={frozenset((x['exit_mask'],x['from'],int(bool(x['issue']))) for x in b['exit_edges']) for b in bindings};assert set(map(vector,actual))==expected_vectors
 for b in bindings:
  assert {(x['kind'],x['exit_mask']) for x in b['exit_edges']}=={('next',4),('exception',1),('resource-precommit',2),('resource-postcommit',4)}
  assert len({x['acquisition_site'] for x in b['exit_edges']})==1
 for tool in ('gcc','clang'):
  exe=out/(name+'-'+tool);opt=['-O2'] if tool=='gcc' else ['-O1','-g','-fsanitize=address,undefined','-fno-omit-frame-pointer'];good(tool,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',rt,*opt,a,'-o',exe);z=good(exe);assert z.stdout==expected and not z.stderr,(z.stdout,z.stderr)
 return dict(regions=n,generated_schedule_rows=4*n,native_execution_lanes=2)
def expected(values,markers=True):return (('start\n' if markers else '')+''.join(v+(f'after{i}\n' if markers else '') for i,v in enumerate(values))+'done\n').encode()
missing=str(out/'missing-file');directory=str(out)
for name,paths,values,body,markers in [('two',['/dev/zero','/dev/null'],['0\n0\n','-1\n0\n'],None,True),('mixed',[missing,'/dev/zero',directory,'/dev/null'],['caught0\n','0\n0\n','caught2\n','-1\n0\n'],None,True),('eight',['/dev/zero']*8,['0\n0\n']*8,None,True),('implicit',['/dev/zero','/dev/null'],['0\n','-1\n'],'show read resource byte at f',True),('faults',['/dev/zero']*3,['0\n0\n']*3,None,False)]:
 check(name,lambda name=name,paths=paths,values=values,body=body,markers=markers:positive(name,paths,expected(values,markers),body,markers))
base=source(['/dev/zero']*2)
for name,s in [('nine',source(['/dev/zero']*9)),('double_call',base.replace('perform consume taking owner0','perform consume taking owner0\n            perform consume taking owner0')),('cross_region',base.replace('perform consume taking owner1','perform consume taking owner0')),('after_consumption',base.replace('perform consume taking owner1','perform consume taking owner1\n            show read resource byte at owner1')),('recovery_reference',base.replace('show "caught1"','show message from failure1')),('nonliteral_tail',base.replace('show "done"','show 1 plus 2')),('nonliteral_path',base.replace('"/dev/zero"','argument at index 0',1)),('callee_use_after_close',source(['/dev/zero']*2,'show read resource close at f\n        show read resource byte at f'))]:
 def negative(name=name,s=s):
  p=out/(name+'.idiom');p.write_text(s);d=out/(name+'.c')
  for flags in ([],['--ownership-required']):
   d.write_text('sentinel');z=run(compiler,'emit',*flags,p,d);assert z.returncode==2 and d.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
  return dict(rejection_lanes=2)
 check(name,negative)
raise SystemExit(not all(r['passed'] for r in rows))
