"""Conservative reverse-dependency rebuild plan using explicit graph inventories.
Both graphs must be supplied; completeness of imports is a caller obligation.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, sys, os, re, subprocess, tempfile
from pathlib import Path
from .interface_diff import snapshot, compare, read_report

def validate_graph(report,graph):
    modules=snapshot(report)
    if not isinstance(graph,dict) or graph.get('format')!='IDIOM-DEPENDENCIES-1' or not isinstance(graph.get('modules'),dict) or set(graph['modules'])!=set(modules):raise ValueError('dependency inventory mismatch')
    result={}
    for n,row in graph['modules'].items():
        if not isinstance(row,dict) or row.get('source_sha256')!=modules[n]['source_sha256']:raise ValueError('stale dependency inventory: '+n)
        deps=row.get('imports')
        if not isinstance(deps,list) or any(not isinstance(d,str) or d not in modules for d in deps) or len(set(deps))!=len(deps):raise ValueError('unknown or duplicate import')
        result[n]=set(deps)
    return result

def plan(old,new,old_graph,new_graph):
    a,b=validate_graph(old,old_graph),validate_graph(new,new_graph)
    changes=compare(old,new)['changes']; changed={c['module'] for c in changes}
    # Source-only changes also invalidate transitive importers: the current
    # compiler does whole-unit specialization and does not prove body isolation.
    changed.update(n for n in a.keys()|b.keys() if a.get(n)!=b.get(n))
    rev=collections.defaultdict(set)
    for graph in (a,b):
        for n,deps in graph.items():
            for d in deps:rev[d].add(n)
    affected=set(changed);todo=collections.deque(sorted(changed))
    while todo:
        for n in sorted(rev[todo.popleft()]):
            if n not in affected:affected.add(n);todo.append(n)
    return {'changed':sorted(changed),'rebuild':sorted(affected & b.keys()),'removed':sorted(a.keys()-b.keys()),'unchanged':sorted(b.keys()-affected),'interface_changes':changes,'policy':'conservative-source-and-interface-reverse-closure'}

# Capture graph paths and typed interfaces through the native module resolver.
# Parse only its narrow top-level import directive syntax. Fail closed on
# unmatched import directives, unknown providers, or changing snapshots.
IDENT=r'[A-Za-z_][A-Za-z_0-9]*'
IMPORT=re.compile(r'^ {4}import[ \t]+('+IDENT+r')[ \t]+from[ \t]+('+IDENT+r')(?:[ \t]+as[ \t]+('+IDENT+r'))?[ \t]*(?:--.*)?$')
def capture(compiler,source,output=None):
    compiler=Path(compiler).resolve();source=Path(source).resolve()
    def native(mode):
        z=subprocess.run([str(compiler),mode,str(source)],capture_output=True,timeout=60,cwd=source.parent)
        if z.returncode or len(z.stdout)>32*1024*1024:raise ValueError('native '+mode+' rejected source: '+z.stderr.decode(errors='replace')[:500])
        return z.stdout
    first=native('graph');paths={}
    for line in first.decode('utf-8').splitlines():
        fields=line.split('\t')
        if len(fields)!=2 or not re.fullmatch(IDENT,fields[0]) or fields[0] in paths:raise ValueError('invalid native graph row')
        path=Path(fields[1]);
        if not path.is_absolute() or not path.is_file():raise ValueError('invalid native graph path')
        paths[fields[0]]=path
    if not 1<=len(paths)<=128 or source not in (p.resolve() for p in paths.values()):raise ValueError('invalid graph inventory')
    if output is not None:
        target=Path(output).resolve()
        if target==compiler or any(target==p.resolve() for p in paths.values()):raise ValueError('snapshot output aliases compiler or source input')
    saved={};total=0;graph={'format':'IDIOM-DEPENDENCIES-1','modules':{}}
    for n,p in paths.items():
        raw=p.read_bytes();total+=len(raw)
        if total>4*1024*1024:raise ValueError('source snapshot budget exceeded')
        saved[n]=raw;deps=set()
        for line in raw.decode('utf-8').split('\n'):
            if re.match(r'^ {4}import(?![A-Za-z_0-9])',line):
                m=IMPORT.fullmatch(line)
                if not m or m[2] not in paths:raise ValueError('unresolved import directive in '+n)
                deps.add(m[2])
        graph['modules'][n]={'source_sha256':hashlib.sha256(raw).hexdigest(),'imports':sorted(deps)}
    report=json.loads(native('typed-interfaces'))
    validate_graph(report,graph)
    if native('graph')!=first or any(p.read_bytes()!=saved[n] for n,p in paths.items()):raise ValueError('source graph changed during capture')
    return {'format':'IDIOM-INVALIDATION-SNAPSHOT-1','interfaces':report,'dependencies':graph}

def capture_plan(old,new):
    if any(not isinstance(x,dict) or x.get('format')!='IDIOM-INVALIDATION-SNAPSHOT-1' for x in (old,new)):raise ValueError('invalid captured snapshot')
    return plan(old['interfaces'],new['interfaces'],old['dependencies'],new['dependencies'])

def publish_snapshot(data,out):
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=out.parent,delete=False) as f:
        tmp=Path(f.name);json.dump(data,f,sort_keys=True,indent=2);f.write('\n')
    try:os.replace(tmp,out)
    finally:tmp.unlink(missing_ok=True)


def main():
    if len(sys.argv)>1 and sys.argv[1] in ('capture','plan-captured'):
        mode=sys.argv[1];p=argparse.ArgumentParser(description=__doc__)
        for name in (('compiler','source','output') if mode=='capture' else ('old','new')):p.add_argument(name,type=Path)
        a=p.parse_args(sys.argv[2:])
        try:
            if mode=='capture':publish_snapshot(capture(a.compiler,a.source,a.output),a.output)
            else:print(json.dumps(capture_plan(read_report(a.old),read_report(a.new)),sort_keys=True))
            return 0
        except (ValueError,OSError,KeyError,TypeError,subprocess.TimeoutExpired) as e:print(str(e),file=sys.stderr);return 2
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('old','new','old_graph','new_graph'):p.add_argument(name,type=Path)
    a=p.parse_args()
    try:print(json.dumps(plan(*(read_report(getattr(a,n)) for n in ('old','new','old_graph','new_graph'))),sort_keys=True));return 0
    except (ValueError,OSError,KeyError,TypeError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
