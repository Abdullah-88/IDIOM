import hashlib,json,shutil,subprocess,sys,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[2];chain=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]);digest=sys.argv[3];rows=[]
with tempfile.TemporaryDirectory() as d:
 tmp=Path(d);base=(chain/'SHA256SUMS').read_text()
 for line in base.splitlines():
  name=line.split('  ')[1];(tmp/name).hardlink_to(chain/name)
 def ck(name,manifest,hashvalue,ok):
  (tmp/'SHA256SUMS').write_text(manifest);p=subprocess.run([sys.executable,str(R/'tools/verify-bootstrap-chain.py'),str(tmp),str(R),'--compiler-sha256',hashvalue],capture_output=True,text=True);passed=(p.returncode==0)==ok;rows.append(dict(case=name,passed=passed,rc=p.returncode,stdout=p.stdout,stderr=p.stderr));print(name,passed,flush=True);assert passed
 ck('valid',base,digest,True);ck('missing',base.replace(next(x for x in base.splitlines(True) if 'generation4.c' in x),''),digest,False);ck('duplicate',base+base.splitlines(True)[0],digest,False);ck('wrong compiler digest',base,'0'*64,False)
 (tmp/'generation4.c').unlink();(tmp/'generation4.c').write_text('different C emission\n');bad=base.replace(next(x for x in base.splitlines() if 'generation4.c' in x),hashlib.sha256((tmp/'generation4.c').read_bytes()).hexdigest()+'  generation4.c');ck('self-consistent but different fourth emission',bad,digest,False)
 (tmp/'compiler3').unlink();(tmp/'compiler3').symlink_to(chain/'compiler3');ck('symlink artifact',base,digest,False)
out.write_text(json.dumps(rows,indent=2)+'\n')
