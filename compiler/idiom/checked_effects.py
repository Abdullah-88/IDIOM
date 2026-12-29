"""Experimental recoverable-effect projection over a native-validated source AST.

The native compiler accepts the complete source before the AST is projected.
This analysis is deliberately restricted to ordinary single-file routines;
no generic/witness dispatch, fatal traps, ownership enforcement or CFG state
merging is claimed. Handler effects are conservatively included even when a
handler may be unreachable. The fixed point subtracts catches only from the
protected body, never from its own recovery clauses.
"""
from __future__ import annotations
import argparse, hashlib, json, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT, BS, FLAGS, select


def nodes(x):
    if isinstance(x,dict):
        yield x
        for v in x.values():yield from nodes(v)
    elif isinstance(x,list):
        for v in x:yield from nodes(v)


def handlers(st):
    arms=[];body=st['else_body'];expected=st['e4b_attempt']
    while len(body)==1 and body[0].get('node')=='If' and body[0].get('condition',{}).get('e4c_matches'):
        branch=body[0];name=branch['condition']['e4c_matches'];arms.append((name,branch['then_body']));body=branch['else_body']
    def take_name(b):
        if not b or b[0].get('node')!='Create':raise ValueError('unexpected synthetic handler binding')
        take=[n['e4b_take'] for n in nodes(b[0]) if 'e4b_take' in n]
        if len(take)!=1:raise ValueError('unexpected synthetic handler payload')
        return take[0]
    arms.append((take_name(body),body))
    if arms[0][0]!=expected or len({n for n,_ in arms})!=len(arms):raise ValueError('unexpected handler chain')
    for n,b in arms:
        if take_name(b)!=n:raise ValueError('handler identity mismatch')
    return arms


def analyze(ast):
    if ast.get('node')!='Module' or ast.get('contracts') or ast.get('implementations'):
        raise ValueError('only ordinary single-file modules without contracts/implementations are supported')
    routines={r['name']:r for r in ast['routines']}
    if len(routines)!=len(ast['routines']) or any(r.get('type_param') is not None for r in routines.values()):
        raise ValueError('generic or duplicate routine identities not supported')
    if any(b.get('type_param') is not None for b in ast['blueprints']):raise ValueError('generic blueprints not supported')
    call_graph={name:set() for name in routines};task_graph={name:set() for name in routines}
    for name,r in routines.items():
        for n in nodes(r['body']):
            if n.get('node')=='Call':
                target=n['callee']
                if target not in routines:raise ValueError('unresolved ordinary callee: '+target)
                (task_graph if n.get('e5d_spawn') else call_graph)[name].add(target)
    def effects(x,summary,attempts=None):
        if isinstance(x,list):
            out=set()
            for v in x:out.update(effects(v,summary,attempts))
            return out
        if not isinstance(x,dict):return set()
        if x.get('e4b_attempt'):
            arms=handlers(x);protected=effects(x['then_body'],summary,attempts);caught={n for n,_ in arms};out=protected-caught
            recovery=set()
            for _,body in arms:recovery.update(effects(body,summary,attempts))
            if attempts is not None:attempts.append({'line':x['line'],'column':x['col'],'protected_may_raise':sorted(protected),'handler_types':sorted(caught),'matched_issues':sorted(protected&caught),'unmatched_issues':sorted(protected-caught),'handler_may_raise':sorted(recovery),'escaping_issues':sorted(out|recovery)})
            return out|recovery
        out=set()
        if x.get('e4b_raise'):out.add(x['e4b_raise'])
        if x.get('e4d_process'):out.add('ProcessFailure')
        if x.get('e4c_checked'):
            if x.get('node')=='WriteFile':out.add('FileWriteFailure')
            elif x.get('node')=='ReadFile':out.add({'environment':'EnvironmentFailure','clock':'ClockFailure','':'FileReadFailure'}[x.get('e4d_os','')])
            else:raise ValueError('unrecognized checked operation')
        if x.get('e5d_task_op'):out.add('TaskFailure')
        if x.get('node')=='Call':
            if x.get('e5d_spawn'):out.add('TaskFailure')
            else:out.update(summary[x['callee']])
        for v in x.values():out.update(effects(v,summary,attempts))
        return out
    summary={n:set() for n in routines}
    iterations=0
    while True:
        new={n:effects(r['body'],summary) for n,r in routines.items()};iterations+=1
        if new==summary:break
        if any(not summary[n]<=new[n] for n in summary):raise ValueError('nonmonotone effect transfer')
        summary=new
    rows=[]
    for name,r in sorted(routines.items()):
        attempts=[];effects(r['body'],summary,attempts)
        rows.append({'routine':name,'line':r['line'],'ordinary_calls':sorted(call_graph[name]),'worker_targets':sorted(task_graph[name]),'worker_escaping_issues':{n:sorted(summary[n]) for n in sorted(task_graph[name])},'escaping_recoverable_issues':sorted(summary[name]),'attempts':sorted(attempts,key=lambda a:(a['line'],a['column']))})
    return {'format':'IDIOM-CHECKED-SOURCE-EFFECTS-EXPERIMENT-1','scope':'native-validated parsed source AST; ordinary single-file routines; conservative handler effects; no semantic enforcement, CFG ownership or fatal traps','fixed_point_iterations':iterations,'routines':rows}


def project(projector,source):
    q=subprocess.run([str(projector.resolve()),str(source.resolve())],capture_output=True,timeout=180)
    if q.returncode or q.stderr:raise ValueError('native AST projection rejected source: '+q.stderr.decode(errors='replace'))
    raw=q.stdout;ast=json.loads(raw);result=analyze(ast)
    result.update(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),ast_sha256=hashlib.sha256(raw).hexdigest(),projector_sha256=hashlib.sha256(projector.read_bytes()).hexdigest())
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--projector',type=Path);p.add_argument('--build',type=Path,default=ROOT/'build/native');a=p.parse_args()
    if a.projector:result=project(a.projector,a.source)
    else:
        # Verify the complete native bootstrap receipt before embedding the C profile.
        select(a.build);profile=(a.build/'profile3.c').resolve()
        with tempfile.TemporaryDirectory(prefix='idiom-checked-effects-') as td:
            out=Path(td)/'projector';subprocess.run(['clang',*FLAGS,'-O0','-I',str(BS/'compiler_runtime'),f'-DIDIOM_BOOTSTRAP_C="{profile}"',str(ROOT/'experiments/e5d/checked_ast.c'),'-o',str(out)],check=True,timeout=90)
            result=project(out,a.source);result['profile_sha256']=hashlib.sha256(profile.read_bytes()).hexdigest()
    with a.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
if __name__=='__main__':main()
