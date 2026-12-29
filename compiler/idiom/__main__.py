"""Native IDIOM toolchain: three rebuilt self-host generations, executable user builds."""
from __future__ import annotations
import argparse, hashlib, json, os, pathlib, re, resource, stat, subprocess, sys, tempfile, time
ROOT=pathlib.Path(__file__).resolve().parents[1]; HERE=ROOT/'idiom'; BS=ROOT/'bootstrap'
PROFILE=BS/'compiler_profile.patch'; LOCK=HERE/'PINS.json'
FLAGS=['-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread']
PLATFORM_PINS=('bootstrap/r61.h','bootstrap/r61_link.h','bootstrap/user_runtime/idiom_socket_owner.h','bootstrap/user_runtime/idiom_network.h','bootstrap/user_runtime/idiom_blocking_int_channel.h','bootstrap/user_runtime/idiom_tcp_stream.h','bootstrap/capacity-transition.idiom','idiom/source-parts/SHA256SUMS','bootstrap/adapter.c','bootstrap/modules.h','bootstrap/separate.h','bootstrap/developer.h','bootstrap/effects.h','bootstrap/unit_cache.h','bootstrap/object_cache.h','bootstrap/separate_runtime_pins.h','bootstrap/user_runtime/idiom_shared_runtime.h','bootstrap/user_runtime/idiom_shared_runtime.c','bootstrap/project.h','bootstrap/incremental.h','bootstrap/project_incremental.h','bootstrap/compiler_profile.patch','bootstrap/compiler_runtime/idiom_stage0_runtime.h','bootstrap/user_runtime/idiom_stage0_runtime.h','bootstrap/user_runtime/idiom_resource_abi.h','bootstrap/user_runtime/idiom_resource_abi_impl.h')
DIAG=re.compile(rb'IDIOM-S1\|[A-Z0-9-]+\|[0-9]+\|[0-9]+\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def expect(p,h):
    if not p.is_file() or sha(p)!=h:raise RuntimeError('digest mismatch: '+str(p))
def pins():
    lock=json.loads(LOCK.read_text())
    for f in ('bootstrap/seed','idiom/compiler.idiom',*PLATFORM_PINS):expect(ROOT/f,lock[f])
    return lock
def cap():
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,)*2);resource.setrlimit(resource.RLIMIT_STACK,(8*1024**2,)*2);resource.setrlimit(resource.RLIMIT_FSIZE,(64*1024**2,)*2);resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_CPU,(180,181))
def run(cmd,cwd,stdin=None):
    return subprocess.run(list(map(str,cmd)),cwd=cwd,input=stdin,capture_output=True,timeout=190,preexec_fn=cap)
def checked(cmd,cwd,log,label,stdin=None):
    start=time.monotonic();p=run(cmd,cwd,stdin);log[label]={'command':list(map(str,cmd)),'exit':p.returncode,'seconds':time.monotonic()-start,'stdout':p.stdout.decode('utf8','replace'),'stderr':p.stderr.decode('utf8','replace')}
    if p.returncode or p.stdout or p.stderr:raise RuntimeError(f'{label}: {log[label]}')
    print(f'{label}: {log[label]["seconds"]:.2f}s',file=sys.stderr,flush=True)
def build(dest):
    lock=pins();dest=pathlib.Path(dest).absolute();log={};generations=[]
    if dest.exists() or dest.is_symlink():raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(prefix='.idiom-build-',dir=dest.parent) as td:
        w=pathlib.Path(td);producer=BS/'seed'
        optflag=os.environ.get('IDIOM_BOOTSTRAP_OPT','-O2')
        if optflag not in ('-O0','-O2'):raise ValueError('unsupported bootstrap optimization')
        checked([ROOT/'tools/assemble-native-source.sh','--check'],w,log,'source_parts')
        assembled=subprocess.check_output([ROOT/'tools/assemble-native-source.sh']);source=w/'compiler.idiom';source.write_bytes(assembled);expect(source,lock['idiom/compiler.idiom'])
        traw=w/'capacity_transition.c';tprofile=w/'capacity_transition_profile.c';tbin=w/'capacity_transition';tself=w/'capacity_transition_self.c'
        checked([producer,BS/'capacity-transition.idiom',traw],w,log,'capacity_transition_emit');expect(traw,lock['capacity_transition.c'])
        checked(['patch','--batch','--fuzz=0','--silent','-o',tprofile,traw],w,log,'capacity_transition_profile',PROFILE.read_bytes());expect(tprofile,lock['capacity_transition_profile.c'])
        checked(['gcc',*FLAGS,'-DIDIOM_CAPACITY_ONLY',optflag,'-I',BS/'compiler_runtime',f'-DIDIOM_BOOTSTRAP_C="{tprofile}"',BS/'adapter.c','-o',tbin],w,log,'capacity_transition_build')
        checked([tbin,BS/'capacity-transition.idiom',tself],w,log,'capacity_transition_self');expect(tself,lock['capacity_transition.c'])
        transition={'producer_sha256':sha(producer),'source_sha256':lock['bootstrap/capacity-transition.idiom'],'c_sha256':sha(traw),'profile_sha256':sha(tprofile),'compiler_sha256':sha(tbin),'self_sha256':sha(tself)}
        producer=tbin
        for n in range(1,4):
            raw=w/f'generation{n}.c';opt=w/f'profile{n}.c';exe=w/f'compiler{n}'
            checked([producer,source,raw],w,log,f'generation{n}');expect(raw,lock['generation1.c'])
            checked(['patch','--batch','--fuzz=0','--silent','-o',opt,raw],w,log,f'profile{n}',PROFILE.read_bytes());expect(opt,lock['profile1.c'])
            checked(['gcc',*FLAGS,optflag,'-I',BS/'compiler_runtime',f'-DIDIOM_BOOTSTRAP_C="{opt}"',BS/'adapter.c','-o',exe],w,log,f'build{n}')
            generations.append({'n':n,'producer_sha256':sha(producer),'c_sha256':sha(raw),'profile_sha256':sha(opt),'compiler_sha256':sha(exe),'c_bytes':raw.stat().st_size});producer=exe
        checked(['clang',*FLAGS,'-O0','-I',BS/'compiler_runtime',f'-DIDIOM_BOOTSTRAP_C="{w/"profile3.c"}"',BS/'adapter.c','-o',w/'idiom-clang'],w,log,'clang_final')
        # Verify the final resulting compiler can itself re-emit, beyond three requested cycles.
        checked([producer,source,w/'generation4.c'],w,log,'final_self_check');expect(w/'generation4.c',lock['generation1.c'])
        if any((w/f'generation{n}.c').read_bytes()!=(w/'generation1.c').read_bytes() for n in (2,3,4)):raise RuntimeError('fixed point mismatch')
        os.link(producer,w/'idiom');receipt={'schema':3,'profile':'IDIOM-NATIVE','source_sha256':lock['idiom/compiler.idiom'],'seed_sha256':lock['bootstrap/seed'],'capacity_transition':transition,'bootstrap_optimization':optflag,'fixed_point':True,'platform_sha256':{f:lock[f] for f in PLATFORM_PINS},'generations':generations,'final_check_sha256':sha(w/'generation4.c'),'binaries':{name:sha(w/name) for name in ('idiom','idiom-clang')},'toolchains':{cc:subprocess.check_output([cc,'--version'],text=True).splitlines()[0] for cc in ('gcc','clang')},'steps':log}
        (w/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        if dest.exists() or dest.is_symlink():raise FileExistsError(dest)
        os.rename(w,dest)
    return receipt
def select(build_dir,cc='gcc'):
    lock=pins();d=pathlib.Path(build_dir).resolve();r=json.loads((d/'receipt.json').read_text())
    if r.get('platform_sha256')!={f:lock[f] for f in PLATFORM_PINS}:raise RuntimeError('wrong or stale platform receipt')
    if r.get('schema')!=3 or r.get('profile')!='IDIOM-NATIVE' or r.get('fixed_point') is not True or r.get('source_sha256')!=lock['idiom/compiler.idiom'] or r.get('seed_sha256')!=lock['bootstrap/seed'] or r.get('final_check_sha256')!=lock['generation1.c'] or len(r.get('generations',[]))!=3:raise RuntimeError('wrong or stale build receipt')
    transition=r.get('capacity_transition',{})
    for key,pin in [('producer_sha256','bootstrap/seed'),('source_sha256','bootstrap/capacity-transition.idiom'),('c_sha256','capacity_transition.c'),('profile_sha256','capacity_transition_profile.c'),('self_sha256','capacity_transition.c')]:
        if transition.get(key)!=lock[pin]:raise RuntimeError('broken capacity transition chain')
    for file,pin in [('capacity_transition.c','capacity_transition.c'),('capacity_transition_profile.c','capacity_transition_profile.c'),('capacity_transition_self.c','capacity_transition.c'),('compiler.idiom','idiom/compiler.idiom')]:expect(d/file,lock[pin])
    expect(d/'capacity_transition',transition['compiler_sha256'])
    for n,g in enumerate(r['generations'],1):
        if g['n']!=n or g['c_sha256']!=lock['generation1.c'] or g['profile_sha256']!=lock['profile1.c'] or g['producer_sha256']!=(transition['compiler_sha256'] if n==1 else r['generations'][n-2]['compiler_sha256']):raise RuntimeError('broken generation chain')
        expect(d/f'generation{n}.c',lock['generation1.c']);expect(d/f'profile{n}.c',lock['profile1.c']);expect(d/f'compiler{n}',g['compiler_sha256'])
    expect(d/'generation4.c',lock['generation1.c'])
    if r['binaries']['idiom']!=r['generations'][-1]['compiler_sha256']:raise RuntimeError('wrong final compiler')
    for name in ('idiom','idiom-clang'):expect(d/name,r['binaries'][name])
    return d/({'gcc':'idiom','clang':'idiom-clang'}[cc]),r
def compile_unit(src,dest,build_dir,objects=True,cc='gcc',link=True):
    exe,r=select(build_dir,cc);src=pathlib.Path(src).resolve();dest=pathlib.Path(dest).absolute()
    if dest.exists() or dest.is_symlink():raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(prefix='.idiom-compile-',dir=dest.parent) as td:
        w=pathlib.Path(td);inp=w/'input.idiom';out=w/'program.c'
        with os.fdopen(os.open(src,os.O_RDONLY|os.O_NONBLOCK|os.O_CLOEXEC),'rb') as f:
            if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise RuntimeError('input must be a regular file')
            raw=f.read(4194305)
        if re.search(rb'(?m)^    import(?:[ \t]|$)',raw):raise RuntimeError('multi-file projects require the native idiom build/check/run CLI; this is a single-file test receipt helper')
        inp.write_bytes(raw);p=run([exe,inp,out],w)
        receipt={'schema':3,'profile':'IDIOM-NATIVE','generated_program_executed':False,'compiler_sha256':sha(exe),'compiler_source_sha256':r['source_sha256'],'input_sha256':sha(inp),'input_hash_scope':'first-4194305-bytes' if len(raw)>4194304 else 'whole-file','user_runtime_sha256':pins()['bootstrap/user_runtime/idiom_stage0_runtime.h'],'compiler_exit':p.returncode,'stdout':p.stdout.decode('utf8','replace'),'stderr':p.stderr.decode('utf8','replace'),'objects':{},'executables':{}}
        if p.returncode==2 and not p.stdout and DIAG.fullmatch(p.stderr) and not out.exists():receipt['status']='rejected';return receipt
        if p.returncode or p.stdout or p.stderr or not out.is_file():raise RuntimeError(f'compiler protocol failure: {p.returncode} {p.stderr!r}')
        data=out.read_bytes();data.decode('utf8',errors='strict')
        if len(data)>33554432 or not data.endswith(b'\n') or data.endswith(b'\n\n') or b'\r' in data:raise RuntimeError('invalid C99 output framing')
        receipt['c_sha256']=sha(out)
        if objects:
            for tool in ('gcc','clang'):
                obj=w/(tool+'.o');q=run([tool,*FLAGS,'-O0','-I',BS/'user_runtime','-c',out,'-o',obj],w)
                if q.returncode or q.stdout or q.stderr or not obj.is_file():raise RuntimeError(f'{tool} object build failed: {q.returncode} {q.stderr!r}')
                receipt['objects'][tool]=sha(obj)
                if link:
                    binary=w/('program' if tool=='gcc' else 'program-clang');q=run([tool,'-pthread',str(obj),'-o',binary],w)
                    if q.returncode or q.stdout or q.stderr or not binary.is_file():raise RuntimeError(f'{tool} link failed: {q.returncode} {q.stderr!r}')
                    receipt['executables'][binary.name]=sha(binary)
        receipt['status']='compiled';(w/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        if dest.exists() or dest.is_symlink():raise FileExistsError(dest)
        os.rename(w,dest)
    return receipt
def main():
    p=argparse.ArgumentParser(prog='idiom',description=__doc__);s=p.add_subparsers(dest='command',required=True);b=s.add_parser('build');b.add_argument('destination',type=pathlib.Path);c=s.add_parser('compile');c.add_argument('source',type=pathlib.Path);c.add_argument('destination',type=pathlib.Path);c.add_argument('--build',type=pathlib.Path,default=ROOT/'build/native');c.add_argument('--emit-only',action='store_true');c.add_argument('--objects-only',action='store_true');c.add_argument('--compiler',choices=['gcc','clang'],default='gcc');a=p.parse_args()
    try:r=build(a.destination) if a.command=='build' else compile_unit(a.source,a.destination,a.build,not a.emit_only,a.compiler,not a.objects_only)
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.TimeoutExpired) as e:print(str(e),file=sys.stderr);return 3
    print(json.dumps(r,sort_keys=True));return 2 if r.get('status')=='rejected' else 0
if __name__=='__main__':raise SystemExit(main())
