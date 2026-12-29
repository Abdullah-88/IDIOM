"""Build a local dependency graph of trusted generic IDIOM resource templates.

Input is an exact-version manifest. The consumer chooses each explicit type tuple.
Cache entries are local to the compiler, runtime, target and dependency closure.
"""
import argparse,hashlib,json,os,re,subprocess,tempfile,runpy
from pathlib import Path
T=runpy.run_path(str(Path(__file__).with_name('resource-template.py')))
def sha(data):return hashlib.sha256(data).hexdigest()
def checked(test,message):
    if not test:raise ValueError(message)
def encode(obj):return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()+b'\n'
def unpack(blob,name,families):
    header=T['HEADER']
    checked(header.size<=len(blob)<=header.size+T['LIMIT'],'template size')
    magic,n,digest=header.unpack_from(blob)
    raw=blob[header.size:]
    checked(magic==T['MAGIC'] and n==len(raw) and digest==hashlib.sha256(raw).digest(),'invalid template')
    checked(T['provider'](raw)==name,'provider name mismatch')
    text=raw.decode()
    formals=re.search(r'^    routine \w+ of type (?:action|calculation) generic over ([A-Z](?: and [A-Z])*) taking ',text,re.M)[1].split(' and ')
    checked(len(set(formals))==len(formals)==len(families) and all(x in ('integer','FileResource','TcpResource','TcpListener') for x in families),'invalid specialization')
    types=dict(zip(formals,families))
    # Only the single formal in a local declaration is substituted. Signatures
    # go through native resource-pack. Strings, comments and values stay intact.
    local=r'^( +create (?:mutable )?[A-Za-z][A-Za-z_0-9]* of type )([A-Z])(?= set to )'
    return re.sub(local,lambda m:m[1]+types.get(m[2],m[2]),text,flags=re.M)
def build(args):
    compiler=args.compiler.resolve()
    spec=json.loads(args.manifest.read_bytes())
    nodes=spec['providers']
    checked(isinstance(nodes,dict) and 1<=len(nodes)<=63,'provider count')
    checked(not args.store.exists() and not args.store.is_symlink(),'choose a new store')
    cc=os.getenv('IDIOM_CC','gcc')
    runtime=Path(os.getenv('IDIOM_RUNTIME_DIR') or Path(__file__).resolve().parents[1]/'bootstrap/user_runtime')
    fingerprint=[sha(compiler.read_bytes()),sha(Path(__file__).read_bytes()),cc,
        subprocess.check_output([cc,'-dumpmachine']).decode().strip(),
        subprocess.check_output([cc,'--version']).decode().splitlines()[0],
        [(x.name,sha(x.read_bytes())) for x in sorted(runtime.glob('idiom_*')) if x.is_file()]]
    checked(fingerprint[-1],'no runtime')
    done={};pending=set()
    with tempfile.TemporaryDirectory(dir=args.store.parent) as tmp:
        stage=Path(tmp)/'store'
        stage.mkdir()
        def visit(name,version):
            checked(isinstance(name,str) and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,62}',name) and name in nodes,'missing or invalid provider')
            node=nodes[name]
            checked(node['version']==version and re.fullmatch('[0-9]+[.][0-9]+[.][0-9]+',version),'version conflict at '+name)
            checked(name not in pending,'dependency cycle at '+name)
            if name in done:return
            pending.add(name)
            deps=node['dependencies']
            checked(isinstance(deps,dict),'invalid dependencies')
            for child,v in sorted(deps.items()):visit(child,v)
            path=args.manifest.parent/node['template']
            with path.open('rb') as stream:blob=stream.read(T['LIMIT']+T['HEADER'].size+1)
            checked(sha(blob)==node['sha256'],'template pin mismatch at '+name)
            types=node['types']
            checked(isinstance(types,list),'type list required')
            source=unpack(blob,name,types)
            key=sha(encode([fingerprint,node,[done[c]['key'] for c in sorted(deps)]]))
            files=[name+'.r60',name+'.o']
            cached=args.cache/key if args.cache else None
            if cached and cached.exists():
                record=json.loads((cached/'record.json').read_bytes())
                checked(record['key']==key,'cache key mismatch')
                for file in files:
                    data=(cached/file).read_bytes()
                    checked(sha(data)==record['files'][file],'cache integrity failure')
                    (stage/file).write_bytes(data)
                print('reuse',name)
            else:
                unit=Path(tmp)/(name+'.idiom')
                unit.write_text(source)
                subprocess.run([compiler,'resource-pack',unit,stage,name,'--type='+','.join(types),*sorted(deps)],check=True,timeout=90)
                record=dict(key=key,version=version,types=types,dependencies=deps,files={f:sha((stage/f).read_bytes()) for f in files})
                if cached:
                    args.cache.mkdir(parents=True,exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=args.cache) as work:
                        dest=Path(work)/'unit'
                        dest.mkdir()
                        for file in files:(dest/file).write_bytes((stage/file).read_bytes())
                        (dest/'record.json').write_bytes(encode(record))
                        dest.rename(cached)
                print('compile',name)
            pending.remove(name)
            done[name]=record
        visit(spec['root'],spec['version'])
        checked(set(done)==set(nodes),'unreachable providers')
        (stage/'providers.lock.json').write_bytes(encode(done))
        stage.rename(args.store)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for item in ['compiler','manifest','store']:parser.add_argument(item,type=Path)
    parser.add_argument('--cache',type=Path)
    try:build(parser.parse_args())
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:parser.error(str(e))
