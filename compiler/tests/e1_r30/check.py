#!/usr/bin/env python3
"""Concrete-value purity contracts. Ephemeral test keys."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(sys.argv[1]).resolve();O=Path(sys.argv[2]).resolve();O.mkdir(parents=True,exist_ok=True)
E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')};E.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_CC='/usr/bin/gcc')
rows=[]
def run(*args,trust=None):
 e=dict(E)
 if trust is not None:e['IDIOM_PURITY_PUBLIC_KEY']=str(trust)
 q=subprocess.run(list(map(str,args)),env=e,capture_output=True,text=True,timeout=180);return [q.returncode,q.stdout,q.stderr]
def check(name,ok,obs):
 rows.append(dict(name=name,passed=bool(ok),observed=obs));print(('PASS ' if ok else 'FAIL ')+name,flush=True);(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n')
base='module Alpha contains\n    export clean\n'
record='    export Detail\n    blueprint Detail defines\n        property code of type integer\n        property notes of type list of string\n'
recursive='    export Tree\n    blueprint Tree defines\n        property value of type integer\n        property children of type list of Tree\n'
def routine(p,r,b):return f'    routine clean of type calculation taking data of type {p} giving back {r} implements\n        '+b+'\n'
cases=[
 ('list_param',base+routine('list of integer','integer','give back length of data'),'list of integer','integer','', '        create xs of type list of integer set to list of integer containing 7\n        give back clean from Provider taking xs\n','1'),
 ('list_result',base+routine('integer','list of integer','give back list of integer containing data'),'integer','list of integer','','        create xs of type list of integer set to clean from Provider taking 42\n        give back item at index 0 in xs\n','42'),
 ('optional_scalar',base+routine('integer','optional integer','give back present of integer taking data'),'integer','optional integer','','        create val of type optional integer set to clean from Provider taking 42\n        match val with\n            when present of integer as num then\n                give back num\n            when absent of integer then\n                give back 0\n','42'),
 ('record',base+record+routine('Detail','Detail','give back data'),'Detail','Detail','    import Detail from Alpha\n','        create data of type Detail set to build Detail providing\n            code as 42\n            notes as list of string containing "managed"\n        create copy of type Detail set to clean from Provider taking data\n        give back code from copy\n','42'),
 ('generic_optional_record',base+record+'    routine genericWrap of type calculation generic over T taking value of type T giving back optional T implements\n        give back present of T taking value\n'+routine('Detail','optional Detail','give back genericWrap taking data'),'Detail','optional Detail','    import Detail from Alpha\n','        create data of type Detail set to build Detail providing\n            code as 42\n            notes as list of string containing "managed"\n        create val of type optional Detail set to clean from Provider taking data\n        match val with\n            when present of Detail as detail then\n                give back code from detail\n            when absent of Detail then\n                give back 0\n','42'),
 ('recursive_record',base+recursive+routine('integer','Tree','give back build Tree providing\n            value as data\n            children as empty list of Tree'),'integer','Tree','    import Tree from Alpha\n','        create root of type Tree set to clean from Provider taking 42\n        give back value from root\n','42'),
 ('managed_copy',base+routine('list of integer','list of integer','create mutable copy of type list of integer set to data\n        append 9 into copy\n        give back copy'),'list of integer','list of integer','','        create xs of type list of integer set to list of integer containing 7\n        create ys of type list of integer set to clean from Provider taking xs\n        give back length of xs times 10 plus length of ys\n','12'),
 ('optional_parameter',base+routine('optional integer','integer','match data with\n            when present of integer as num then\n                give back num\n            when absent of integer then\n                give back 0'),'optional integer','integer','','        create val of type optional integer set to present of integer taking 42\n        give back clean from Provider taking val\n','42'),
 ('record_list',base+record+routine('Detail','list of Detail','give back list of Detail containing data'),'Detail','list of Detail','    import Detail from Alpha\n','        create data of type Detail set to build Detail providing\n            code as 42\n            notes as list of string containing "managed"\n        create result of type list of Detail set to clean from Provider taking data\n        create entry of type Detail set to item at index 0 in result\n        give back code from entry\n','42'),
 ('mixed_aggregate',base+'    routine clean of type calculation taking xs of type list of integer and flag of type boolean and n of type integer giving back integer implements\n        if flag then\n            give back length of xs plus n\n        give back 0\n','list of integer,boolean,integer','integer','','        create xs of type list of integer set to list of integer containing 7\n        give back clean from Provider taking xs and true and 41\n','42'),
]
with tempfile.TemporaryDirectory(prefix='idiom-r30-') as td:
 w=Path(td);key=w/'key.pem';pub=w/'public.pem';src=w/'Alpha.idiom'
 assert run('openssl','genpkey','-algorithm','ED25519','-out',key)[0]==0
 assert run('openssl','pkey','-in',key,'-pubout','-out',pub)[0]==0
 def attest(d,params,result):return run(sys.executable,R/'tools/purity-attest.py','attest','--compiler',C,'--source',src,'--module','Alpha','--routine','clean','--key',key,'--output',d,'--param-types',params,'--result-type',result)
 for name,source,params,result,imports,body,expected in cases:
  if len(sys.argv)>3 and name not in sys.argv[3:]:continue
  src.write_text(source);d=w/name;q=attest(d,params,result);check(name+' attest',q[0]==0,q)
  if not d.exists():continue
  f=d/'main.idiom';f.write_text('module Probe contains\n    import clean from Alpha as Provider\n'+imports+'    routine probe of type calculation taking dummy of type integer giving back integer implements\n'+body+'    routine main of type action implements\n        show interpolate "{probe taking 1}"\n')
  q=run(C,'run','--interface-only','--ownership-required',f,trust=pub);check(name+' native strict result',q[0]==0 and q[1]==expected+'\n',q)
  q=run(C,'run','--interface-only',f);check(name+' untrusted rejection',q[0]==2 and 'S0-P004' in q[2],q)
  q=run(sys.executable,R/'tools/purity-attest.py','verify','--bundle',d,'--public-key',pub,'--compiler-sha256',hashlib.sha256(C.read_bytes()).hexdigest(),'--module','Alpha','--routine','clean');check(name+' external verify',q[0]==0,q)
  if name=='record':
   m=d/'Alpha.purity';s=d/'Alpha.purity.sig';raw=m.read_bytes();sig=s.read_bytes()
   for desc,old,new in [('signature',b'(Detail) -> Detail',b'(Detail) -> integer'),('downgrade',b'IDIOM-PURITY-LEAF-3',b'IDIOM-PURITY-LEAF-2'),('policy',b'concrete-value-v3',b'scalar-v2')]:
    assert old in raw;m.write_bytes(raw.replace(old,new));assert run('openssl','pkeyutl','-sign','-rawin','-inkey',key,'-in',m,'-out',s)[0]==0
    target=d/'rejected';q=run(C,'build','--interface-only',f,'-o',target,trust=pub);check('re-signed wrong '+desc,q[0]==2 and 'E3-PURITY002' in q[2] and not target.exists(),q)
   m.write_bytes(raw);s.write_bytes(sig)
   iface=d/'Alpha.idiom-interface';b=iface.read_bytes();iface.write_bytes(b.replace(b'property code of type integer',b'property code of type boolean'));q=run(C,'build','--interface-only',f,'-o',d/'rejected',trust=pub);check('nominal layout tampering',q[0]!=0 and not (d/'rejected').exists(),q);iface.write_bytes(b)
 src.write_text(base+routine('list of integer','integer','show "effect"\n        give back length of data'));q=attest(w/'effectful','list of integer','integer');check('effectful aggregate source rejected',q[0]!=0 and not (w/'effectful').exists(),q)
 src.write_text(base+'    routine clean of type calculation generic over T taking value of type T giving back T implements\n        give back value\n');q=attest(w/'generic','integer','integer');check('exported unspecialized generic remains rejected',q[0]!=0 and not (w/'generic').exists(),q)
print(sum(x['passed'] for x in rows),'/',len(rows));raise SystemExit(not all(x['passed'] for x in rows))
