"""Execute the exact historical fixtures whose rejection expectations changed."""
from __future__ import annotations
import argparse, ast, json, tempfile
from pathlib import Path
from .exception_cells_screen import run, LANES
from .__main__ import ROOT, BS, FLAGS

# Recover the original literal fixture generators from the checked-in historical
# screens, without running their test loops or evaluating arbitrary expressions.
def strings(node, env):
    if isinstance(node,ast.Constant): return node.value
    if isinstance(node,ast.Name): return env[node.id]
    if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add): return strings(node.left,env)+strings(node.right,env)
    if isinstance(node,ast.Tuple): return tuple(strings(x,env) for x in node.elts)
    raise ValueError(ast.dump(node))

def cases():
    wanted={'e4b':('mutate-protected','append-protected','move-protected'), 'e4c':('outer-mutation','nested-outer-mutation','expired-local-shadow','outer-move'), 'e4d':('outer-mutation',)}
    for suite,names in wanted.items():
        env={}; tree=ast.parse((ROOT/'idiom'/f'{suite}_screen.py').read_text()); assignments=sorted((n for n in ast.walk(tree) if isinstance(n,ast.Assign)),key=lambda n:n.lineno)
        for n in assignments:
            if len(n.targets)!=1 or not isinstance(n.targets[0],ast.Name):continue
            target=n.targets[0].id
            if target in ('issue','other','pre','recover','good_recover'):env[target]=strings(n.value,env)
            if target=='negative' and isinstance(n.value,ast.Dict):
                for k,v in zip(n.value.keys,n.value.values):
                    if isinstance(k,ast.Constant) and k.value in names:
                        raw=strings(v,env);yield suite+'-'+k.value,raw[0] if isinstance(raw,tuple) else raw,False,''
                break
    yield 'e2-recursive-layout',(ROOT/'tests/e2/recursive_layout.idiom').read_text(),True,'bad\n'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();parent=a.parent.resolve();rows=[]
    def ck(case,test,actual,expected):
        rows.append(dict(case=case,test=test,observed=actual,expected=expected,passed=actual==expected));print('PASS' if actual==expected else 'FAIL',case,test,flush=True);return actual==expected
    with tempfile.TemporaryDirectory() as td:
        w=Path(td)
        for i,(name,source,old_accept,out) in enumerate(cases()):
            src=w/f'case{i}.idiom';src.write_text(source);old=w/f'old{i}.c';old.write_text('KEEP\n');c=w/f'new{i}.c';q=run(parent,'emit',src,old)
            ck(name,'parent admission',q==[0,'',''] if old_accept else q[0]==2 and q[2].startswith('IDIOM-S1|E4B-P002|') and old.read_text()=='KEEP\n',True)
            if not ck(name,'new native emission',run(exe,'emit',src,c),[0,'','']):continue
            if old_accept:ck(name,'existing C99 parity',c.read_bytes()==old.read_bytes(),True)
            for cc,lane,extra in LANES:
                b=w/f'case{i}-{cc}-{lane}';opt='-O1' if extra else '-'+lane
                if ck(name,cc+' '+lane+' compile',run(cc,*FLAGS,opt,*extra,'-I',BS/'user_runtime',c,'-o',b),[0,'','']):ck(name,cc+' '+lane+' execute',run(b),[0,out,''])
    result={'passed':sum(r['passed'] for r in rows),'checks':len(rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('checks',result['passed'],result['checks']);return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())
