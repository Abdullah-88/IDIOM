#!/usr/bin/env python3
"""Verify exact tar/deb payload equality, full manifests and source/build pins.
An optional trusted outer manifest must be supplied out of band for authenticity.
No archive extraction or execution of packaged code is performed.
"""
import argparse,hashlib,io,json,re,subprocess,tarfile,tempfile,os
from pathlib import Path,PurePosixPath
LIMIT=256*1024*1024
DOC='share/doc/idiom-native/'
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(n):
 p=PurePosixPath(n)
 if not n or p.is_absolute() or str(p)!=n or any(x in ('','.','..') for x in n.split('/')) or '\\' in n or any(ord(c)<32 for c in n):raise ValueError('unsafe path: '+repr(n))
 return n
def read_manifest(b):
 result={}
 for line in b.decode('utf-8').splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  (.+)',line)
  if not m:raise ValueError('invalid manifest row')
  n=safe(m[2]);
  if n in result:raise ValueError('duplicate manifest path: '+n)
  result[n]=m[1]
 if not result:raise ValueError('empty manifest')
 return result
def payload(f,deb=False):
 files={};seen=set();total=0
 for m in f:
  n=m.name.removeprefix('./').rstrip('/')
  if n in ('','.','usr') and m.isdir():continue
  safe(n)
  if deb:
   if not n.startswith('usr/'):raise ValueError('unexpected deb path: '+n)
   n=n[4:]
  if n in seen or m.mode&0o7000 or not (m.isfile() or m.isdir()):raise ValueError('invalid or duplicate archive member: '+n)
  seen.add(n)
  if len(seen)>10000:raise ValueError('entry budget exceeded')
  if m.isdir():continue
  total+=m.size
  if total>LIMIT:raise ValueError('payload budget exceeded')
  b=f.extractfile(m).read();files[n]=(b,m.mode&0o777)
 for n in files:
  if any(str(p) in files for p in PurePosixPath(n).parents):raise ValueError('file/directory collision: '+n)
 manifest=read_manifest(files[DOC+'SHA256SUMS'][0]);actual={n:sha(v[0]) for n,v in files.items() if n!=DOC+'SHA256SUMS'}
 if actual!=manifest:raise ValueError('payload manifest coverage or digest mismatch')
 return files

def verify_signature(manifest_bytes,signature,keyring,fingerprint):
 # Never consult a user's default GPG keyring or trust database.
 # Fingerprint and keyring must come from an independent trusted channel.
 if not re.fullmatch(r'(?:[0-9A-Fa-f]{40}|[0-9A-Fa-f]{64})',fingerprint):
  raise ValueError('full signer fingerprint required')
 fingerprint=fingerprint.upper()
 with tempfile.TemporaryDirectory(prefix='idiom-signature-') as td:
  root=Path(td);os.chmod(root,0o700)
  (root/'manifest').write_bytes(manifest_bytes)
  (root/'signature').write_bytes(signature.read_bytes())
  (root/'trusted.gpg').write_bytes(keyring.read_bytes())
  p=subprocess.run(['gpgv','--homedir',str(root),'--keyring',str(root/'trusted.gpg'),'--status-fd','1',str(root/'signature'),str(root/'manifest')],capture_output=True,text=True,timeout=30)
  valid=[]
  for line in p.stdout.splitlines():
   fields=line.split()
   if fields[:2]==['[GNUPG:]','VALIDSIG']:
    # VALIDSIG's final field identifies the primary key for subkey signatures.
    if len(fields)<12:raise ValueError('missing signer identity')
    valid.append(fields[11].upper())
   if len(fields)>1 and fields[0]=='[GNUPG:]' and fields[1] in ('BADSIG','ERRSIG','EXPSIG','EXPKEYSIG','REVKEYSIG','KEYREVOKED','KEYEXPIRED','SIGEXPIRED','NO_PUBKEY'):
    raise ValueError('signature rejected: '+fields[1])
  if p.returncode or valid!=[fingerprint]:raise ValueError('signature or pinned signer mismatch')
 return fingerprint

def verify(tar,deb,source,outer=None,generated=None,signature=None,keyring=None,fingerprint=None,compiler_sha256=None,require_complete_pins=False):
 signer=None
 if any(x is not None for x in (signature,keyring,fingerprint)) and not all(x is not None for x in (outer,signature,keyring,fingerprint)):
  raise ValueError("signature requires outer manifest, detached signature, keyring and fingerprint")
 if outer is not None:
  manifest_bytes=outer.read_bytes()
  if signature is not None:signer=verify_signature(manifest_bytes,signature,keyring,fingerprint)
  expected=read_manifest(manifest_bytes)
  for p in (tar,deb):
   if expected.get(p.name)!=sha(p.read_bytes()):raise ValueError('outer artifact digest mismatch: '+p.name)
 with tarfile.open(tar,'r:gz') as f:a=payload(f)
 # Stream dpkg output with a bounded read; do not execute package scripts.
 p=subprocess.Popen(['dpkg-deb','--fsys-tarfile',str(deb)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 try:
  raw=p.stdout.read(LIMIT+1)
  if len(raw)>LIMIT:raise ValueError('deb archive budget exceeded')
  err=p.stderr.read();status=p.wait()
  if status:raise ValueError('dpkg-deb failed: '+err.decode('utf-8','replace')[:200])
 finally:
  if p.poll() is None:p.kill();p.wait()
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as f:b=payload(f,True)
 if a!=b:raise ValueError('tar/deb payload or mode mismatch')
 inputs=read_manifest(a[DOC+'INPUT-SHA256SUMS'][0]);root=source.resolve()
 required={p.relative_to(root).as_posix() for p in (root/'stdlib').glob('*.idiom') if p.is_file()}
 required.update('bootstrap/user_runtime/'+n for n in ('idiom_stage0_runtime.h','idiom_resource_abi.h','idiom_resource_abi_impl.h','idiom_shared_runtime.h','idiom_shared_runtime.c','idiom_blocking_int_channel.h','idiom_tcp_stream.h','idiom_socket_owner.h','idiom_network.h'))
 required.update(('editor/idiom.tmLanguage.json','tools/package-linux.sh'))
 if not required.issubset(inputs):raise ValueError('required source input missing: '+', '.join(sorted(required-inputs.keys())))
 for name,h in inputs.items():
  q=(root/name).resolve()
  if not q.is_relative_to(root) or not q.is_file() or sha(q.read_bytes())!=h:raise ValueError('source input mismatch: '+name)
 pins=json.loads(a[DOC+'SOURCE-PINS.json'][0]);verified=[];unavailable=[]
 if a[DOC+'SOURCE-PINS.json'][0]!=(root/'idiom/PINS.json').read_bytes():raise ValueError('source pin manifest mismatch')
 for name,h in pins.items():
  safe(name);q=(root/name).resolve()
  if not q.is_relative_to(root):raise ValueError('pin outside source')
  if not q.is_file():
   if generated is not None and name in ('r42_candidate_raw.c','r42_candidate_profile.c','r47_candidate_raw.c','r47_candidate_profile.c','r49_raw.c','r49_profile.c','r50_raw.c','r50_profile.c','r52_raw.c','r52_profile.c','r53_raw.c','r53_profile.c','r54_raw.c','r54_profile.c','r55_raw.c','r55_profile.c','r56_native_raw.c','r56_native_profile.c','r57_raw.c','r57_profile.c','r58_channel_raw.c','r58_channel_profile.c','generation1.c','profile1.c','capacity_transition.c','capacity_transition_profile.c'):
    q=(generated/name).resolve()
    if not q.is_relative_to(generated.resolve()) or not q.is_file():raise ValueError('generated evidence missing: '+name)
   else:unavailable.append(name);continue
  if sha(q.read_bytes())!=h:raise ValueError('source pin mismatch: '+name)
  verified.append(name)
 if require_complete_pins and unavailable:raise ValueError('unavailable source pins: '+', '.join(unavailable))
 compiler=sha(a['bin/idiom'][0]);metadata=a[DOC+'BUILD-METADATA.txt'][0].decode().splitlines()
 for label,digest in [('executable-sha256: ',compiler),('core-source-sha256: ',sha((root/'idiom/compiler.idiom').read_bytes()))]:
  if [line for line in metadata if line.startswith(label)]!=[label+digest]:raise ValueError('compiler build metadata mismatch: '+label)
 if compiler_sha256 is not None and (not re.fullmatch(r'[0-9a-f]{64}',compiler_sha256) or compiler!=compiler_sha256):raise ValueError('independently supplied compiler digest mismatch')
 # Independently bind copied tooling, editor grammar, examples and docs
 # to actual source inputs, not just a self-consistent payload manifest.
 mapped={}
 for name,h in inputs.items():
  target=None
  if name=='tools/resource-link.py':target='bin/idiom-resource-link'
  elif name.startswith('stdlib/'):target='share/idiom/stdlib/'+Path(name).name
  elif name.startswith('bootstrap/user_runtime/'):target='share/idiom/runtime/'+Path(name).name
  elif name.startswith('idiom/') and name.endswith('.py'):target='share/idiom/editor-python/idiom/'+Path(name).name
  elif name=='editor/idiom.tmLanguage.json':target='share/idiom/idiom.tmLanguage.json'
  elif name.startswith('examples/r44/'):target=DOC+'examples/'+Path(name).name
  elif name.startswith('examples/'):target=DOC+name
  elif name.startswith('docs/'):
   candidate=DOC+Path(name).name
   if candidate in a:target=candidate
   elif name in ('docs/R53_IMPLEMENTATION.md','docs/R54_IMPLEMENTATION.md','docs/R55_IMPLEMENTATION.md','docs/R56_IMPLEMENTATION.md','docs/R57_IMPLEMENTATION.md','docs/R58_IMPLEMENTATION.md','docs/R61_IMPLEMENTATION.md'):target=DOC+'README.md'
   elif name=='docs/R52_IMPLEMENTATION.md' and 'docs/R53_IMPLEMENTATION.md' not in inputs and 'docs/R54_IMPLEMENTATION.md' not in inputs and 'docs/R55_IMPLEMENTATION.md' not in inputs:target=DOC+'README.md'
   elif name=='docs/R51_IMPLEMENTATION.md' and not any(x in inputs for x in ('docs/R52_IMPLEMENTATION.md','docs/R53_IMPLEMENTATION.md','docs/R54_IMPLEMENTATION.md','docs/R55_IMPLEMENTATION.md','docs/R56_IMPLEMENTATION.md','docs/R57_IMPLEMENTATION.md','docs/R58_IMPLEMENTATION.md','docs/R61_IMPLEMENTATION.md')):target=DOC+'README.md'
   elif name=='docs/R50_IMPLEMENTATION.md' and not any(x in inputs for x in ('docs/R51_IMPLEMENTATION.md','docs/R52_IMPLEMENTATION.md','docs/R53_IMPLEMENTATION.md','docs/R54_IMPLEMENTATION.md','docs/R55_IMPLEMENTATION.md','docs/R56_IMPLEMENTATION.md','docs/R57_IMPLEMENTATION.md','docs/R58_IMPLEMENTATION.md','docs/R61_IMPLEMENTATION.md')):target=DOC+'README.md'
   elif name=='docs/R49_IMPLEMENTATION.md' and not any(x in inputs for x in ('docs/R50_IMPLEMENTATION.md','docs/R51_IMPLEMENTATION.md','docs/R52_IMPLEMENTATION.md','docs/R53_IMPLEMENTATION.md','docs/R54_IMPLEMENTATION.md','docs/R55_IMPLEMENTATION.md','docs/R56_IMPLEMENTATION.md','docs/R57_IMPLEMENTATION.md','docs/R58_IMPLEMENTATION.md','docs/R61_IMPLEMENTATION.md')):target=DOC+'README.md'
   elif name=='docs/R48_IMPLEMENTATION.md' and not any(x in inputs for x in ('docs/R49_IMPLEMENTATION.md','docs/R50_IMPLEMENTATION.md','docs/R51_IMPLEMENTATION.md','docs/R52_IMPLEMENTATION.md','docs/R53_IMPLEMENTATION.md','docs/R54_IMPLEMENTATION.md','docs/R55_IMPLEMENTATION.md','docs/R56_IMPLEMENTATION.md','docs/R57_IMPLEMENTATION.md','docs/R58_IMPLEMENTATION.md','docs/R61_IMPLEMENTATION.md')):target=DOC+'README.md'
  elif name.startswith('tools/') and DOC+Path(name).name in a:target=DOC+Path(name).name
  if target:
   if target not in a or sha(a[target][0])!=h:raise ValueError('installed/source mismatch: '+name)
   mapped[target]=name
 # Generated launchers must equal the reviewed literal heredocs in the
 # independently hashed packaging source, not just their own manifests.
 packager=(root/'tools/package-linux.sh').read_text()
 for launcher in ('idiom-lsp','idiom-interface-diff','idiom-interface-invalidation','idiom-json-derive'):
  pattern=r'^cat > "\$payload/bin/'+re.escape(launcher)+r'" <<\'([A-Z]+)\'\n(.*?)^\1$'
  matches=re.findall(pattern,packager,flags=re.M|re.S)
  target='bin/'+launcher
  if len(matches)!=1 or target not in a or a[target][0]!=matches[0][1].encode():raise ValueError('generated launcher/source mismatch: '+launcher)
 # All package files follow the packager's explicit modes; two mutually
 # modified archives must not authorize a non-executable compiler or script.
 for name,(_,mode) in a.items():
  want=0o755 if name.startswith('bin/') or (name.startswith(DOC) and name.endswith('.py')) else 0o644
  if mode!=want:raise ValueError('unexpected installed mode: '+name)
 # Reject copied Python and example files missing from source provenance.
 for name in a:
  if (name.startswith(('share/idiom/editor-python/idiom/','share/idiom/stdlib/','share/idiom/runtime/')) or name.startswith(DOC+'examples/')) and name not in mapped:
   raise ValueError('installed input not mapped: '+name)
 return {'integrity':'pass','payload_files':len(a),'source_inputs':len(inputs),'verified_installed_source_mappings':len(mapped),'verified_source_pins':len(verified),'unavailable_pins':unavailable,'compiler_sha256':compiler,'tar_sha256':sha(tar.read_bytes()),'deb_sha256':sha(deb.read_bytes()),'external_manifest_matched':outer is not None,'independent_compiler_digest_matched':compiler_sha256 is not None,'complete_pins_required':require_complete_pins,'authenticity':'signature verified against caller-pinned key; release authorization not established' if signer else 'not established; unsigned development preview','verified_signer':signer}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('tar',type=Path);p.add_argument('deb',type=Path);p.add_argument('source',type=Path);p.add_argument('--outer-manifest',type=Path);p.add_argument('--generated-evidence',type=Path);p.add_argument('--signature',type=Path);p.add_argument('--keyring',type=Path);p.add_argument('--fingerprint');p.add_argument('--compiler-sha256');p.add_argument('--require-complete-pins',action='store_true');a=p.parse_args()
 try:print(json.dumps(verify(a.tar,a.deb,a.source,a.outer_manifest,a.generated_evidence,a.signature,a.keyring,a.fingerprint,a.compiler_sha256,a.require_complete_pins),indent=2,sort_keys=True))
 except (ValueError,OSError,KeyError,tarfile.TarError,subprocess.TimeoutExpired) as e:raise SystemExit('verification failed: '+str(e))
