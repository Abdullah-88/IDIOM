"""Native E6A semantic graph regression; no alternative compilation path."""
from __future__ import annotations
import argparse,json,subprocess,tempfile
from pathlib import Path
from .__main__ import ROOT,BS,FLAGS


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();exe=a.compiler.resolve();rows=[]
    def ck(name,got,expected=True):
        ok=got==expected;rows.append(dict(case=name,observed=got,expected=expected,passed=ok));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    def run(*args):
        try:
            q=subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=45);return [q.returncode,q.stdout,q.stderr]
        except subprocess.TimeoutExpired:return [124,'','timeout']
    fixtures={
        'effects':('tests/e5d/effects.idiom',{'leaf':['FirstFailure','SecondFailure'],'relay':['SecondFailure','ThirdFailure'],'main':[]}),
        'recursive':('tests/e6a/recursive.idiom',{'firstCall':['Failure','Secondary'],'secondCall':['Failure','Secondary'],'main':[]}),
        'nested':('tests/e6a/nested.idiom',{'inner':['InnerFailure','OuterFailure'],'main':[]}),
        'escaping':('tests/e6a/escaping.idiom',{'relay':['Failure'],'main':['Failure']}),
        'loops':('tests/e6a/loops.idiom',{'main':[]}),
        'for_loops':('tests/e1b/scorecard.idiom',{'main':[]}),
        'system':('tests/e6a/system_effects.idiom',{'reader':['FileReadFailure'],'writer':['FileWriteFailure'],'envReader':['EnvironmentFailure'],'clockReader':['ClockFailure'],'processRunner':['ProcessFailure'],'main':[]}),
        'handles':('tests/e5e/handles.idiom',{'square':[],'worker':[],'main':[]}),
        'loop_handle':('tests/e5e/loop_handle.idiom',{'worker':[],'main':[]}),
        'unwind_handles':('tests/e6a/unwind_handles.idiom',{'worker':[],'main':['TaskFailure']}),
        'qualified_tasks':('tests/e5e/task_modules/main.idiom',{'compute':[],'main':[]}),
        'worker_effects':('tests/e5d/tasks.idiom',{'square':[],'worker':['BadWorker'],'spinning':[],'main':['TaskFailure']}),
        'generic':('tests/e5e/record_generic.idiom',{'fail':['Failure'],'identity__mono__Detail':[],'main':[]}),
        'module_types':('tests/e5e/separate/main.idiom',None),
        'record':('tests/e5e/record_issue.idiom',{'fail':['Failure'],'main':[]}),
    }
    with tempfile.TemporaryDirectory(prefix='idiom-e6a-') as td:
        w=Path(td);reports={}
        for name,(rel,expected) in fixtures.items():
            src=ROOT/rel;dst=w/f'{name}.json';q=run(exe,'semantic',src,dst);ck(name+' emit',q,[0,'',''])
            if q[0] or not dst.exists():continue
            try:x=json.loads(dst.read_text());reports[name]=x
            except Exception as e:ck(name+' JSON',repr(e),'valid JSON');continue
            ck(name+' format',x['format'],'IDIOM-E6A-SEMANTIC-1')
            if expected is not None:ck(name+' effect summary',{r['name']:sorted(r['escaping_issues']) for r in x['routines']},expected)
            rid={r['id']:r for r in x['routines']};blocks={b['id']:b for b in x['blocks']}
            ids=[*rid,*blocks,*[p['id'] for r in x['routines'] for p in r['parameters']],*[t['id'] for t in x['types']],*[p['id'] for t in x['types'] for p in t['properties']]]
            ck(name+' unique declaration/block identities',len(ids)==len(set(ids)) and len(blocks)==len(x['blocks']))
            ck(name+' complete edge endpoints',all(e['routine'] in rid and (e['from']==-3 or e['from'] in blocks and blocks[e['from']]['routine']==e['routine']) and (e['to'] in (-1,-2) or e['to'] in blocks and blocks[e['to']]['routine']==e['routine']) for e in x['edges']))
            ck(name+' site identities',all(s['block'] in blocks and blocks[s['block']]['routine']==s['routine'] and s['callee'] in {-1,*rid} and s['worker'] in {-1,*rid} for s in x['sites']))
            ck(name+' one entry per routine',all(sum(e['routine']==k and e['kind']=='entry' for e in x['edges'])==1 for k in rid))
            ck(name+' typed exception exits',all(e['issue'] and e['issue'] in rid[e['routine']]['escaping_issues'] for e in x['edges'] if e['to']==-2))
            copy=w/f'{name}-again.json';q=run(exe,'semantic',src,copy);ck(name+' deterministic',q==[0,'',''] and copy.read_bytes()==dst.read_bytes())
            checked=w/f'{name}-checked.json';checked.write_text('KEEP\n');q=run(exe,'semantic','--no-escaping',src,checked)
            escapes=next(r['escaping_issues'] for r in x['routines'] if r['name']=='main')
            if escapes:ck(name+' no-escaping rejection',q==[2,'','IDIOM-S1|E6A-EFFECT001|0|0\n'] and checked.read_text()=='KEEP\n')
            else:ck(name+' no-escaping accepted',q==[0,'',''] and checked.read_bytes()==dst.read_bytes())
        def block(x,k,line):return next(b for b in x['blocks'] if b['kind']==k and b['line']==line)
        if 'effects' in reports:
            x=reports['effects'];call=block(x,'Invoke',14);handler=block(x,'Create',15);e=[(z['issue'],z['to']) for z in x['edges'] if z['from']==call['id'] and z['kind']=='exception-call'];ck('typed catch versus escape',sorted(e),[('FirstFailure',handler['id']),('SecondFailure',-2)])
            call=block(x,'Invoke',19);h1=block(x,'Create',20);h2=block(x,'Create',22);ck('multi-handler dispatch',sorted((z['issue'],z['to']) for z in x['edges'] if z['from']==call['id'] and z['kind']=='exception-call'),[('SecondFailure',h1['id']),('ThirdFailure',h2['id'])])
        if 'recursive' in reports:ck('recursive fixed point takes multiple passes',reports['recursive']['fixed_point_passes']>=3)
        if 'nested' in reports:
            x=reports['nested'];call=block(x,'Invoke',13);inner=block(x,'Create',14);outer=block(x,'Create',16);ck('nearest matching handler',sorted((z['issue'],z['to']) for z in x['edges'] if z['from']==call['id'] and z['kind']=='exception-call'),[('InnerFailure',inner['id']),('OuterFailure',outer['id'])]);ck('raise in handler escapes that handler',any(z['issue']=='OuterFailure' and z['to']==outer['id'] and z['kind']=='exception' for z in x['edges']))
        if 'loops' in reports:
            x=reports['loops'];loop=block(x,'While',4);cont=block(x,'Continue',7);br=block(x,'Break',9);after=block(x,'Show',11);ck('continue targets loop header',any(z['from']==cont['id'] and z['to']==loop['id'] and z['kind']=='Continue' for z in x['edges']));ck('break targets loop successor',any(z['from']==br['id'] and z['to']==after['id'] and z['kind']=='Break' for z in x['edges']))
        if 'for_loops' in reports:
            x=reports['for_loops'];ck('for-loop break and continue',sum(z['kind']=='Break' for z in x['edges'])==1 and sum(z['kind']=='Continue' for z in x['edges'])==1 and sum(z['kind']=='exit-loop' for z in x['edges'])==2)
        if 'handles' in reports:
            x=reports['handles'];ck('three checked resources',len(x['handle_flows']),3);ck('checked handle declaration identity',all(next(b for b in x['blocks'] if b['id']==h['id'])['declared_type']=='task handle' for h in x['handle_flows']));ck('initial absent and join live',all({s['block']:s['before_mask'] for s in h['states']}[h['id']]==1 and {s['block']:s['before_mask'] for s in h['states']}[h['join']]==2 for h in x['handle_flows']));ck('consumed reaches later block',any(s['before_mask']==4 for h in x['handle_flows'] for s in h['states']));ck('worker identities resolved separately',sum(s['worker']>=0 and s['callee']==-1 for s in x['sites']),3)
        if 'loop_handle' in reports:
            x=reports['loop_handle'];h=x['handle_flows'][0];ck('loop scope resets state',next(s['before_mask'] for s in h['states'] if s['block']==h['id']),1)
        if 'unwind_handles' in reports:
            x=reports['unwind_handles'];h=x['handle_flows'][0];ck('exception skips unreachable join',next(s['before_mask'] for s in h['states'] if s['block']==h['join']),0);ck('live handle at raise',any(s['before_mask']==2 for s in h['states']))
        if 'qualified_tasks' in reports:ck('qualified checked handle',len(reports['qualified_tasks']['handle_flows']),1)
        if 'worker_effects' in reports:ck('worker issue does not directly escape parent',next(r['escaping_issues'] for r in reports['worker_effects']['routines'] if r['name']=='main'),['TaskFailure'])
        if 'generic' in reports:
            r=next(r for r in reports['generic']['routines'] if r['name']=='identity__mono__Detail');ck('concrete specialized signature',(r['parameters'][0]['type'],r['result']),('Detail','Detail'))
        if 'module_types' in reports:
            x=reports['module_types'];r=[r for r in x['routines'] if r['name']!='main'];ck('qualified nominal identities',len(r)==2 and len({q['escaping_issues'][0] for q in r})==2 and all('Alpha' in q['name'] or 'Beta' in q['name'] for q in r));ck('qualified main catches both',next(q['escaping_issues'] for q in x['routines'] if q['name']=='main'),[]);ck('distinct payload layouts',len([t for t in x['types'] if 'Detail' in t['name']])==2)
        if 'record' in reports:
            x=reports['record'];d=next(t for t in x['types'] if t['name']=='Detail');ck('typed record properties',{q['name']:q['type'] for q in d['properties']},{'code':'integer','words':'list of string','retry':'boolean'})
        # All failed commands must preserve an existing report, including ordinary validation errors.
        bad=w/'bad.idiom';bad.write_text('module Invalid contains\n    routine main of type action implements\n        show missing\n');out=w/'sentinel.json';out.write_text('KEEP\n');q=run(exe,'semantic',bad,out);ordinary=run(exe,'emit',bad,w/'bad.c');ck('validation gate and diagnostic precedence',q==ordinary and q[0]==2 and out.read_text()=='KEEP\n')
        bad_handle=w/'bad_handle.idiom';bad_handle.write_text((ROOT/'tests/e5e/handles.idiom').read_text().replace('join task second','show second'));q=run(exe,'semantic',bad_handle,out);ck('existing checked handle gate preserved',q[0]==2 and 'E5E-' in q[2] and out.read_text()=='KEEP\n')
        big=w/'large.idiom';big.write_text('module Large contains\n    routine main of type action implements\n'+'        show 1\n'*2500);q=run(exe,'semantic',big,out);ck('bounded report rejects oversized graph',q[0]==2 and 'E6A-LIM001' in q[2] and out.read_text()=='KEEP\n')
        alias=w/'alias.idiom';alias.write_text((ROOT/'tests/e6a/loops.idiom').read_text());raw=alias.read_bytes();q=run(exe,'semantic',alias,alias);ck('source cannot be overwritten',q[0]==2 and alias.read_bytes()==raw)
        # The optional semantic command never executes application code.
        noexec=w/'noexec.idiom';flag=w/'never-created';noexec.write_text('module NoExec contains\n    routine main of type action implements\n        write file at "'+str(flag)+'" containing "wrong"\n');q=run(exe,'semantic',noexec,w/'noexec.json');ck('analysis does not execute program',q==[0,'',''] and not flag.exists())
        # Native execution of several graph fixtures independently checks expected observable behavior.
        for name,stdout in [('recursive','zero\n'),('nested','4\ndone\n'),('loops','1\n3\n4\n'),('unwind_handles','unwind\n')]:
            src=ROOT/fixtures[name][0];c=w/f'{name}.c';q=run(exe,'emit',src,c);ck(name+' C emission',q,[0,'',''])
            if q[0]:continue
            for cc,san in [('gcc',False),('clang',True)]:
                binary=w/f'{name}-{cc}';flags=[*FLAGS,'-O1','-I',str(BS/'user_runtime')]+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else []);q=run(cc,*flags,c,'-o',binary);ck(name+' '+cc+' build',q,[0,'','']);
                if q[0]==0:ck(name+' '+cc+' run',run(binary),[0,stdout,''])
    a.output.write_text(json.dumps(rows,indent=2)+'\n');print('checks',sum(r['passed'] for r in rows),'/',len(rows),flush=True);return int(not all(r['passed'] for r in rows))
if __name__=='__main__':raise SystemExit(main())
