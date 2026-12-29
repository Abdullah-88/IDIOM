"""Install selected, precompiled providers together into one new local store."""
from pathlib import Path
import argparse,os,subprocess,sys,tempfile
def install(exe,target,providers):
    if target.exists() or target.is_symlink():raise ValueError('store already exists')
    tool=Path(__file__).resolve().with_name('binary-contract.py')
    names=set()
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        store=Path(tmp)/'store'
        store.mkdir()
        for i,(bundle,name,types) in enumerate(providers):
            if name in names:raise ValueError('duplicate provider '+name)
            names.add(name)
            unit=Path(tmp)/str(i)
            subprocess.run([sys.executable,tool,'install',exe,bundle,unit,name,types],check=True,timeout=120)
            for extension in ('.o','.r60'):
                file=unit/(name+extension)
                if not file.stat().st_size:raise ValueError('empty binary member')
                os.link(file,store/file.name)
        store.rename(target)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('store',type=Path)
    p.add_argument('--provider',nargs=3,action='append',required=True,metavar=('BUNDLE','NAME','TYPES'))
    a=p.parse_args()
    try:install(a.compiler.resolve(),a.store,a.provider)
    except (OSError,ValueError,subprocess.SubprocessError) as e:p.error(str(e))
