from pathlib import Path
import subprocess as sp,sys
root=Path(__file__).resolve().parents[2]
src=root/'examples/r87/nested.idiom'
exe=sys.argv[1]
cmd=[sys.executable,root/'tools/step-r87.py',exe,src,'leaf']
p=sp.run(cmd,input=b'break 9999\nbreak 19\ncontinue\nclear 19\nstep\ncontinue\n',capture_output=True,timeout=60)
assert p.returncode==0 and b'unmapped source row' in p.stderr,p
assert b'19  send childCopy' in p.stderr and b'20  send parent' in p.stderr,p.stderr
assert p.stdout==sp.check_output([exe,'run',src,'--','leaf'],timeout=45)
print('PASS live graph breakpoint, step, continue, clear and exact output')
