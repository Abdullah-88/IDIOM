#!/usr/bin/env python3
"""Independent bounded model for one-resource parameter lifetime projections.

Enumerates all byte/close sequences through length five.  This deliberately
checks a diagnostic profile, not caller liveness, executable CFG, or ABI.
"""
import itertools, json, os, pathlib, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[2]
exe=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ, IDIOM_RUNTIME_DIR=str(ROOT/'bootstrap/user_runtime'), IDIOM_STDLIB_DIR=str(ROOT/'stdlib'))
sequences={}; lines=['module ReplayProfile contains']
for length in range(6):
    for seq in itertools.product(('byte','close'),repeat=length):
        n=len(sequences); name=f'probe_{n}'; owner=f'file_{n}'; sequences[name]=seq
        lines.append(f'    routine {name} of type action taking {owner} of type FileResource implements')
        if not seq:lines.append('        show 0')
        for op in seq:lines.append(f'        show read resource {op} at {owner}')
lines+=['    routine main of type action implements','        show 0']
src=out/'replay.idiom';src.write_text('\n'.join(lines)+'\n');report=out/'replay.json'
p=subprocess.run([str(exe),'semantic','--resource-signatures',str(src),str(report)],env=env,capture_output=True,timeout=120)
assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
j=json.loads(report.read_text());assert j['parameter_body_version']==1 and j['executable_admission'] is False
byid={r['routine']:r for r in j['routines']}; bodies={byid[b['routine']]['name']:b for b in j['parameter_bodies']};assert set(bodies)==set(sequences)

def model(seq):
    live=True; rows=[]
    for op in seq:
        if not live:return None
        live=op!='close'
        state='live' if live else 'disposed'
        rows.append((op,'live',state,state,live))
    return rows, 'live' if live else 'disposed',live

def check(body,seq):
    m=model(seq)
    if m is None:
        return (body['profile_verified'] is False and body['reason']=='use-after-consume' and body['entry'] is None and not body['operations'] and body['normal_exit'] is None and body['normal_cleanup'] is None)
    rows,exit_state,cleanup=m
    got=[(r['operation'],r['incoming'],r['normal'],r['checked_failure'],r['failure_cleanup']) for r in body['operations']]
    sites=[r['site'] for r in body['operations']]
    return (body['profile_verified'] is True and body['reason'] is None and body['entry']=='live' and got==rows and sites==sorted(set(sites)) and body['normal_exit']==exit_state and body['normal_cleanup'] is cleanup)
results=[]
for name,seq in sequences.items():
    b=bodies[name];ok=check(b,seq) and b['parameter_binding']==byid[b['routine']]['parameters'][0]['binding']
    results.append({'routine':name,'operations':seq,'expected_valid':model(seq) is not None,'passed':ok})
    print(name,','.join(seq) or '(unused owner)', 'PASS' if ok else 'FAIL',flush=True)
summary={'cases':len(results),'passed':sum(r['passed'] for r in results),'valid_sequences':sum(r['expected_valid'] for r in results),'invalid_sequences':sum(not r['expected_valid'] for r in results),'rows':results}
(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);sys.exit(summary['passed']!=summary['cases'])
