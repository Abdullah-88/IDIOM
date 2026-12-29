#!/usr/bin/env python3
"""Exhaust direct local-owner call/read/close sequences through four operations."""
import itertools,json,os,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parents[2]; exe=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
seqs=[seq for n in range(1,5) for seq in itertools.product(('read','close','call'),repeat=n) if 'call' in seq]
lines=['module CallerReplay contains','    routine consume of type action taking f of type FileResource implements','        show read resource byte at f']
for i,seq in enumerate(seqs):
    lines.extend([f'    routine probe_{i} of type action implements','        attempt','            create owner of type FileResource set to read resource open at "/dev/zero"'])
    for op in seq: lines.append('            '+{'read':'show read resource byte at owner','close':'show read resource close at owner','call':'perform consume taking owner'}[op])
    lines.extend(['        recover taking failure of type FileResourceFailure then','            show 0'])
lines+=['    routine main of type action implements','        show 0'];src=out/'replay.idiom';src.write_text('\n'.join(lines)+'\n');dest=out/'replay.json';p=subprocess.run([str(exe),'semantic','--resource-signatures',str(src),str(dest)],env=env,capture_output=True,timeout=120);assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
j=json.loads(dest.read_text());cfg=j['resource_cfg_probe'];assert 'rejection' not in cfg,cfg; byid={r['routine']:r['name'] for r in j['routines']};rows={byid[r['routine']]:r for r in cfg['callers']};assert len(rows)==len(seqs),(len(rows),len(seqs));results=[]
for i,seq in enumerate(seqs):
    r=rows[f'probe_{i}']; valid=all(op=='read' for op in seq[:-1]) and seq[-1]=='call'
    if valid:
        b=r.get('bindings',[{}])[0];states=b.get('states',[]);edges=b.get('exit_edges',[]);call=next((s for s in states if s['kind']=='move'),{});phase=next((p for p in cfg['call_phases'] if p['commit']==call.get('site')),{});actual={(e['kind'],e['exit_mask'],e['disposal']) for e in edges if e['from'] in (phase.get('preflight'),call.get('site'))};ok=r['verified'] and phase.get('preflight')!=call.get('site') and call.get('before_mask')==2 and actual=={('resource-precommit',2,'live'),('resource-postcommit',4,'none')}
    else:ok=not r['verified'] and r['reason']=='cfg-rejected' and 'bindings' not in r
    results.append({'sequence':seq,'valid':valid,'passed':bool(ok)});print(i,seq,'PASS' if ok else 'FAIL',flush=True)
summary={'cases':len(results),'passed':sum(r['passed'] for r in results),'rows':results};(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);raise SystemExit(summary['passed']!=summary['cases'])
