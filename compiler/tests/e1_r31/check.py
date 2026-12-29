#!/usr/bin/env python3
"""Test explicit source-backed generic specialization contracts on native consumers."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True,exist_ok=True)
E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')}; E.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_CC='/usr/bin/gcc',PYTHONDONTWRITEBYTECODE='1')
rows=[]
def run(*args,trust=None):
 e=dict(E)
 if trust is not None:e['IDIOM_PURITY_PUBLIC_KEY']=str(trust)
 q=subprocess.run(list(map(str,args)),env=e,capture_output=True,text=True,timeout=180); return [q.returncode,q.stdout,q.stderr]
def check(name,ok,obs):
 rows.append(dict(name=name,passed=bool(ok),observed=obs)); print(('PASS ' if ok else 'FAIL ')+name,flush=True); (O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
base='module Alpha contains\n    export original\n'
identity=base+'    routine original of type calculation generic over T taking data of type T giving back T implements\n        give back data\n'
record=base+'    export Detail\n    blueprint Detail defines\n        property code of type integer\n        property notes of type list of string\n    routine original of type calculation generic over T taking data of type T giving back optional T implements\n        give back present of T taking data\n'
unwrap=base+'    routine original of type calculation generic over T taking opt of type optional T and fallback of type T giving back T implements\n        match opt with\n            when present of T as value then\n                give back value\n            when absent of T then\n                give back fallback\n'
cases=[('integer',identity,'integer','','        give back specialized from Provider taking 42\n','42'),('boolean',identity,'boolean','','        if specialized from Provider taking true then\n            give back 42\n        give back 0\n','42'),('record',record,'Detail','    import Detail from Alpha\n','        create data of type Detail set to build Detail providing\n            code as 42\n            notes as list of string containing "managed"\n        create val of type optional Detail set to specialized from Provider taking data\n        match val with\n            when present of Detail as detail then\n                give back code from detail\n            when absent of Detail then\n                give back 0\n','42'),('optional_multi',unwrap,'integer','','        create val of type optional integer set to present of integer taking 42\n        give back specialized from Provider taking val and 9\n','42')]
with tempfile.TemporaryDirectory(prefix='idiom-r31-') as td:
 w=Path(td); key=w/'key.pem'; pub=w/'public.pem'; src=w/'Alpha.idiom'
 assert run('openssl','genpkey','-algorithm','ED25519','-out',key)[0]==0
 assert run('openssl','pkey','-in',key,'-pubout','-out',pub)[0]==0
 def specialize(d,t,alias='specialized'):
  return run(sys.executable,R/'tools/purity-specialize.py','--compiler',C,'--source',src,'--module','Alpha','--routine','original','--export-as',alias,'--type-argument',t,'--key',key,'--output',d)
 for name,source,t,imports,body,expected in cases:
  src.write_text(source); d=w/name; q=specialize(d,t); check(name+' signed specialization',q[0]==0,q)
  if not d.exists():continue
  f=d/'main.idiom'; f.write_text('module Probe contains\n    import specialized from Alpha as Provider\n'+imports+'    routine probe of type calculation taking dummy of type integer giving back integer implements\n'+body+'    routine main of type action implements\n        show interpolate "{probe taking 1}"\n')
  q=run(C,'run','--interface-only','--ownership-required',f,trust=pub); check(name+' native strict execution',q[0]==0 and q[1]==expected+'\n',q)
  q=run(C,'run','--interface-only',f);check(name+' untrusted rejection',q[0]==2 and 'S0-P004' in q[2],q)
  q=run(sys.executable,R/'tools/purity-attest.py','verify','--bundle',d,'--public-key',pub,'--compiler-sha256',hashlib.sha256(C.read_bytes()).hexdigest(),'--module','Alpha','--routine','specialized');check(name+' signature verification',q[0]==0,q)
  text=(d/'Alpha.idiom-interface').read_text(); check(name+' only concrete export', 'routine specialized of type calculation' in text and 'routine original of type' not in text,text)
 src.write_text(identity.replace('give back data','show "effect"\n        give back data'));q=specialize(w/'effect','integer');check('hidden generic effect rejected',q[0]!=0 and not (w/'effect').exists(),q)
 src.write_text(identity);q=specialize(w/'unknown','Unknown');check('unknown nominal rejected',q[0]!=0 and not (w/'unknown').exists(),q)
 q=specialize(w/'collision','integer','original');check('export collision rejected',q[0]!=0 and not (w/'collision').exists(),q)
 q=specialize(w/'inject','integer giving back string');check('type syntax injection rejected',q[0]!=0 and not (w/'inject').exists(),q)
 src.write_text(identity.replace('    export original\n',''));q=specialize(w/'private','integer');check('private template rejected',q[0]!=0 and not (w/'private').exists(),q)
print(sum(x['passed'] for x in rows),'/',len(rows));raise SystemExit(not all(x['passed'] for x in rows))
