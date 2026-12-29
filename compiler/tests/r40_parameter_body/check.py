#!/usr/bin/env python3
"""Conformance of diagnostic-only parameter lifecycle analysis, not execution."""
import json, os, pathlib, subprocess, sys
root=pathlib.Path(__file__).resolve().parents[2]; exe=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ, IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'), IDIOM_STDLIB_DIR=str(root/'stdlib'))
source='''module BodyPlan contains
    routine readOnly of type action taking input_file of type FileResource implements
        show read resource byte at input_file
        show 7
        show read resource byte at input_file
    routine explicitClose of type action taking close_file of type FileResource implements
        show read resource byte at close_file
        show read resource close at close_file
        show "done"
    routine doubleClose of type action taking double_file of type FileResource implements
        show read resource close at double_file
        show read resource close at double_file
    routine lateRead of type action taking late_file of type FileResource implements
        show read resource close at late_file
        show read resource byte at late_file
    routine wrongOwner of type action taking wrong_file of type FileResource and n of type integer implements
        show read resource byte at n
    routine nestedBody of type action taking nested_file of type FileResource implements
        if true then
            show read resource close at nested_file
    routine badEscape of type action taking escape_file of type FileResource implements
        show escape_file
    routine wrongFamily of type action taking buffer_owner of type BufferResource implements
        show 0
    routine twoOwners of type action taking first_owner of type FileResource and second_owner of type FileResource implements
        show 0
    routine literalOnly of type action taking literal_file of type FileResource implements
        show 42
    routine main of type action implements
        attempt
            create main_file of type FileResource set to read resource open at "/dev/zero"
            perform readOnly taking main_file
            perform explicitClose taking main_file
            perform twoOwners taking main_file and main_file
        recover taking problem of type FileResourceFailure then
            show 0
'''
src=out/'profile.idiom';src.write_text(source); report=out/'report.json'
def run(*args):return subprocess.run([str(exe),*map(str,args)],env=env,capture_output=True,timeout=120)
r=run('semantic','--resource-signatures',src,report); assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
j=json.loads(report.read_text()); names={r['routine']:r['name'] for r in j['routines']}; bodies={names[b['routine']]:b for b in j['parameter_bodies']}; routines={r['name']:r for r in j['routines']}; checks=[]
def check(name,ok):
    checks.append({'case':name,'passed':bool(ok)});print(name, 'PASS' if ok else 'FAIL',flush=True)
check('format-and-fence',j['parameter_body_version']==1 and j['executable_admission'] is False)
check('binding-identity',all(b['parameter_binding'] in [p['binding'] for p in routines[n]['parameters']] for n,b in bodies.items()))
a=bodies['readOnly'];check('entry-live',a['profile_verified'] and a['entry']=='live')
check('two-reads-preserve-owner',len(a['operations'])==2 and all(x['normal']=='live' and x['checked_failure']=='live' and x['failure_cleanup'] for x in a['operations']))
check('implicit-normal-cleanup',a['normal_exit']=='live' and a['normal_cleanup'])
a=bodies['explicitClose'];check('close-consumes-both-edges',a['profile_verified'] and a['operations'][-1]['normal']=='disposed' and a['operations'][-1]['checked_failure']=='disposed' and not a['operations'][-1]['failure_cleanup'])
check('no-double-cleanup-on-exit',a['normal_exit']=='disposed' and not a['normal_cleanup'])
for n,reason in [('doubleClose','use-after-consume'),('lateRead','use-after-consume'),('wrongOwner','wrong-owner'),('nestedBody','unsupported-statement'),('badEscape','unsupported-expression'),('wrongFamily','unsupported-signature'),('twoOwners','unsupported-signature')]:
    b=bodies[n];check(n,not b['profile_verified'] and b['reason']==reason and b['entry'] is None and b['operations']==[] and b['normal_cleanup'] is None)
a=bodies['literalOnly'];check('unused-owner-cleanup',a['profile_verified'] and a['operations']==[] and a['normal_cleanup'])
check('no-ordinary-body-row','main' not in bodies)
for c in j['calls']:
    t=c['conditional_transfer'];check('call-conditional-'+str(c['call']),not c['ownership_verified'] and (t is None if not c['shape_candidate'] else t['source_binding']==c['arguments'][0]['source_binding'] and t['parameter_binding']==c['arguments'][0]['parameter_binding'] and t['precommit_failure']==['live','absent'] and t['committed']==['consumed','live'] and t['postcommit_unwind']==['consumed','disposed'] and not t['caller_liveness_verified']))
for flags in ([],['--ownership-required']):
    p=out/'reject.c';p.write_text('sentinel');r=run('emit',*flags,src,p);check('admission-fence-'+str(flags),r.returncode==2 and b'E6R-T002' in r.stdout+r.stderr and p.read_text()=='sentinel')
a=report.read_bytes();r=run('semantic','--resource-signatures',src,report);check('deterministic-report',r.returncode==0 and report.read_bytes()==a)
summary={'cases':len(checks),'passed':sum(c['passed'] for c in checks),'rows':checks};(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);sys.exit(summary['passed']!=summary['cases'])
