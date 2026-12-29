#!/usr/bin/env python3
"""R28 native trusted purity contract regression, no private keys retained."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2]; C=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); O.mkdir(parents=True,exist_ok=True)
E={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')}; E.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'),IDIOM_CC='/usr/bin/gcc')
rows=[]
def run(*args,trust=None):
 env=dict(E)
 if trust is not None:env['IDIOM_PURITY_PUBLIC_KEY']=str(trust)
 q=subprocess.run(list(map(str,args)),env=env,capture_output=True,text=True,timeout=120);return [q.returncode,q.stdout,q.stderr]
def check(name,ok,actual):
 rows.append(dict(case=name,passed=bool(ok),actual=actual));(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');print(name,'PASS' if ok else 'FAIL',flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);key=w/'key';pub=w/'pub';other=w/'other';otherpub=w/'otherpub'
 for k,p in [(key,pub),(other,otherpub)]:
  assert run('openssl','genpkey','-algorithm','ED25519','-out',k)[0]==0
  assert run('openssl','pkey','-in',k,'-pubout','-out',p)[0]==0
 source=w/'Alpha.idiom';source.write_text('''module Alpha contains
    export clean
    export noisy
    routine clean of type calculation taking n of type integer giving back integer implements
        give back n plus 2
    routine noisy of type calculation taking n of type integer giving back integer implements
        show "side effect"
        give back n
''')
 def attest(name,d):return run(sys.executable,R/'tools/purity-attest.py','attest','--compiler',C,'--source',source,'--module','Alpha','--routine',name,'--key',key,'--output',d)
 bundle=w/'bundle';q=attest('clean',bundle);check('source-backed native contract',q[0]==0,q)
 q=attest('noisy',w/'bad');check('effectful export cannot be attested',q[0]!=0 and not (w/'bad').exists(),q)
 if not bundle.exists():raise SystemExit(1)
 h='module Probe contains\n    import clean from Alpha as A\n    import noisy from Alpha as A\n'; m='    routine main of type action implements\n'; f=bundle/'main.idiom'
 def program(body,extra=''):f.write_text(h+extra+m+body)
 def execute(trust=None):return run(C,'run','--interface-only',f,trust=trust)
 def reject(name,trust=None,code='S0-P004'):
  target=bundle/'rejected';q=run(C,'build','--interface-only',f,'-o',target,trust=trust);check(name,q[0]==2 and q[1]=='' and (q[2]==f'IDIOM-S1|{code}|0|0\n' if code.startswith('E3-PURITY') else code in q[2]) and not target.exists(),q)
 program('        show interpolate "{clean from A taking 40}"\n')
 reject('no opt-in key rejects even signed sidecar')
 q=execute(pub);check('native direct signed call executes real object',q[0]==0 and q[1]=='42\n',q)
 q=run(C,'run','--interface-only','--ownership-required',f,trust=pub);check('explicit strict interface admission',q[0]==0 and q[1]=='42\n',q)
 exe=bundle/'built';q=run(C,'build','--interface-only',f,'-o',exe,trust=pub);check('native signed build published',q[0]==0 and exe.is_file(),q)
 if exe.exists():q=run(exe);check('published executable',q==[0,'42\n',''],q)
 program('        show interpolate "{wrap taking 40}"\n','    routine wrap of type calculation taking n of type integer giving back integer implements\n        give back clean from A taking n\n')
 q=execute(pub);check('transitive trusted call',q[0]==0 and q[1]=='42\n',q)
 program('        show interpolate "{noisy from A taking 4}"\n');reject('uncertified sibling remains opaque',pub)
 program('        show interpolate "{wrap taking 4}"\n','    routine wrap of type calculation taking n of type integer giving back integer implements\n        give back noisy from A taking n\n');reject('transitive uncertified sibling remains opaque',pub)
 program('        show noisy from A taking 4\n');q=execute(pub);check('ordinary sibling call unchanged',q[0]==0 and q[1]=='side effect\n4\n',q)
 program('        show interpolate "{clean from A taking 40}"\n');reject('wrong signer',otherpub,'E3-PURITY002');reject('missing trust key',w/'missing','E3-PURITY001')
 for name in ['Alpha.purity','Alpha.purity.sig','Alpha.o','Alpha.receipt','Alpha.purity-source.idiom']:
  p=bundle/name;data=p.read_bytes();p.write_bytes(data+b'x');reject('tamper '+name,pub,'E3-PURITY002');p.write_bytes(data)
 iface=bundle/'Alpha.idiom-interface';data=iface.read_bytes();iface.write_bytes(data.replace(b'give back 0',b'give back 1',1));reject('interface bytes changed',pub,'E3-PURITY002');iface.write_bytes(data)
 for name in ['Alpha.purity','Alpha.purity.sig','Alpha.o']:
  p=bundle/name;old=p.with_suffix(p.suffix+'.saved');p.rename(old);p.symlink_to(old);reject('symlink '+name,pub,'E3-PURITY002');p.unlink();old.rename(p)
 invalid=w/'invalid';invalid.write_text('not a key');reject('malformed trust key',invalid,'E3-PURITY001')
 # Even a correctly re-signed manifest for a different compiler, routine or
 # object binding must be rejected; signer cannot alter these fields by typo.
 manifest=bundle/'Alpha.purity';sig=bundle/'Alpha.purity.sig';original=manifest.read_bytes();original_sig=sig.read_bytes()
 for name,old,new in [('compiler',hashlib.sha256(C.read_bytes()).hexdigest(),'0'*64),('routine','routine clean','routine nonexistent'),('signature','integer -> integer','integer -> boolean'),('module','module Alpha','module Other')]:
  manifest.write_bytes(original.replace(old.encode(),new.encode()));assert run('openssl','pkeyutl','-sign','-rawin','-inkey',key,'-in',manifest,'-out',sig)[0]==0
  reject('valid signature wrong '+name,pub,'E3-PURITY002')
 manifest.write_bytes(original);sig.write_bytes(original_sig)
 sig.unlink();reject('incomplete sidecar',pub,'E3-PURITY002');sig.write_bytes(original_sig)
 # Missing both sidecars does not break ordinary binary usage, but cannot grant purity.
 manifest.unlink();sig.unlink();reject('no sidecar with key remains opaque',pub)
 program('        show clean from A taking 40\n');q=execute(pub);check('unsigned ordinary calls preserved',q[0]==0 and q[1]=='42\n',q)
print(sum(x['passed'] for x in rows),'/',len(rows));raise SystemExit(not all(x['passed'] for x in rows))
