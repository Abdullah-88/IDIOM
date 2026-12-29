"""Grow the real compiler with an extra ordinary routine, not comment padding."""
from pathlib import Path
import sys, subprocess, json, hashlib, time
root=Path(__file__).resolve().parents[2]; work=Path(sys.argv[1]);work.mkdir()
source=root/'idiom/compiler.idiom';extra=b'''    routine capacity_growth_probe of type calculation taking n of type integer giving back integer implements
        create mutable result of type integer set to n
        create mutable counter of type integer set to 0
        while counter less than 4 loop
            set result to result plus counter
            set counter to counter plus 1
        give back result
'''
# Make the extension cross the old byte limit with actual language tokens.
extra=extra.replace(b'        give back result\n',b'        create delta of type integer set to 8\n        give back result plus delta\n')
grown=work/'grown.idiom';grown.write_bytes(source.read_bytes()+extra);assert grown.stat().st_size>1048576
parent=root/'build/r3_verified/idiom';candidate=root/'build/native/idiom';raw=work/'grown.c';profile=work/'grown-profile.c';exe=work/'grown-compiler';rows=[]
def call(name,args,expect=0):
 t=time.monotonic();q=subprocess.run([str(x) for x in args],capture_output=True,timeout=190);r={'case':name,'exit':q.returncode,'stderr':q.stderr.decode(errors='replace'),'seconds':time.monotonic()-t,'passed':q.returncode==expect and not q.stdout and (not q.stderr if expect==0 else q.stderr==b'IDIOM-S1|S1-LIM001|0|0\n')};rows.append(r);print(r,flush=True);assert r['passed']
call('R3 rejects grown source',[parent,grown,raw],2);assert not raw.exists()
call('capacity compiler emits grown source',[candidate,grown,raw]);assert b'idiom_r_capacity_growth_probe' in raw.read_bytes()
call('existing profile applies without fuzz',['patch','--batch','--fuzz=0','--silent','-o',profile,raw,'-i',root/'bootstrap/compiler_profile.patch'])
call('strict Clang native compiler build',['clang','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O0','-I',root/'bootstrap/compiler_runtime',f'-DIDIOM_BOOTSTRAP_C="{profile.resolve()}"',root/'bootstrap/adapter.c','-o',exe])
hello=root/'examples/positive/01_hello.idiom';a=work/'hello-grown.c';b=work/'hello-native.c';call('grown compiler emits hello',[exe,hello,a]);call('candidate emits hello',[candidate,hello,b]);assert a.read_bytes()==b.read_bytes()
(work/'result.json').write_text(json.dumps({'source_bytes':grown.stat().st_size,'extra_bytes':len(extra),'c_bytes':raw.stat().st_size,'cases':rows,'hello_equal':True},indent=2)+'\n')
