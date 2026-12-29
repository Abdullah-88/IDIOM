#!/usr/bin/env python3
"""R41 diagnostic CFG evidence and fail-closed executable admission."""
import json, pathlib, subprocess, sys, os
root=pathlib.Path(__file__).resolve().parents[2]; exe=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
results=[]
def run(*args):return subprocess.run([str(exe),*map(str,args)],env=env,capture_output=True,timeout=120)
def case(name, body, caller, check):
    source='module Probe contains\n    routine consume of type action taking f of type FileResource implements\n'+''.join('        '+x+'\n' for x in body)+'    routine main of type action implements\n'+''.join('        '+x+'\n' for x in caller)
    p=out/(name+'.idiom');p.write_text(source);report=out/(name+'.json');z=run('semantic','--resource-signatures',p,report)
    try:
        assert z.returncode==0,(z.returncode,z.stdout,z.stderr)
        j=json.loads(report.read_text());q=j['resource_cfg_probe'];assert not j['executable_admission'];assert 'rejection' not in q,q;assert q['version']==1 and not q['executable_admission'];check(j,q)
        for flags in ([],['--ownership-required']):
            target=out/(name+'.c');target.write_text('sentinel');z=run('emit',*flags,p,target);assert z.returncode==2 and b'E6R-T002' in z.stdout+z.stderr and target.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
        a=report.read_bytes();z=run('semantic','--resource-signatures',p,report);assert z.returncode==0 and report.read_bytes()==a
        results.append((name,True,''));print(name,'PASS',flush=True)
    except Exception as e:
        results.append((name,False,repr(e)));print(name,'FAIL',repr(e),flush=True)
def callee(j,q):
    r=q['parameters'][0];assert r['parameter_binding']==j['routines'][0]['parameters'][0]['binding'];assert r['verified'];return r
no_call=['show 0']
def read(j,q):
    r=callee(j,q);assert [s['before_mask'] for s in r['states']]==[2];assert any(e['issue']=='FileResourceFailure' and e['exit_mask']==2 and e['disposal']=='live' for e in r['exit_edges']);assert any(not e['issue'] and e['exit_mask']==2 for e in r['exit_edges'])
def close(j,q):
    r=callee(j,q);assert [s['before_mask'] for s in r['states']]==[2,2];assert any(e['issue']=='FileResourceFailure' and e['exit_mask']==4 and e['disposal']=='none' for e in r['exit_edges']);assert any(not e['issue'] and e['exit_mask']==4 for e in r['exit_edges'])
def bad(j,q):
    r=q['parameters'][0];assert not r['verified'] and r['reason']=='cfg-rejected' and 'exit_edges' not in r,r
case('read',['show read resource byte at f'],no_call,read)
case('close',['show read resource byte at f','show read resource close at f'],no_call,close)
case('double-close',['show read resource close at f','show read resource close at f'],no_call,bad)
case('read-after-close',['show read resource close at f','show read resource byte at f'],no_call,bad)
prefix=['attempt','    create owner of type FileResource set to read resource open at "/dev/zero"']
suffix=['recover taking failure of type FileResourceFailure then','    show 0']
def assert_true(x):assert x
case('unused',['show 1'],no_call,lambda j,q:assert_true(any(e['exit_mask']==2 and e['disposal']=='live' for e in callee(j,q)['exit_edges'])))
def valid_call(j,q):
    r=q['callers'][0];assert r['verified'],r; b=r['bindings'][0];assert b['binding']==j['calls'][0]['arguments'][0]['source_binding'];site=j['calls'][0]['call'];assert any(s['site']==site and s['kind']=='move' and s['before_mask']==2 for s in b['states']);edges=[e for e in b['exit_edges'] if e['from']==site];assert {(e['kind'],e['exit_mask'],e['disposal']) for e in edges}=={('resource-precommit',2,'live'),('resource-postcommit',4,'none')},edges;assert len(q['call_exception_edges'])==2
case('call',['show read resource byte at f'],prefix+['    perform consume taking owner']+suffix,valid_call)
def invalid_call(j,q):
    r=q['callers'][0];assert not r['verified'] and r['reason']=='cfg-rejected' and 'bindings' not in r,r
case('double-call',['show 0'],prefix+['    perform consume taking owner','    perform consume taking owner']+suffix,invalid_call)
case('read-after-call',['show 0'],prefix+['    perform consume taking owner','    show read resource byte at owner']+suffix,invalid_call)
case('closed-before-call',['show 0'],prefix+['    show read resource close at owner','    perform consume taking owner']+suffix,invalid_call)
case('conditional-consume',['show 0'],prefix+['    if true then','        perform consume taking owner','    show read resource byte at owner']+suffix,invalid_call)
case('escape',['show 0'],prefix+['    show owner','    perform consume taking owner']+suffix,lambda j,q:assert_true(not q['callers'][0]['verified']))
case('wrong-argument',['show 0'],prefix+['    perform consume taking 42']+suffix,lambda j,q:assert_true(not q['callers'][0]['verified']))
case('loan-fence',['show 0'],prefix+['    borrow owner within','        perform consume taking owner']+suffix,lambda j,q:assert_true(not q['callers'][0]['verified'] and q['callers'][0]['reason']=='outside-bounded-caller-profile'))
case('mutually-exclusive',['show 0'],prefix+['    if true then','        perform consume taking owner','    otherwise','        perform consume taking owner']+suffix,lambda j,q:assert_true(q['callers'][0]['verified'] and len(q['call_exception_edges'])==4))
case('independent-files',['show 0'],prefix+['    create second of type FileResource set to read resource open at "/dev/zero"','    perform consume taking owner','    perform consume taking second']+suffix,lambda j,q:assert_true(q['callers'][0]['verified'] and len(q['callers'][0]['bindings'])==2 and len(q['call_exception_edges'])==4))
summary={'cases':len(results),'passed':sum(x[1] for x in results),'rows':results};(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);raise SystemExit(summary['passed']!=summary['cases'])
