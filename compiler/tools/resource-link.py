#!/usr/bin/env python3
"""Build and link trusted, independently compiled Linux FileResource providers.

Each package exports one named calculation. Declarations for direct imports
are synthesized from pinned signatures for native checking and stripped before
object generation. Transitive providers are never supplied to the front end.
"""
import argparse, hashlib, json, re, subprocess, tempfile, shutil, os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RT=ROOT/'bootstrap/user_runtime'
if not RT.is_dir():RT=ROOT/'share/idiom/runtime'
NAME=r'[A-Za-z][A-Za-z0-9_]{0,62}'
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(p):return sha(p.read_bytes())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def run(*cmd):
    subprocess.run([str(x) for x in cmd],check=True,timeout=120)
def encode(data):return (json.dumps(data,sort_keys=True,separators=(',',':'))+'\n').encode()
def check_name(name):
    require(isinstance(name,str) and re.fullmatch(NAME,name) and name not in ('main','check','types'),'invalid binary symbol')
def check_sig(sig):
    require(isinstance(sig,str) and re.fullmatch('[FIB]{1,32}',sig) and 'F' in sig,'unsupported signature')
def signature(s):
    decl=re.findall(r'^    routine (\w+) of type calculation taking (.+?) giving back FileResource implements$',s,re.M)
    require(len(decl)==1 and len(re.findall(r'^    routine ',s,re.M))==1,'expected one provider calculation')
    name,params=decl[0];check_name(name)
    sig=''
    for arg in params.split(' and '):
        m=re.fullmatch(NAME+r' of type (integer|FileResource|borrowed FileResource)',arg)
        require(m,'unsupported parameter')
        sig+='I' if m[1]=='integer' else 'B' if m[1].startswith('borrowed ') else 'F'
    check_sig(sig)
    return name,sig
def declaration(name,sig):
    check_name(name);check_sig(sig)
    params=' and '.join('p%d of type %s'%(j,{'I':'integer','F':'FileResource','B':'borrowed FileResource'}[k]) for j,k in enumerate(sig))
    return f'    routine {name} of type calculation taking {params} giving back FileResource implements\n        give back p{sig.index("F")}\n'
def probe(name,sig):
    # The stand-in caller is used only during validation. Never link it.
    s='    routine main of type action implements\n        attempt\n'
    args=[]
    for i,k in enumerate(sig):
        if k in 'FB':
            s+=f'            create file{i} of type FileResource set to read resource open at "/dev/null"\n'
        args.append(f'file{i}' if k in 'FB' else '0')
    return s+f'            create answerFile of type FileResource set to {name} taking '+ ' and '.join(args)+'\n            show read resource close at answerFile\n        recover taking err of type FileResourceFailure then\n            show "error"\n'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['pack','link']);p.add_argument('source',type=Path)
    p.add_argument('--compiler',type=Path,required=True);p.add_argument('--store',required=True,type=Path)
    p.add_argument('--require',action='append',default=[]);p.add_argument('-o',type=Path)
    a=p.parse_args();cc=os.environ.get('IDIOM_CC','gcc')
    compiler=a.compiler.resolve()
    a.store.mkdir(parents=True,exist_ok=True)
    abi={'version':'R59-FILE-1','compiler':digest(compiler),'runtime':{x:digest(RT/x) for x in ('idiom_shared_runtime.c','idiom_shared_runtime.h','idiom_resource_abi.h')}}
    seen={};active=set();order=[]
    def resolve(name,expected=None):
        check_name(name)
        require(name not in active,'dependency cycle at '+name)
        if name in seen:
            require(expected is None or seen[name][0]==expected,'dependency conflict at '+name)
            return
        require(len(active)+len(seen)<64,'dependency budget exceeded')
        active.add(name)
        d=a.store/name
        blob=(d/'interface.json').read_bytes()
        require(len(blob)<65536 and (expected is None or sha(blob)==expected),'stale dependency '+name)
        info=json.loads(blob)
        require(info['abi']==abi and info['name']==name,'binary interface mismatch '+name)
        check_sig(info['parameters'])
        require(info['object']==digest(d/'provider.o'),'object digest mismatch '+name)
        for key,h in info['dependencies'].items():
            require(isinstance(h,str) and re.fullmatch('[a-f0-9]{64}',h),'invalid dependency hash')
            resolve(key,h)
        active.remove(name);seen[name]=(sha(blob),info)
        order.append(d/'provider.o')
    require(len(set(a.require))==len(a.require),'duplicate dependency')
    for name in a.require:resolve(name)
    src=a.source.read_text(encoding='utf-8')
    require('\r' not in src and '\0' not in src,'invalid module')
    deps={name:seen[name][0] for name in a.require}
    stubs=''.join(declaration(name,seen[name][1]['parameters']) for name in deps)
    if a.mode=='pack':
        name,sig=signature(src)
        require(name not in seen and not a.o,'provider cycle or unexpected output')
        target=a.store/name
        src=src.rstrip()+'\n'+stubs+probe(name,sig)
    else:
        require(a.o and deps,'link requires output and dependencies')
        target=a.o.resolve();src=src.rstrip()+'\n'+stubs
    require(not target.exists() and not target.is_symlink(),'output already exists')
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        d=Path(td);unit=d/'unit.idiom';unit.write_text(src)
        run(compiler,'semantic','--ownership-required',unit,d/'proof.json')
        proof=json.loads((d/'proof.json').read_text())
        require(proof.get('format')=='IDIOM-FILE-IR-1','missing native ownership analysis')
        routines={f['name']:f for f in proof['routines']}
        for dep in deps:
            require(routines[dep]['parameters']==seen[dep][1]['parameters'] and routines[dep]['result'],'signature mismatch')
        run(compiler,'emit','--ownership-required',unit,d/'unit.c')
        c=(d/'unit.c').read_text()
        parts=re.split(r'^/\* R59 BEGIN (\w+) \*/\n(.*?)^/\* R59 END \*/\n',c,flags=re.M|re.S)
        funcs=dict(zip(parts[1::3],parts[2::3]))
        require(set(funcs)==set(routines)-{'main'} and len(parts)==3*len(funcs)+1,'unexpected native output')
        flags=[cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-O2','-pthread','-I',RT]
        if a.mode=='pack':
            require(routines[name]['parameters']==sig and routines[name]['result'],'provider mismatch')
            code=parts[0]+funcs[name]
        else:
            code=parts[0]+''.join(v for k,v in funcs.items() if k not in deps)+parts[-1]
        (d/'object.c').write_text(code)
        run(*flags,'-DIDIOM_R59_OBJECT','-c',d/'object.c','-o',d/'provider.o')
        if a.mode=='pack':
            package=d/'pack';package.mkdir()
            obj=package/'provider.o';shutil.move(d/'provider.o',obj)
            info=dict(abi=abi,name=name,parameters=sig,object=digest(obj),dependencies=deps)
            (package/'interface.json').write_bytes(encode(info))
            package.rename(target)
        else:
            run(*flags,d/'provider.o',*order,RT/'idiom_shared_runtime.c','-o',d/'program')
            os.link(d/'program',target)
        print(json.dumps(dict(output=str(target),dependencies=list(seen),sha256=digest(target if a.mode=='link' else target/'interface.json'))))
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as exc:raise SystemExit('resource-link: '+str(exc))
