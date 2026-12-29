"""Produce DWARF for original record lines only after independent lowering agrees."""
import json, os, re, runpy, subprocess, sys, tempfile
from pathlib import Path

def build(exe,source,target):
    tools=Path(__file__).resolve().parent
    rt=tools.parent/'bootstrap/user_runtime'
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(rt))
    if target.exists(): raise ValueError('choose a new directory')
    original=source.read_text()
    expanded,meta=runpy.run_path(str(tools/'record-graph.py'))['lower'](original)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage=Path(tmp)
        out=stage/'debug'
        out.mkdir()
        (out/'records.idiom').write_text(original)
        (stage/'expanded.idiom').write_text(expanded)
        def emit(unit):
            result=unit.with_suffix('.c')
            subprocess.run([exe,'emit','--ownership-required',unit,result],env=env,check=True)
            return result.read_text()
        native=emit(out/'records.idiom')
        # Project independent expansion coordinates into the original
        # space before comparing all emitted bytes, including graph labels.
        def line(match):
            n=int(match[2])
            if not 1<=n<=len(meta['source_lines']): raise ValueError('unknown source line')
            return match[1]+str(meta['source_lines'][n-1])
        expected=re.sub(r'^(#line (?=\d+ "source\.idiom"$)|jobs\[\d+\]\.label="\w+";jobs\[\d+\]\.line=)(\d+)',
                        line,emit(stage/'expanded.idiom'),flags=re.M)
        if native!=expected: raise ValueError('record lowerings differ')
        mapped,count=re.subn(r'^(#line \d+) "source.idiom"$',r'\1 "records.idiom"',native,flags=re.M)
        if not count or '"source.idiom"' in mapped: raise ValueError('missing or unexpected source map')
        (out/'records.c').write_text(mapped)
        (out/'records.json').write_text(json.dumps(meta,indent=2)+'\n')
        subprocess.run([os.environ.get('IDIOM_CC','gcc'),'-std=c99','-g','-O0','-pthread',
                        '-fdebug-prefix-map='+str(out)+'='+str(target),'-I',rt,'records.c','-o','program'],cwd=out,check=True)
        out.rename(target)

if __name__=='__main__':
    build(*(Path(a).resolve() for a in sys.argv[1:]))
