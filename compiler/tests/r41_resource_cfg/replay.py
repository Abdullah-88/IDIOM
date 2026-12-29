#!/usr/bin/env python3
"""Independent lifecycle oracle compared with shared native operation-CFG masks."""
import itertools,json,os,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parents[2]; exe=pathlib.Path(sys.argv[1]).resolve(); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
seqs=[seq for n in range(6) for seq in itertools.product(('byte','close'),repeat=n)]
lines=['module ReplayCfg contains']
for i,seq in enumerate(seqs):
    lines.append(f'    routine probe_{i} of type action taking owner of type FileResource implements')
    lines.extend(f'        show read resource {op} at owner' for op in seq)
    if not seq:lines.append('        show 0')
lines+=['    routine main of type action implements','        show 0']
src=out/'replay.idiom';src.write_text('\n'.join(lines)+'\n');dest=out/'replay.json';p=subprocess.run([str(exe),'semantic','--resource-signatures',str(src),str(dest)],env=env,capture_output=True,timeout=120);assert p.returncode==0,(p.returncode,p.stdout,p.stderr)
j=json.loads(dest.read_text());cfg=j['resource_cfg_probe'];assert 'rejection' not in cfg,cfg; by_id={r['routine']:r for r in j['routines']}; rows={by_id[r['routine']]['name']:r for r in cfg['parameters']};assert len(rows)==len(seqs)
results=[]
for i,seq in enumerate(seqs):
    r=rows[f'probe_{i}'];valid='close' not in seq[:-1]
    if not valid:ok=not r['verified'] and r['reason']=='cfg-rejected' and 'exit_edges' not in r
    else:
        expected=[('move' if op=='close' else 'read',2) for op in seq];normal_mask=4 if seq and seq[-1]=='close' else 2
        states=r.get('states',[]);edges=r.get('exit_edges',[]);failure={e['from']:e for e in edges if e['issue']=='FileResourceFailure'}
        ok=(r['verified'] and r['parameter_binding']==by_id[r['routine']]['parameters'][0]['binding'] and [(s['kind'],s['before_mask']) for s in states]==expected and len(failure)==len(seq) and len([e for e in edges if not e['issue']])==1 and all(e['exit_mask']==normal_mask and e['disposal']==('live' if normal_mask==2 else 'none') for e in edges if not e['issue']))
        for op,s in zip(seq,states):
            e=failure.get(s['site'],{}); mask=4 if op=='close' else 2
            ok=ok and e.get('before_mask')==2 and e.get('exit_mask')==mask and e.get('disposal')==('live' if mask==2 else 'none')
    results.append({'sequence':seq,'valid':valid,'passed':bool(ok)});print(i,seq,'PASS' if ok else 'FAIL',flush=True)
summary={'cases':len(results),'passed':sum(r['passed'] for r in results),'rows':results};(out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(summary['passed'],'/',summary['cases']);raise SystemExit(summary['passed']!=summary['cases'])
