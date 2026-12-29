#!/usr/bin/env python3
"""Native scalar contract v2 regression. Keys and binaries are ephemeral."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True,exist_ok=True)
E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')};E.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_CC='/usr/bin/gcc')
rows=[]
def run(*args,trust=None):
 e=dict(E)
 if trust is not None:e['IDIOM_PURITY_PUBLIC_KEY']=str(trust)
 q=subprocess.run(list(map(str,args)),env=e,capture_output=True,text=True,timeout=120);return [q.returncode,q.stdout,q.stderr]
def check(name,ok,actual):
 rows.append(dict(case=name,passed=bool(ok),actual=actual));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if ok else 'FAIL',flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);key=w/'key';pub=w/'pub';assert run('openssl','genpkey','-algorithm','ED25519','-out',key)[0]==0;assert run('openssl','pkey','-in',key,'-pubout','-out',pub)[0]==0
 src=w/'Alpha.idiom'
 cases=[('bool_identity',['boolean'],'boolean','give back x0',['false'],'false'),('string_identity',['string'],'string','give back x0',['"quoted café"'],'quoted café'),('int_to_text',['integer'],'string','give back text of integer x0',['42'],'42'),('bool_int',['boolean','integer'],'integer','if x0 then\n            give back x1\n        give back 0',['true','17'],'17'),('mixed',['integer','boolean','string'],'string','if x1 then\n            give back x2\n        give back text of integer x0',['3','true','"hello"'],'hello'),('eight',['integer']*8,'integer','give back x0 plus x7',['1','2','3','4','5','6','7','8'],'9')]
 def source(params,result,body):
  src.write_text('module Alpha contains\n    export clean\n    export noisy\n    routine clean of type calculation '+ 'taking '+' and '.join(f'x{i} of type {t}' for i,t in enumerate(params))+f' giving back {result} implements\n        '+body+'\n    routine noisy of type calculation taking n of type integer giving back integer implements\n        show "effect"\n        give back n\n')
 def attest(bundle,params,result,routine='clean'):
  return run(sys.executable,R/'tools/purity-attest.py','attest','--compiler',C,'--source',src,'--module','Alpha','--routine',routine,'--key',key,'--output',bundle,'--param-types',','.join(params),'--result-type',result)
 for name,params,result,body,args,expected in cases:
  if len(sys.argv)>3 and name not in sys.argv[3:]:continue
  source(params,result,body);d=w/name;q=attest(d,params,result);check(name+' attestation',q[0]==0,q)
  if not d.exists():continue
  f=d/'main.idiom';f.write_text('module Probe contains\n    import clean from Alpha as A\n    routine main of type action implements\n        show interpolate '+json.dumps('{clean from A taking '+' and '.join(args)+'}',ensure_ascii=False)+'\n')
  q=run(C,'run','--interface-only','--ownership-required',f,trust=pub);check(name+' native strict execution',q[0]==0 and q[1]==expected+'\n',q)
  q=run(C,'run','--interface-only',f);check(name+' no key',q[0]==2 and 'S0-P004' in q[2],q)
  q=run(sys.executable,R/'tools/purity-attest.py','verify','--bundle',d,'--public-key',pub,'--compiler-sha256',hashlib.sha256(C.read_bytes()).hexdigest(),'--module','Alpha','--routine','clean');check(name+' external verification',q[0]==0,q)
  if name=='mixed':
   m=d/'Alpha.purity';s=d/'Alpha.purity.sig';raw=m.read_bytes();sig=s.read_bytes()
   for desc,old,new in [('order',b'(integer, boolean, string)',b'(boolean, integer, string)'),('result',b'-> string',b'-> boolean'),('arity',b'(integer, boolean, string)',b'(integer, boolean)'),('policy',b'scalar-v2',b'scalar-v3'),('downgrade',b'IDIOM-PURITY-LEAF-2',b'IDIOM-PURITY-LEAF-1')]:
    m.write_bytes(raw.replace(old,new));assert run('openssl','pkeyutl','-sign','-rawin','-inkey',key,'-in',m,'-out',s)[0]==0
    target=d/'rejected';q=run(C,'build','--interface-only',f,'-o',target,trust=pub);check('re-signed wrong '+desc,q[0]==2 and 'E3-PURITY002' in q[2] and not target.exists(),q)
   m.write_bytes(raw);s.write_bytes(sig)
   f.write_text('module Probe contains\n    import clean from Alpha as A\n    import noisy from Alpha as A\n    routine main of type action implements\n        show interpolate "{noisy from A taking 4}"\n');q=run(C,'run','--interface-only',f,trust=pub);check('uncertified sibling',q[0]==2 and 'S0-P004' in q[2],q)
 source(['integer'],'integer','show "effect"\n        give back x0');q=attest(w/'effectful',['integer'],'integer');check('effectful source rejected',q[0]!=0 and not (w/'effectful').exists(),q)
 source(['integer'],'integer','give back x0');q=attest(w/'wrongresult',['integer'],'boolean');check('wrong requested result rejected',q[0]!=0 and not (w/'wrongresult').exists(),q)
 for name,params in [('too many',['integer']*9),('aggregate',['list of integer'])]:
  q=attest(w/name,params,'integer');check(name+' rejected',q[0]!=0 and not (w/name).exists(),q)
print(sum(x['passed'] for x in rows),'/',len(rows));raise SystemExit(not all(x['passed'] for x in rows))
