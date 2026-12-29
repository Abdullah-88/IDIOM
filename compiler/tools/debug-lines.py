"""Build a DWARF bundle for single-file task scopes. Resolve static instruction addresses."""
from pathlib import Path
import argparse,os,re,subprocess as sp,tempfile
def build(exe,src,dest):
    if dest.exists() or dest.is_symlink():raise ValueError('choose a new output directory')
    text=src.read_text()
    if not re.search(r'^ +tasks *$',text,re.M) or re.search(r'^ +(import|graph)\b',text,re.M):
        raise ValueError('requires a single task-scope source without graph expansion or imports')
    rt=Path(__file__).resolve().parents[1]/'bootstrap/user_runtime'
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        folder=Path(td)/'bundle'
        folder.mkdir()
        unit=folder/'source.idiom'
        unit.write_text(text)
        sp.run([exe,'emit','--ownership-required',unit,folder/'unit.c'],check=True)
        lines=sorted(set(map(int,re.findall(r'^#line (\d+) "source.idiom"$',(folder/'unit.c').read_text(),re.M))))
        if not lines or min(lines)<1 or max(lines)>len(text.splitlines()):raise ValueError('missing or invalid source line map')
        # Do not attribute generated scaffolding to neighboring IDIOM lines.
        code=(folder/'unit.c').read_text().splitlines(keepends=True)
        mapped=[]
        for i,line in enumerate(code):
            mapped.append(line)
            if i and code[i-1].startswith('#line ') and not line.startswith('#line '):
                mapped.append(f'#line {len(mapped)+2} "unit.c"\n')
        (folder/'unit.c').write_text(''.join(mapped))
        (folder/'source-lines.txt').write_text(''.join(f'{i} {text.splitlines()[i-1]}\n' for i in lines))
        sp.run([os.getenv('IDIOM_CC','gcc'),'-std=c99','-g','-O0','-pthread','-fdebug-prefix-map='+str(folder)+'='+str(dest),'-I',rt,'unit.c','-o','program'],cwd=folder,check=True)
        folder.rename(dest)
def locate(dest,address):
    if not re.fullmatch(r'(?:0x)?[a-fA-F0-9]+',address):raise ValueError('expected a hexadecimal object address')
    result=sp.check_output(['addr2line','-e',dest/'program','-f',address],text=True)
    print(result,end='')
    m=re.search(r'(?:^|/)source\.idiom:(\d+)\b',result,re.M)
    if m:
        line=int(m[1])
        lines=(dest/'source.idiom').read_text().splitlines()
        if 1<=line<=len(lines):print(lines[line-1])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    command=p.add_subparsers(dest='mode',required=True)
    b=command.add_parser('build')
    b.add_argument('compiler',type=Path)
    b.add_argument('source',type=Path)
    q=command.add_parser('locate')
    for parser in (b,q):parser.add_argument('bundle',type=Path)
    q.add_argument('address')
    a=p.parse_args()
    if a.mode=='build':build(a.compiler.resolve(),a.source,a.bundle.absolute())
    else:locate(a.bundle,a.address)
