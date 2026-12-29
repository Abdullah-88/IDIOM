"""Check the positive/negative examples against each supplied compiler."""
import sys,subprocess,tempfile,os
from pathlib import Path
root=Path(__file__).resolve().parents[2]
os.environ.update(IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
# The historical language oracle classifies these two stale negative paths as positive.
promoted={"19_unsupported_contract_verify.idiom":"","36_type_parameter_deferred.idiom":"x\n"}
with tempfile.TemporaryDirectory() as tmp:
    c=Path(tmp)/'out.c'
    for compiler in sys.argv[1:]:
        bad=[]
        for kind,rc in [('positive',0),('negative',2)]:
            files=sorted((root/'examples'/kind).glob('*.idiom'))
            assert files
            for p in files:
                expected=0 if p.name in promoted else rc
                if p.name in promoted:assert subprocess.check_output([compiler,"run",p],timeout=30,text=True)==promoted[p.name]
                c.write_bytes(b'KEEP')
                z=subprocess.run([compiler,'emit',p,c],capture_output=True,timeout=30)
                if z.returncode!=expected or (c.read_bytes()==b'KEEP')!=(expected==2):bad.append((p.name,z.returncode,z.stderr[:80]))
            print(compiler,kind,"directory",len(files),flush=True)
        assert not bad,bad
