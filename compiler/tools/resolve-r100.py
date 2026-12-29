"""Select a content-pinned closure of local binary templates, then specialize."""
import argparse, hashlib, json, re, subprocess, tempfile
from pathlib import Path

NAME = r'[A-Za-z][A-Za-z0-9_]{0,62}'
NUMBER = r'(?:0|[1-9][0-9]{0,8})'
VERSION = rf'{NUMBER}\.{NUMBER}\.{NUMBER}'

def version(text):
    if not re.fullmatch(VERSION,text):
        raise ValueError('invalid version '+text)
    return tuple(map(int,text.split('.')))

def digest(data):
    return hashlib.sha256(data).hexdigest()

def edges(name,data):
    checksum,_,body=data.partition(b'\n')
    header,sep,payload=body.partition(b'\n\n')
    if checksum!=digest(body).encode() or not sep or not payload:
        raise ValueError('invalid template '+name)
    title,*lines=header.decode('ascii').split('\n')
    if title!='IDIOM-BINARY-2 '+name:
        raise ValueError('wrong binary identity '+name)
    result={}
    for line in lines:
        match=re.fullmatch(rf'({NAME}) ([a-f0-9]{{64}})',line)
        if not match or match[1] in result:
            raise ValueError('invalid dependency '+line)
        result[match[1]]=match[2]
    return result

def read_lock(path):
    def unique(pairs):
        obj=dict(pairs)
        if len(obj)!=len(pairs):
            raise ValueError('duplicate lock field')
        return obj
    lock=json.loads(path.read_text(),object_pairs_hook=unique)
    if not isinstance(lock,dict) or not 1<=len(lock)<=60:
        raise ValueError('invalid closure')
    for name,entry in lock.items():
        if not re.fullmatch(NAME,name) or not isinstance(entry,dict) or set(entry)!={'sha256','version'}:
            raise ValueError('invalid dependency lock')
        if not isinstance(entry['version'],str) or not isinstance(entry['sha256'],str) or not re.fullmatch('[a-f0-9]{64}',entry['sha256']):
            raise ValueError('invalid lock fields')
        version(entry['version'])
    return lock

def resolve(store,root,ranges,locked=None):
    def candidates(name):
        folder=store/name
        if not folder.is_dir():
            return
        if locked is not None:
            if name not in locked:
                return
            entry=locked[name]
            path=folder/(entry['version']+'.idt')
            files=[(version(entry['version']),path)]
        else:
            files=[(version(p.stem),p) for p in folder.glob('*.idt')]
        for v,path in sorted(files,reverse=True):
            if name in ranges:
                lo,hi=ranges[name]
                if not lo<=v<hi:
                    continue
            data=path.read_bytes()
            if locked is not None and digest(data)!=entry['sha256']:
                raise ValueError('locked content changed for '+name)
            yield path.stem,data

    def search(queue,chosen):
        if not queue:
            return chosen if ranges.keys()<=chosen.keys() else None
        (name,pin,parents),*rest=queue
        if name in parents:
            return None
        if name in chosen:
            return search(rest,chosen) if chosen[name][1]==pin else None
        if len(chosen)>=60:
            return None
        for label,data in candidates(name):
            sha=digest(data)
            if pin and pin!=sha:
                continue
            deps=[(k,v,parents|{name}) for k,v in edges(name,data).items()]
            found=search(deps+rest,{**chosen,name:(label,sha,data)})
            if found:
                return found
        return None

    if not re.fullmatch(NAME,root):
        raise ValueError('invalid root')
    solution=search([(root,None,set())],{})
    if not solution or (locked is not None and set(solution)!=set(locked)):
        raise ValueError('no compatible pinned dependency closure')
    return solution

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('compiler','store','cache','root'):
        parser.add_argument(arg)
    parser.add_argument('bindings',nargs='+')
    parser.add_argument('--range',action='append',nargs=3,default=[],metavar=('NAME','INCLUSIVE','EXCLUSIVE'))
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--locked',type=Path)
    group.add_argument('--write-lock',type=Path)
    args=parser.parse_args()
    try:
        ranges={}
        for name,lo,hi in args.range:
            lower,upper=version(lo),version(hi)
            if name in ranges:
                lower=max(lower,ranges[name][0])
                upper=min(upper,ranges[name][1])
            if lower>=upper:
                raise ValueError('empty interval '+name)
            ranges[name]=(lower,upper)
        locked=read_lock(args.locked) if args.locked else None
        chosen=resolve(Path(args.store),args.root,ranges,locked)
        with tempfile.TemporaryDirectory() as tmp:
            lock={}
            for name,(label,sha,data) in chosen.items():
                (Path(tmp)/(name+'.idt')).write_bytes(data)
                lock[name]=dict(version=label,sha256=sha)
            path=subprocess.check_output([args.compiler,'resource-specialize',tmp,args.cache,args.root,*args.bindings],text=True)
            if args.write_lock:
                with args.write_lock.open('x') as file:
                    json.dump(lock,file,sort_keys=True,indent=2)
                    file.write('\n')
            print(json.dumps(dict(closure=lock,specialization=path.strip()),sort_keys=True))
    except (ValueError,OSError,subprocess.CalledProcessError) as error:
        parser.error(str(error))

if __name__=='__main__':
    main()
