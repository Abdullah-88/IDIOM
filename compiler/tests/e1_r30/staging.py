#!/usr/bin/env python3
"""Deterministically change the staged provider after initial verification."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]);env={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')};env.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_CC='/usr/bin/gcc')
def run(*args,extra=None):
 q=subprocess.run(list(map(str,args)),env={**env,**(extra or {})},capture_output=True,text=True,timeout=180);return [q.returncode,q.stdout,q.stderr]
with tempfile.TemporaryDirectory(prefix='idiom-r30-stage-') as td:
 w=Path(td);key=w/'key';pub=w/'pub';source=w/'Alpha.idiom';bundle=w/'bundle'
 source.write_text('module Alpha contains\n    export clean\n    routine clean of type calculation taking xs of type list of integer giving back integer implements\n        give back length of xs\n')
 assert run('openssl','genpkey','-algorithm','ED25519','-out',key)[0]==0
 assert run('openssl','pkey','-in',key,'-pubout','-out',pub)[0]==0
 q=run(sys.executable,R/'tools/purity-attest.py','attest','--compiler',C,'--source',source,'--module','Alpha','--routine','clean','--key',key,'--output',bundle,'--param-types','list of integer','--result-type','integer');assert q[0]==0,q
 main=bundle/'main.idiom';main.write_text('module Probe contains\n    import clean from Alpha\n    routine probe of type calculation taking dummy of type integer giving back integer implements\n        create xs of type list of integer set to list of integer containing 7\n        give back clean taking xs\n    routine main of type action implements\n        show interpolate "{probe taking 1}"\n')
 original=(bundle/'Alpha.o').read_bytes();wrapper=w/'cc';wrapper.write_text('#!'+sys.executable+'\nimport pathlib,os,sys\np=pathlib.Path('+repr(str(bundle/'Alpha.o'))+')\np.write_bytes(p.read_bytes()+b"staged-mutation")\nos.execv("/usr/bin/gcc",["/usr/bin/gcc",*sys.argv[1:]])\n');wrapper.chmod(0o755)
 dest=w/'rejected';q=run(C,'build','--interface-only',main,'-o',dest,extra={'IDIOM_PURITY_PUBLIC_KEY':str(pub),'IDIOM_CC':str(wrapper)})
 passed=q==[2,'','IDIOM-S1|E3-PURITY003|0|0\n'] and not dest.exists() and (bundle/'Alpha.o').read_bytes()!=original
 O.write_text(json.dumps({'case':'deterministic post-verification artifact mutation','passed':passed,'observed':q,'output_not_published':not dest.exists()},indent=2)+'\n');print(passed,q,flush=True);raise SystemExit(not passed)
