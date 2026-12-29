"""Check or build one entry point from several explicit source roots."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import sys

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('command',choices=['check','build','lint'])
    parser.add_argument('entry',type=Path)
    parser.add_argument('directories',type=Path,nargs='+')
    parser.add_argument('-o',type=Path)
    args=parser.parse_args()
    if (args.command=='build')!=(args.o is not None):
        parser.error('only build takes a required output path')
    units={}
    for folder in args.directories:
        if not folder.is_dir():
            parser.error('missing source directory '+str(folder))
        for src in sorted(folder.glob('*.idiom')):
            if src.is_symlink() or not src.is_file():
                parser.error('expected a regular source file '+str(src))
            old=units.setdefault(src.name,src.resolve())
            if old!=src.resolve():
                parser.error(f'ambiguous import between {old} and {src}')
    if units.get(args.entry.name)!=args.entry.resolve():
        parser.error('entry must belong to one of the source directories')
    with tempfile.TemporaryDirectory() as tmp:
        for name,src in units.items():
            (Path(tmp)/name).write_bytes(src.read_bytes())
        cmd=[args.compiler,args.command,Path(tmp)/args.entry.name]
        if args.o:
            cmd.extend(['-o',Path(tmp)/'artifact'])
        result=subprocess.run(cmd,capture_output=True)
        for data,stream in [(result.stdout,sys.stdout),(result.stderr,sys.stderr)]:
            for name,src in units.items():
                data=data.replace(bytes(Path(tmp)/name),bytes(src))
            stream.buffer.write(data)
        if not result.returncode and args.o:
            with args.o.open('xb') as target:
                target.write((Path(tmp)/'artifact').read_bytes())
            args.o.chmod(0o755)
        return result.returncode
if __name__=='__main__':
    try:
        sys.exit(main())
    except OSError as error:
        sys.exit(str(error))
