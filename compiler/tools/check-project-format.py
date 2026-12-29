#!/usr/bin/env python3
"""Read-only recursive formatting check for IDIOM projects."""
from pathlib import Path
import argparse,subprocess,sys,json
def main():
    p=argparse.ArgumentParser()
    p.add_argument('compiler',type=Path)
    p.add_argument('project',type=Path)
    args=p.parse_args()
    root=args.project.resolve(strict=True)
    paths=sorted(x for x in root.rglob('*.idiom') if x.is_file() and not x.is_symlink() and x.resolve().is_relative_to(root))
    if not paths:p.error('no IDIOM sources')
    results=[]
    for path in paths:
        try:
            proc=subprocess.run([args.compiler.resolve(),'fmt','--check',path],capture_output=True,timeout=60)
            status={0:'clean',1:'changes'}.get(proc.returncode,'error')
            detail=proc.stderr.decode(errors='replace').strip()
        except (OSError,subprocess.TimeoutExpired) as exc:
            status='error'
            detail=str(exc)
        results.append(dict(file=str(path.relative_to(root)),status=status,diagnostic=detail))
    print(json.dumps(results,indent=2))
    return max({'clean':0,'changes':1,'error':2}[r['status']] for r in results)
if __name__=='__main__':sys.exit(main())
