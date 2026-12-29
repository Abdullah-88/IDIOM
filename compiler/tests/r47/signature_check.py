#!/usr/bin/env python3
"""Ephemeral test key only. Never publish private keys or imply release authorization."""
import importlib.util,json,subprocess,tempfile,sys,os
from pathlib import Path
R=Path(__file__).resolve().parents[2];spec=importlib.util.spec_from_file_location('release',R/'tools/verify-linux-release.py');v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
rows=[]
with tempfile.TemporaryDirectory() as td:
 t=Path(td);os.chmod(t,0o700)
 def g(*args):return subprocess.check_output(['gpg','--homedir',str(t),'--batch','--pinentry-mode','loopback','--passphrase','',*args],stderr=subprocess.DEVNULL)
 g('--quick-gen-key','IDIOM ephemeral verification fixture','ed25519','sign','1d')
 fpr=next(x.split(':')[9] for x in g('--with-colons','--list-keys').decode().splitlines() if x.startswith('fpr:'))
 key=t/'export.gpg';key.write_bytes(g('--export',fpr));m=t/'manifest';m.write_bytes(b'example manifest\n');sig=t/'sig';g('--local-user',fpr,'--detach-sign','--output',str(sig),str(m))
 for name,body,signature,ring,fp,accept in [('valid',m.read_bytes(),sig,key,fpr,True),('changed manifest',b'changed\n',sig,key,fpr,False),('wrong fingerprint',m.read_bytes(),sig,key,'0'*40,False),('short fingerprint',m.read_bytes(),sig,key,fpr[-16:],False)]:
  try:ok=v.verify_signature(body,signature,ring,fp)==fp;passed=ok==accept
  except ValueError:passed=not accept
  rows.append({'case':name,'passed':passed});print(name,passed)
 bad=t/'bad';bad.write_bytes(sig.read_bytes()[:10]);empty=t/'empty';empty.write_bytes(b'')
 for name,signature,ring in [('truncated signature',bad,key),('empty keyring',sig,empty)]:
  try:v.verify_signature(m.read_bytes(),signature,ring,fpr);passed=False
  except ValueError:passed=True
  rows.append({'case':name,'passed':passed});print(name,passed)
Path(sys.argv[1]).write_text(json.dumps(rows,indent=2)+'\n');assert all(x['passed'] for x in rows)
