#!/usr/bin/env python3
"""No test private keys are retained; native consumer remains fenced."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2];compiler=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);tool=root/'tools/purity-attest.py'; rows=[]
def run(*args):
 q=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=90,env={**os.environ,"IDIOM_RUNTIME_DIR":str(root/"bootstrap/user_runtime"),"IDIOM_STDLIB_DIR":str(root/"stdlib")});return [q.returncode,q.stdout,q.stderr]
def check(name,ok,detail):
 rows.append({'case':name,'pass':bool(ok),'observed':detail});print(name,ok,flush=True)
with tempfile.TemporaryDirectory() as td:
 w=Path(td);key=w/'key.pem';pub=w/'pub.pem';wrong=w/'wrong.pem';wrongpub=w/'wrongpub.pem'
 for priv,public in [(key,pub),(wrong,wrongpub)]:
  assert run('openssl','genpkey','-algorithm','ED25519','-out',priv)[0]==0
  assert run('openssl','pkey','-in',priv,'-pubout','-out',public)[0]==0
 source=w/'Alpha.idiom';source.write_text('''module Alpha contains
    export clean
    export noisy
    routine clean of type calculation taking n of type integer giving back integer implements
        give back n plus 2
    routine noisy of type calculation taking n of type integer giving back integer implements
        show n
        give back n
''')
 def attest(name,d):return run(sys.executable,tool,'attest','--compiler',compiler,'--source',source,'--module','Alpha','--routine',name,'--key',key,'--output',d)
 b=w/'bundle';q=attest('clean',b);check('source-backed clean export signed',q[0]==0,q)
 bad=w/'bad';q=attest('noisy',bad);check('effectful export rejected without bundle',q[0]!=0 and not bad.exists(),q)
 if b.exists():
  h=hashlib.sha256(compiler.read_bytes()).hexdigest()
  def verify(k=pub,hash_=h,r='clean'):return run(sys.executable,tool,'verify','--bundle',b,'--public-key',k,'--compiler-sha256',hash_,'--module','Alpha','--routine',r)
  q=verify();check('trusted signature and artifact hashes',q[0]==0,q)
  q=verify(wrongpub);check('untrusted key rejected',q[0]!=0,q)
  q=verify(hash_='0'*64);check('wrong compiler hash rejected',q[0]!=0,q)
  q=verify(r='noisy');check('wrong routine rejected',q[0]!=0,q)
  f=b/'Alpha.o';raw=f.read_bytes();f.write_bytes(raw+b'bad');q=verify();check('object tamper rejected',q[0]!=0,q);f.write_bytes(raw)
  f=b/'purity.json';raw=f.read_bytes();f.write_bytes(raw+b' ');q=verify();check('manifest tamper rejected',q[0]!=0,q);f.write_bytes(raw)
  (b/'main.idiom').write_text('module Main contains\n    import clean from Alpha\n    routine main of type action implements\n        show interpolate "{clean taking 1}"\n')
  q=run(compiler,'run','--interface-only',b/'main.idiom');check('native consumer still rejects even signed sidecar',q[0]==2 and 'S0-P004' in q[2],q)
out.write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(x['pass'] for x in rows))
