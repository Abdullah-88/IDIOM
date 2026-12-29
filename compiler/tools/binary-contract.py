"""Publish a finite set of compiled resource specializations and install one in a fresh store.
Only use trusted bundles. A SHA256 digest detects damage and does not authenticate a publisher.
"""
import os, argparse, base64, hashlib, json, re, subprocess, tempfile
from pathlib import Path

def digest(data):
    return hashlib.sha256(data).hexdigest()

def family(key):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(,[A-Za-z][A-Za-z0-9]*)*', key):
        raise ValueError('invalid specialization')
    return key

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['publish','install'])
    p.add_argument('compiler',type=Path)
    p.add_argument('bundle',type=Path)
    p.add_argument('path',type=Path,help='provider source on publication or new store on installation')
    p.add_argument('name')
    p.add_argument('types',type=family,nargs='+')
    a = p.parse_args()
    if not re.fullmatch('[A-Za-z][A-Za-z0-9_]*',a.name):
        p.error('invalid provider name')
    compiler = a.compiler.resolve()
    profile = [69,digest(compiler.read_bytes()),a.name]
    files = [a.name+s for s in ('.r60','.o')]
    if a.command == 'publish':
        variants = {}
        for key in a.types:
            if key in variants:
                p.error('duplicate specialization')
            with tempfile.TemporaryDirectory() as tmp:
                subprocess.run([compiler,'resource-pack',a.path,tmp,a.name,'--type='+key],check=True)
                variants[key] = [base64.b64encode((Path(tmp)/f).read_bytes()).decode() for f in files]
        raw = json.dumps([profile,variants],sort_keys=True).encode()
        if len(raw)>16777216:
            p.error('bundle too large')
        with tempfile.TemporaryDirectory(dir=a.bundle.parent) as tmp:
            staged=Path(tmp)/'bundle'
            staged.write_bytes(digest(raw).encode()+b'\n'+raw)
            os.link(staged,a.bundle)
        return
    if len(a.types)!=1 or a.path.exists():
        p.error('select one specialization and a new store')
    with a.bundle.open('rb') as stream:
        header = stream.read(65)
        raw = stream.read(16777217)
    if len(raw)>16777216 or header!=digest(raw).encode()+b'\n':
        p.error('bundle integrity failure')
    target,variants = json.loads(raw)
    if target!=profile or a.types[0] not in variants:
        p.error('unknown compiler, provider or specialization')
    meta,obj = variants[a.types[0]]
    with tempfile.TemporaryDirectory(dir=a.path.parent) as tmp:
        stage = Path(tmp)/'store'
        stage.mkdir()
        for f,data in zip(files,[meta,obj]):
            (stage/f).write_bytes(base64.b64decode(data,validate=True))
        stage.rename(a.path)

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,TypeError,KeyError,subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
