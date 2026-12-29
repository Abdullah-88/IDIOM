"""Lock and run a local IDIOM workspace from a verified private copy."""
import argparse,hashlib,json,subprocess,tempfile
from pathlib import Path

def snapshot(manifest,out):
    base=manifest.parent
    paths={}
    seen=set()
    def relative(path):
        if not path.is_relative_to(base) or path.is_symlink() or path.resolve()!=path:
            raise ValueError(f'path outside workspace or symbolic link {path}')
        return path.relative_to(base)
    def materialize(path):
        name=relative(path).as_posix()
        if not path.is_file():raise ValueError(f'expected file {name}')
        if name not in paths:
            data=path.read_bytes()
            paths[name]=hashlib.sha256(data).hexdigest()
            target=out/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
        return out/name
    def resolve(folder,s):
        if not s or Path(s).is_absolute():raise ValueError('expected relative path')
        path=folder
        for part in Path(s).parts:
            path=path.parent if part=='..' else path/part
            relative(path)
            if part=='..':continue
            if path.is_dir():(out/relative(path)).mkdir(parents=True,exist_ok=True)
        return path
    def visit(path):
        if path in seen:return
        if len(seen)>=64:raise ValueError('too many dependency manifests')
        seen.add(path)
        saved=materialize(path)
        for line in saved.read_text().split('\n'):
            line=line.removesuffix('\r')
            if not line or line.startswith(('#','version ')):continue
            key,_,value=line.partition(' ')
            if key=='dependency':
                visit(resolve(path.parent,value.partition(' at version ')[0]))
            elif key=='entry':
                materialize(resolve(path.parent,value))
            elif key=='root':
                folder=resolve(path.parent,value)
                if not folder.is_dir():raise ValueError('missing source root')
                (out/relative(folder)).mkdir(parents=True,exist_ok=True)
                for unit in sorted(folder.glob('*.idiom')):materialize(unit)
            else:raise ValueError('invalid workspace manifest')
    visit(manifest)
    return json.dumps(dict(format=1,manifest=manifest.name,files=paths),sort_keys=True,indent=2)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler')
    p.add_argument('command',choices=['lock','status','verify','check','lint','build','run'])
    p.add_argument('manifest',type=Path)
    p.add_argument('lockfile',type=Path)
    p.add_argument('options',nargs=argparse.REMAINDER)
    a=p.parse_args()
    try:
        if a.command=='lock' and a.options:raise ValueError('unexpected arguments to lock')
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)
            manifest=a.manifest.resolve(strict=True)
            record=snapshot(manifest,directory)
            if a.command in ('status','verify') and a.options:
                raise ValueError('unexpected workspace options')
            if a.command=='status':
                raw=a.lockfile.read_bytes()
                old=json.loads(raw)
                if (not isinstance(old,dict) or old.get('format')!=1 or
                    old.get('manifest')!=manifest.name or not isinstance(old.get('files'),dict)):
                    raise ValueError('incompatible workspace lock')
                before=old['files']
                after=json.loads(record)['files']
                delta={'added':sorted(after.keys()-before.keys()),
                       'removed':sorted(before.keys()-after.keys()),
                       'modified':sorted(k for k in before.keys()&after.keys() if before[k]!=after[k]),
                       'clean':raw==record.encode()}
                print(json.dumps(delta,sort_keys=True))
                return 0 if delta['clean'] else 1
            if a.command!='lock' and a.lockfile.read_bytes()!=record.encode():
                raise ValueError('workspace differs from lock')
            if a.command=='verify':
                for mode in ('check','lint'):
                    rc=subprocess.run([a.compiler,'workspace',mode,directory/manifest.name]).returncode
                    if rc:return rc
                return 0
            mode='check' if a.command=='lock' else a.command
            rc=subprocess.run([a.compiler,'workspace',mode,directory/manifest.name,*a.options]).returncode
            if rc:return rc
            if a.command=='lock':
                with a.lockfile.open('x') as f:f.write(record)
            return 0
    except (OSError,ValueError) as e:p.error(str(e))
if __name__=='__main__':raise SystemExit(main())
