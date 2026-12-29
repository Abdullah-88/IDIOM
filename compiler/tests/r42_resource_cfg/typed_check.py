#!/usr/bin/env python3
"""Strict diagnostic mode must type-check before publishing any CFG rows."""
import json, pathlib, subprocess, sys, os
root=pathlib.Path(__file__).resolve().parents[2]; exe=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
base='''module Probe contains
    routine consume of type action taking f of type FileResource implements
        show read resource byte at f
    routine main of type action implements
        attempt
            create owner of type FileResource set to read resource open at "/dev/zero"
            perform consume taking owner
        recover taking failure of type FileResourceFailure then
            show 0
'''
cases=[('valid',base,True),('wrong-argument',base.replace('taking owner\n','taking 42\n'),False),('bad-type',base.replace('show 0','create n of type integer set to "wrong"'),False),('double-consume',base.replace('perform consume taking owner\n','perform consume taking owner\n            perform consume taking owner\n'),False),('bad-callee',base.replace('show read resource byte at f','show read resource close at f\n        show read resource byte at f'),False),('read-after-call',base.replace('perform consume taking owner','perform consume taking owner\n            show read resource byte at owner'),False)]
rows=[]
version=subprocess.check_output([str(exe),'version'],text=True)
new_profile=any(profile in version for profile in ('R54-consuming-resource-preview','R55-sequential-resource-preview','R56-multi-transfer-runtime-preview','R56-native-multi-experimental','R57-multi-region-preview','R58-resource-channel-preview'))
for name,src,valid in cases:
    f=out/(name+'.idiom');f.write_text(src);d=out/(name+'.json');d.write_text('sentinel')
    z=subprocess.run([str(exe),'semantic','--resource-cfg-check',str(f),str(d)],env=env,capture_output=True,timeout=120)
    try:
        if valid:
            assert z.returncode==0,(z.returncode,z.stdout,z.stderr);j=json.loads(d.read_text());assert j['post_type_checked'] and j['executable_admission']==new_profile;assert j['cfg']['version']==2 and len(j['cfg']['call_phases'])==1;assert all(r['verified'] for r in j['cfg']['parameters']+j['cfg']['callers'])
        else:assert z.returncode==2 and d.read_text()=='sentinel',(z.returncode,z.stdout,z.stderr)
        rows.append([name,True,'']);print(name,'PASS',flush=True)
    except Exception as e:rows.append([name,False,repr(e)]);print(name,'FAIL',repr(e),flush=True)
(out/'summary.json').write_text(json.dumps({'passed':sum(r[1] for r in rows),'cases':len(rows),'rows':rows},indent=2));raise SystemExit(not all(r[1] for r in rows))
