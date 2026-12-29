"""Private source snapshots for native editor queries (R38).
Supports a flat source directory or the native src/deps project layout.
No project execution, dependency fetching, binary interfaces or source writes.
"""
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit, unquote
import os, stat, tempfile

MAX_FILES=128
MAX_BYTES=4*1024*1024

class OverlayUnavailable(RuntimeError):
    pass


def local_path(uri):
    u=urlsplit(uri)
    if u.scheme!='file' or u.netloc not in ('','localhost') or u.query or u.fragment:
        return None
    p=Path(unquote(u.path))
    if not p.is_absolute() or p.suffix!='.idiom':return None
    return p.resolve()


def fingerprint(st):
    return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)


def regular(p):
    st=p.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
        raise OverlayUnavailable('non-regular or aliased source in overlay directory')
    return fingerprint(st)


def layout(path):
    """Return physical root, source directories, and whether a manifest exists.
    Native project resolution is explicitly flat src + deps, never recursive.
    """
    base=path.resolve().parent
    project=base.parent
    manifest=project/'idiom.toml'
    if base.name in ('src','deps') and (manifest.exists() or manifest.is_symlink()):
        regular(manifest)
        for name in ('src','deps'):
            p=project/name
            if p.exists() or p.is_symlink():
                if not stat.S_ISDIR(p.lstat().st_mode):
                    raise OverlayUnavailable('non-directory or symlink project source directory')
            elif name=='src':
                raise OverlayUnavailable('missing project source directory')
        return project,('src','deps'),True
    if base.name=='src' and ((project/'deps').exists() or (project/'deps').is_symlink()):
        raise OverlayUnavailable('dependency directory without regular project manifest')
    return base,('',),False


def workspace_key(path):
    """Same refresh group for callers and providers in a supported project."""
    try:return layout(path)[0]
    except (OSError,OverlayUnavailable):
        # Still refresh affected open buffers if the layout became invalid.
        base=path.resolve().parent
        return base.parent if base.name in ('src','deps') else base


def inventory(base,dirs=('',),project=False):
    files={};directory_ids={}
    for name in dirs:
        d=base/name
        if not d.exists() and not d.is_symlink():
            directory_ids[name]=None
            continue
        st=d.lstat()
        if not stat.S_ISDIR(st.st_mode):raise OverlayUnavailable('invalid source directory')
        directory_ids[name]=(st.st_dev,st.st_ino)
        for p in d.iterdir():
            if p.suffix=='.idiom-interface':raise OverlayUnavailable('binary interfaces are not supported by overlays')
            if p.suffix!='.idiom':continue
            files[p.relative_to(base).as_posix()]=regular(p)
            if len(files)>MAX_FILES:raise OverlayUnavailable('overlay file limit')
    if project:files['idiom.toml']=regular(base/'idiom.toml')
    return files,directory_ids


def read_bounded(p,limit,expected):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or fingerprint(st)!=expected:
            raise OverlayUnavailable('source identity changed while opening')
        b=f.read(limit+1)
        if fingerprint(os.fstat(f.fileno()))!=expected:
            raise OverlayUnavailable('source changed while reading')
    if len(b)>limit:raise OverlayUnavailable('overlay byte limit')
    return b


def text_bytes(text):
    if not isinstance(text,str) or '\r' in text or '\0' in text:raise OverlayUnavailable('overlay requires UTF-8 LF text')
    try:b=text.encode('utf-8')
    except UnicodeError as e:raise OverlayUnavailable('invalid Unicode buffer') from e
    if len(b)>MAX_BYTES:raise OverlayUnavailable('overlay byte limit')
    return b


class Snapshot:
    def __init__(self,base,shadow,initial,contents,dirs,project,root):
        self.base=base;self.shadow=shadow;self.initial=initial;self.contents=contents
        self.dirs=dirs;self.project=project;self.source=shadow/root
    def verify(self):
        if inventory(self.base,self.dirs,self.project)!=self.initial:raise OverlayUnavailable('source directory changed during query')
        for name,b in self.contents.items():
            if (self.shadow/name).read_bytes()!=b:raise OverlayUnavailable('private snapshot changed during query')
    def original_uri(self,uri):
        p=local_path(uri)
        if p is None:raise OverlayUnavailable('unmapped source identity')
        try:name=p.relative_to(self.shadow).as_posix()
        except ValueError as e:raise OverlayUnavailable('unmapped source identity') from e
        if name not in self.contents or p.suffix!='.idiom':raise OverlayUnavailable('unmapped source identity')
        return (self.base/name).as_uri()
    def environment(self):
        return dict(os.environ,IDIOM_STDLIB_DIR='')


@contextmanager
def workspace_snapshot(path,text,docs):
    path=path.resolve();base,dirs,project=layout(path)
    initial=inventory(base,dirs,project);files,_=initial;contents={};total=0;opened={}
    allowed={base/d for d in dirs}
    for uri,doc in docs.items():
        p=local_path(uri)
        if p is None or p.parent not in allowed:continue
        name=p.relative_to(base).as_posix();b=text_bytes(doc[0])
        if name in opened and opened[name]!=b:raise OverlayUnavailable('conflicting buffers for one physical source')
        opened[name]=b
        if len(opened)>MAX_FILES:raise OverlayUnavailable('overlay file limit')
    name=path.relative_to(base).as_posix();b=text_bytes(text)
    if name in opened and opened[name]!=b:raise OverlayUnavailable('conflicting root buffer')
    opened[name]=b
    names=set(files)|set(opened)
    if len(names)-int(project)>MAX_FILES:raise OverlayUnavailable('overlay file limit')
    for key in sorted(names):
        b=opened[key] if key in opened else read_bounded(base/key,MAX_BYTES-total,files[key])
        total+=len(b)
        if total>MAX_BYTES:raise OverlayUnavailable('overlay byte limit')
        contents[key]=b
    with tempfile.TemporaryDirectory(prefix='idiom-workspace-') as d:
        shadow=Path(d).resolve()
        for directory in dirs:(shadow/directory).mkdir(exist_ok=True)
        for key,b in contents.items():(shadow/key).write_bytes(b)
        snap=Snapshot(base,shadow,initial,contents,dirs,project,name)
        snap.verify()
        yield snap
        snap.verify()
