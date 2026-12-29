#!/usr/bin/env python3
"""Independent graph traversal and native lowering/runtime qualification.

The production compiler is IDIOM. This script independently enumerates concrete
physical resource states, rather than replaying the compiler's implementation.
"""
import argparse, collections, json, os, re, resource, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; HERE=Path(__file__).resolve().parent
PLAN=re.compile(r'idiom_issue_resource_plan\(\(const uint64_t\[\]\)\{([^}]*)\}, (\d+)\);\s+idiom_issue_resource_exit_plan\(\(const unsigned char\[\]\)\{([^}]*)\}, \(const int64_t\[\]\)\{([^}]*)\}, \(const unsigned char\[\]\)\{([^}]*)\}, (\d+)\);\s+idiom_issue_resource_exit_assert\(\);')
KEYS=('scope','from','to','kind','issue')

def run(args, expected=0, limited=False):
    def limits(): resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    p=subprocess.run(list(map(str,args)),capture_output=True,timeout=120,preexec_fn=limits if limited else None)
    assert p.returncode==expected,(args,p.returncode,p.stdout[-1000:],p.stderr[-1000:])
    return p

def independently_replay(report,source):
    g=report['operation_cfg']; blocks={x['id']:x for x in report['blocks']}; expressions={x['id']:x for x in report['expressions']}; bd={x['id']:x for x in report['bindings']}; lines=source.read_text().splitlines()
    indent=lambda line: len(line)-len(line.lstrip())
    scopes={}; origins={}; acquisitions=collections.defaultdict(list); events={}
    for x in sorted(expressions.values(),key=lambda x:x['id']):
        r=x.get('resource_operation')
        if not r: continue
        s,d,scope,owner,kind=(r[k] for k in ('source_binding','destination_binding','scope','cleanup_owner','kind'))
        start=blocks[owner]['line']; assert lines[start-1].strip() in ('resources','attempt'), (source,start,lines[start-1])
        level=indent(lines[start-1]); end=next((i+1 for i in range(start,len(lines)) if lines[i].strip() and indent(lines[i])<=level),len(lines)+1)
        scopes[scope]=(start,end)
        if kind=='open': origins[d]=x['id']; acquisitions[scope].append((x['id'],d)); events[x['id']]=(x['id'],kind)
        elif kind=='move': origins[d]=origins[s]
        elif kind=='close': events[x['id']]=(origins[s],kind)
    def line_of(n): return blocks[expressions[n]['block']]['line'] if n in expressions else blocks[n]['line']
    def inside(n,scope):
        if n<0:return False
        lo,hi=scopes[scope]; return lo<line_of(n)<hi
    def mode(k):
        scope,u,v,kind,issue=k
        if issue:return 1
        if kind=='return':return 2
        if kind in ('Break','Continue'):
            # Nearest enclosing source loop; an inner loop's break may exit
            # the resource frame only at the subsequent ordinary pop.
            ln=line_of(u);level=indent(lines[ln-1]);loop_line=next(i+1 for i in range(ln-2,-1,-1) if lines[i].strip().startswith(('while ','for every ')) and indent(lines[i])<level)
            lo,hi=scopes[scope];return 0 if lo<loop_line<hi else 2
        return 0
    edges=collections.defaultdict(list)
    for e in g['edges']:edges[e['routine'],e['from']].append(e)
    vectors=collections.defaultdict(set); before_vectors=collections.defaultdict(set)
    for scope,slots in acquisitions.items():
        slots=sorted(slots,reverse=True);site_index={x[0]:i for i,x in enumerate(slots)};rid=bd[slots[0][1]]['routine'];empty=(1,)*len(slots)
        pending=collections.deque([(-3,empty)]);visited={(-3,empty)}
        while pending:
            u,prior=pending.popleft()
            for e in edges[rid,u]:
                w=e['to'];after=list(prior);ui,wi=inside(u,scope),inside(w,scope)
                if ui:
                    action=events.get(u)
                    if action and action[0] in site_index:
                        ix=site_index[action[0]]
                        if action[1]=='open' and not e['issue']:assert after[ix]==1;after[ix]=2
                        elif action[1]=='close':assert after[ix]==2;after[ix]=4
                    if not wi:
                        k=(scope,u,w,e['kind'],e['issue']);vectors[k].add(tuple(after));before_vectors[k].add(prior)
                nxt=tuple(after) if ui and wi else empty
                if w>=0 and (w,nxt) not in visited:visited.add((w,nxt));pending.append((w,nxt))
    actual=collections.defaultdict(set)
    for r in g['resource_cleanup_vectors']:actual[tuple(r[k] for k in KEYS)].add(tuple(map(int,r['vector'])))
    assert dict(vectors)==dict(actual),(source, {k:v for k,v in vectors.items() if actual.get(k)!=v},{k:v for k,v in actual.items() if vectors.get(k)!=v})
    union=lambda values: __import__('functools').reduce(int.__or__,values,0)
    states={(tuple(r[k] for k in KEYS),r['acquisition_site']):r for r in g['resource_cleanup_acquisition_states']}
    comparisons=0
    for k,rows in vectors.items():
        for i,(site,_) in enumerate(sorted(acquisitions[k[0]],reverse=True)):
            st=states[k,site]; assert st['before_mask']==union(r[i] for r in before_vectors[k]),(st,before_vectors[k]);assert st['exit_mask']==union(r[i] for r in rows),(st,rows)
            comparisons+=1
    assert comparisons==len(states)
    wanted=collections.defaultdict(collections.Counter)
    for e in g['resource_cleanup_edges']:
        k=tuple(e[x] for x in KEYS);slot_key=tuple((x['site'],x['nominal_type']=='BufferResource') for x in e['typed_acquisitions'])
        if slot_key:
            for row in vectors.get(k,set()):wanted[slot_key][(k[1],mode(k),row)]+=1
    return dict(vectors=sum(map(len,vectors.values())),edges=len(vectors),site_masks=comparisons,correlated_edges=sum(len(rows)>1 for rows in vectors.values()),wanted=wanted)

def verify_c(code,wanted):
    actual={}
    for m in PLAN.finditer(code):
        keys=[]
        for raw in m[1].split(','):
            raw=raw.strip();mt=re.fullmatch(r'(UINT64_C\(9223372036854775808\) \| )?(\d+)',raw);assert mt,raw
            keys.append((int(mt[2]),bool(mt[1])))
        n=int(m[2]);assert len(keys)==n
        parse=lambda raw: [int(x.strip()) for x in raw.split(',') if x.strip()]
        flat,origins,modes=parse(m[3]),parse(m[4]),parse(m[5]);nr=int(m[6]);assert len(flat)==n*nr and len(origins)==len(modes)==nr
        assert set(flat)<= {1,2,4};actual[tuple(keys)]=collections.Counter((origins[i],modes[i],tuple(flat[i*n:(i+1)*n])) for i in range(nr))
    assert actual==dict(wanted),(actual,wanted)
    return sum(sum(v.values()) for v in actual.values())

POSITIVES={'return_edges':'0\n0\nreturn edges passed\n','fallthrough_edges':'0\n0\nfallthrough edges passed\n','loop_edges':'0\n'*200+'loop edges passed\n','nested_edges':'0\n'*400+'nested edges passed\n','join_vectors':'0\njoined\n0\njoined\njoin vectors passed\n'}

def main():
    p=argparse.ArgumentParser();p.add_argument('compiler',type=Path);p.add_argument('parent',type=Path);p.add_argument('out',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True);c=a.compiler.resolve();parent=a.parent.resolve()
    os.environ.update(IDIOM_RUNTIME_DIR=str(ROOT/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(ROOT/'stdlib'),ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1')
    flags=['-std=c99','-pedantic-errors','-pthread','-O0','-I',ROOT/'bootstrap/user_runtime']
    san=['-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie']
    fixtures=[HERE/(n+'.idiom') for n in POSITIVES]
    for dirname,names in [('e6_provenance',['chain','conditional','failure','limit_64']),('e6_lexical',['nested_return','loop_transfer','mixed_return','exception_forward','call_exception','empty_outer','late_outer','mixed_frame','typed_issue_forward']),('e6_resource_flow',['loop_break_close','branch_close','branch_read','branch_move_restore']),('e6_buffer',['mixed','failure','branch','stress']),('e6_family',['families','branch','stress']),('e6_contract',['ordered','prefix'])]:
        fixtures.extend(ROOT/'tests'/dirname/(n+'.idiom') for n in names if (ROOT/'tests'/dirname/(n+'.idiom')).exists())
    rows=[];emissions={}
    for f in fixtures:
        name=f'{f.parent.name}-{f.stem}';row=dict(case=name,passed=False)
        try:
            rep=a.out/(name+'.json');code=a.out/(name+'.c');plain=a.out/(name+'.default.c')
            run([c,'semantic','--ownership-required',f,rep]);run([c,'emit','--ownership-required',f,code]);run([c,'emit',f,plain]);assert code.read_bytes()==plain.read_bytes()
            report=json.loads(rep.read_text());r=independently_replay(report,f);wanted=r.pop('wanted');row.update(r);row['emitted_rows']=verify_c(code.read_text(),wanted)
            if f.parent==HERE:
                emissions[f.stem]=code.read_text()
                for cc in ('gcc','clang'):
                    for sanitized in (False,True):
                        exe=a.out/(name+'-'+cc+'-'+str(sanitized));run([cc,*flags,*(san if sanitized else []),code,'-o',exe]);z=run([exe],limited=True);assert z.stdout==POSITIVES[f.stem].encode() and not z.stderr,(f,z.stdout,z.stderr);exe.unlink();row['sanitizer_lanes' if sanitized else 'native_lanes']=row.get('sanitizer_lanes' if sanitized else 'native_lanes',0)+1
            row['passed']=True
        except Exception as e:row['error']=repr(e)
        rows.append(row)
    # Native capacity limit deliberately fails closed, including default admission.
    row=dict(case='vector_limit',passed=False)
    try:
        f=HERE/'vector_limit.idiom';run([parent,'check','--ownership-required',f]);
        for mode in ([],['--ownership-required']):
            out=a.out/('limit-'+str(len(mode))+'.c');z=run([c,'emit',*mode,f,out],expected=2);assert not out.exists() and b'E6R-LIM002' in z.stderr+z.stdout,z
        row['passed']=True
    except Exception as e:row['error']=repr(e)
    rows.append(row)
    # Tampering exercises actual generated C99, not hand-invented contracts.
    try:
        ret=emissions['return_edges'];loop=emissions['loop_edges'];join=emissions['join_vectors']
        transfer=re.compile(r'idiom_issue_restore_edge\(([^,]+), (\d+)\);')
        rm=list(transfer.finditer(ret));lm=list(transfer.finditer(loop));assert len(rm)==len(lm)==2
        replace=lambda s,m,value:s[:m.start()]+value+s[m.end():]
        ret_wrong=replace(ret,rm[0],f'idiom_issue_restore_edge({rm[0][1]}, {rm[1][2]});')
        loop_wrong=replace(loop,lm[0],f'idiom_issue_restore_edge({lm[0][1]}, {lm[1][2]});')
        # Each return path has a different actual state; wrong origin must fail.
        legacy=replace(ret,rm[0],f'idiom_issue_restore({rm[0][1]});')
        plan=PLAN.search(ret);assert plan
        missing=re.sub(r'idiom_issue_resource_exit_plan\([^;]+\);','',ret,count=1)
        bad_mask=ret[:plan.start(3)]+'6,'+ret[plan.start(3)+2:]
        bad_modes=ret[:plan.start(5)]+','.join('1' for _ in range(int(plan[6])))+','+ret[plan.end(5):]
        # At the joined normal edge, valid vectors are (live,closed) and
        # (closed,live). Closing both is not admitted by the exact row set.
        fcall=re.search(r'idiom_file_close_result_scoped\(([^)]+)\)',join);bcall=re.search(r'idiom_buffer_token (\w+) = idiom_buffer_allocate_planned\(',join);assert fcall and bcall
        both=join[:fcall.start()]+f'(idiom_buffer_close_result_scoped({bcall[1]}), '+fcall[0]+')'+join[fcall.end():]
        mutants={'wrong-return-origin':(ret_wrong,'resource exit state not admitted'),'wrong-loop-origin':(loop_wrong,'resource exit state not admitted'),'legacy-nonlocal':(legacy,'missing resource transfer edge'),'missing-exit-schedule':(missing,'missing resource exit schedule'),'non-concrete-mask':(bad_mask,'invalid resource exit state'),'wrong-exit-mode':(bad_modes,'resource exit state not admitted'),'infeasible-joined-vector':(both,'resource exit state not admitted')}
    except Exception as e:
        rows.append(dict(case='tamper-setup',passed=False,error=repr(e)));mutants={}
    for name,(code,msg) in mutants.items():
        for cc in ('gcc','clang'):
            row=dict(case=name+'-'+cc,passed=False)
            try:
                f=a.out/(row['case']+'.c');f.write_text(code);exe=f.with_suffix('.bin');run([cc,*flags,f,'-o',exe]);z=run([exe],expected=70,limited=True);assert msg.encode() in z.stderr,z;exe.unlink();row.update(passed=True,diagnostic=z.stderr.decode().strip(),tamper=1)
            except Exception as e:row['error']=repr(e)
            rows.append(row)
    keys=('vectors','edges','site_masks','correlated_edges','emitted_rows','native_lanes','sanitizer_lanes','tamper')
    summary=dict(cases=len(rows),passed=sum(r['passed'] for r in rows),**{k:sum(r.get(k,0) for r in rows if r['passed']) for k in keys},rows=rows);(a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print({k:v for k,v in summary.items() if k!='rows'});print('failures:',[r for r in rows if not r['passed']]);return int(summary['passed']!=summary['cases'])
if __name__=='__main__':raise SystemExit(main())
