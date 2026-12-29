#!/usr/bin/env python3
"""Generate deterministic API example documentation only after native execution agrees with the trusted repository fixtures."""
import argparse,json,os,re,shlex,subprocess,tempfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('compiler',type=Path);p.add_argument('output',type=Path);p.add_argument('--examples',type=Path,default=R/'examples/r45');p.add_argument('--require-modules',type=Path,help='require at least one verified example importing every .idiom module in this directory');p.add_argument('--title',default='R45 executable API examples');p.add_argument('--installed',action='store_true',help='use installed compiler discovery instead of source-tree runtime/stdlib');a=p.parse_args();root=a.examples.resolve();e={k:v for k,v in os.environ.items() if not k.startswith('IDIOM_')}
 if not a.installed:e.update(IDIOM_RUNTIME_DIR=str(R/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(R/'stdlib'))
 cases=json.loads((root/'cases.json').read_text());seen=set();covered=set();sections=['# '+a.title,'Generated from checked-in source fixtures. Each output is verified under mandatory ownership admission before this document is written.']
 for c in cases:
  name=c['file'];assert re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*\.idiom',name) and name not in seen;seen.add(name);src=root/name;assert src.resolve().parent==root and src.is_file();source=src.read_text();args=c['args'];cmd=[str(a.compiler.resolve()),'run','--ownership-required',str(src),*(['--',*args] if args else [])];
  with tempfile.TemporaryDirectory(prefix='idiom-example-') as scratch:
   z=subprocess.run(cmd,env=e,cwd=scratch,capture_output=True,text=True,timeout=120)
  if (z.returncode,z.stdout,z.stderr)!=(0,c['stdout'],''):raise RuntimeError(f'{name}: expected output mismatch: {z.returncode} {z.stdout!r} {z.stderr!r}')
  covered.update(re.findall(r'^    import [A-Za-z_][A-Za-z_0-9]* from (Std[A-Za-z_0-9]*)',source,re.M))
  sections.extend(['## '+c['title'],('APIs: '+', '.join('`'+v+'`' for v in c['apis'])) if c['apis'] else 'Language example.', '```bash\n'+shlex.join(['idiom','run','--ownership-required',name,*(['--',*args] if args else [])])+'\n```','```idiom\n'+source.rstrip()+'\n```','Expected and verified output:\n\n```text\n'+z.stdout.rstrip('\n')+'\n```'])
  print('PASS',name,flush=True)
 if a.require_modules is not None:
  expected={p.stem for p in a.require_modules.glob('*.idiom')}
  if not expected or expected-covered:raise ValueError('missing executable module coverage: '+', '.join(sorted(expected-covered)))
  sections.extend(['## Module coverage',', '.join('`'+n+'`' for n in sorted(expected))]);print(f'{len(expected)}/{len(expected)} standard-library modules represented')
 content='\n\n'.join(sections)+'\n';a.output.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=a.output.parent,delete=False) as f:f.write(content);temp=Path(f.name)
 temp.replace(a.output);print(f'{len(cases)}/{len(cases)} examples verified')
if __name__=='__main__':main()
