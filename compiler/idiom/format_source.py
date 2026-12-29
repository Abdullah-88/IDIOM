"""Conservative native-verified whitespace formatter for valid standalone units.
Preserve indentation, token spacing, line endings, and comments. No in-place edits.
"""
from __future__ import annotations
import argparse,os,re,subprocess,tempfile,sys
from pathlib import Path
from .__main__ import ROOT,select,cap

def format_source(exe,source,strict=False):
    raw=source.read_bytes()
    if len(raw)>4194304 or b'\r' in raw or re.search(rb'(?m)^\s*import\b',raw):raise ValueError('standalone LF source required')
    raw.decode('utf8'); result=re.sub(rb'[ \t]+(?=\n|\Z)',b'',raw)
    with tempfile.TemporaryDirectory() as d:
        w=Path(d);emitted=[]
        for i,data in enumerate((raw,result)):
            src=w/'unit.idiom';out=w/f'{i}.c';src.write_bytes(data)
            env=dict(os.environ);env.pop('IDIOM_TIMINGS',None)
            p=subprocess.run([str(exe),'emit',*(['--ownership-required'] if strict else []),str(src),str(out)],env=env,capture_output=True,timeout=60,preexec_fn=cap)
            if p.returncode or p.stdout or p.stderr or not out.is_file():raise ValueError('native validation failed: '+p.stderr.decode(errors='replace'))
            emitted.append(out.read_bytes())
        if emitted[0]!=emitted[1]:raise ValueError('formatting changed native C99')
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('output',type=Path);mode=p.add_mutually_exclusive_group();mode.add_argument('--build',type=Path);mode.add_argument('--native-executable',type=Path,help='explicit trusted native compiler');p.add_argument('--cc',choices=['gcc','clang'],default='gcc');p.add_argument('--ownership-required',action='store_true');a=p.parse_args()
    try:
        if a.native_executable is not None:
            exe=a.native_executable.resolve(strict=True)
            if not exe.is_file() or not os.access(exe,os.X_OK):raise ValueError('native compiler is not executable')
        else:exe,_=select(a.build or ROOT/'build/native',a.cc)
        data=format_source(exe,a.source,a.ownership_required)
        with a.output.open('xb') as f:f.write(data)
        return 0
    except (OSError,ValueError,RuntimeError,KeyError,subprocess.TimeoutExpired) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
