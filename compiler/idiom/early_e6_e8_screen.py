"""Native-backed regression screen for early E6–E8 tooling."""
from __future__ import annotations
import argparse, copy, hashlib, io, json, os, shutil, stat, subprocess, sys, tempfile, warnings, zipfile
from pathlib import Path
from .__main__ import ROOT, select, sha
from .semantic_audit import audit
from .interface_diff import compare
from .editor_server import send, read_message, position, diagnose
from .release_verify import verify

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--build',type=Path,default=ROOT/'build/native');a=p.parse_args();rows=[]
    def ck(name,ok,detail=None):
        rows.append({'case':name,'passed':bool(ok),'detail':detail});print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    def reject(name,fn):
        try:fn()
        except (ValueError,KeyError,TypeError,IndexError,zipfile.BadZipFile):ck(name,True)
        else:ck(name,False)
    def run(*cmd):return subprocess.run(list(map(str,cmd)),capture_output=True,timeout=45,env=dict(os.environ,IDIOM_STDLIB_DIR=str(ROOT/'stdlib')))
    with tempfile.TemporaryDirectory(prefix='early-e6-e8-') as td:
        w=Path(td)
        for cc in ('gcc','clang'):
            exe,receipt=select(a.build,cc);ck(cc+' pinned native receipt',True,sha(exe))
            fixtures=sorted((ROOT/'tests/e6a').glob('*.idiom'))+sorted((ROOT/'tests/e6b').glob('*.idiom'))+sorted(x for x in (ROOT/'tests/e6b_recovery').glob('*.idiom') if not x.name.startswith('negative_'))+[ROOT/'tests/e6b_completion/exception_order.idiom',ROOT/'tests/e5e/separate/main.idiom',ROOT/'tests/e5e/task_modules/main.idiom',ROOT/'tests/e2_recursive_r4e/mixed.idiom',ROOT/'tests/e2_recursive_r4e/mutual.idiom',ROOT/'tests/e2_recursive_r4e/modules/main.idiom']
            reports={}
            for i,src in enumerate(fixtures):
                out=w/f'{cc}-{i}.json';r=run(exe,'semantic','--expressions',src,out); name=str(src.relative_to(ROOT))
                if r.returncode:ck(cc+' report '+name,False,r.stderr.decode());continue
                x=json.loads(out.read_text());reports[src.stem]=x
                try:detail=audit(x);ck(cc+' audit '+name,True,detail)
                except (ValueError,KeyError,TypeError) as e:ck(cc+' audit '+name,False,str(e))
            base=reports['exception_order']
            mutations=[('duplicate expression',lambda x:x['expressions'].append(copy.deepcopy(x['expressions'][0]))),('dangling operand',lambda x:x['expressions'][0]['children'].append(999999)),('bad binding',lambda x:next(e for e in x['expressions'] if e['kind']=='Name').update(binding=999999)),('missing entry',lambda x:x['operation_cfg']['statement_entries'].pop()),('foreign endpoint',lambda x:x['operation_cfg']['edges'][0].update(to=999999)),('dropped normal edge',lambda x:x['operation_cfg']['edges'].remove(next(e for e in x['operation_cfg']['edges'] if e['from']==-3))),('dropped exception',lambda x:x['operation_cfg']['edges'].remove(next(e for e in x['operation_cfg']['edges'] if e['issue']))),('bad state',lambda x:x['value_flows'][0]['states'][0].update(before_mask=8)),('unlinked gated',lambda x:x['operation_cfg']['unlinked_expressions'].append(x['expressions'][0]['id']))]
            for label,mut in mutations:
                x=copy.deepcopy(base);mut(x);reject(cc+' corrupted report '+label,lambda:audit(x))
            x=copy.deepcopy(reports['loan_exit']);x['lexical_loans'][0]['exit_edges']=[99999];reject(cc+' corrupted loan exit',lambda:audit(x))
            mod=w/(cc+'-module');shutil.copytree(ROOT/'tests/e3d/separate/src',mod);entry=mod/'main.idiom';alpha=mod/'Alpha.idiom';original=alpha.read_text()
            def interface():
                q=run(exe,'typed-interfaces',entry)
                if q.returncode:raise RuntimeError(q.stderr.decode())
                return json.loads(q.stdout)
            old=interface();ck(cc+' identical interface',compare(old,old)['changes']==[])
            alpha.write_text(original.replace('give back n plus 1','give back n plus 2'));new=interface();r=compare(old,new);ck(cc+' native source-only change',not r['interface_changed'] and r['changes']==[{'module':'Alpha','kind':'source-only'}],r)
            alpha.write_text(original.replace('export label','export label\n    export helper'));r=compare(old,interface());ck(cc+' native exported helper addition',r['interface_changed'] and any(c.get('export')=='routine:helper' and c['kind']=='added' for c in r['changes']),r)
            alpha.write_text(original);x=copy.deepcopy(old);x['modules'][0]['exports'][0]['signature']['result']={'name':'string','element':None};ck(cc+' signature drift',compare(old,x)['interface_changed']);x=copy.deepcopy(old);x['modules'][0]['exports'].append(x['modules'][0]['exports'][0]);reject(cc+' duplicate export',lambda:compare(old,x))
            # Actual stdio LSP transport, saved/dirty lifecycle and no execution.
            bad=w/f'{cc} invalid file.idiom';bad_text='module Bad contains\n    routine main of type action implements\n        show missing\n';bad.write_text(bad_text);uri=bad.as_uri();valid='module Good contains\n    routine main of type action implements\n        show 1\n'; marker=w/f'{cc}-must-not-exist';noexec=w/f'{cc}-noexec.idiom';noexec_text=f'module NoExec contains\n    routine main of type action implements\n        write file at "{marker}" containing "wrong"\n';noexec.write_text(noexec_text)
            messages=[{'id':1,'method':'initialize','params':{}},{'method':'initialized'},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':uri,'text':bad_text,'version':1}}},{'method':'textDocument/didChange','params':{'textDocument':{'uri':uri,'version':2},'contentChanges':[{'text':valid}]}},{'method':'textDocument/didSave','params':{'textDocument':{'uri':uri},'text':valid}},{'method':'textDocument/didClose','params':{'textDocument':{'uri':uri}}},{'method':'textDocument/didOpen','params':{'textDocument':{'uri':noexec.as_uri(),'text':noexec_text,'version':1}}},{'id':2,'method':'textDocument/hover','params':{}},{'id':3,'method':'shutdown'},{'method':'exit'}]
            buf=io.BytesIO()
            for m in messages:send(buf,{'jsonrpc':'2.0',**m})
            q=subprocess.run([sys.executable,'-m','idiom.editor_server','--build',str(a.build.resolve()),'--compiler',cc],cwd=ROOT,input=buf.getvalue(),capture_output=True,timeout=45);ck(cc+' LSP transport process',q.returncode==0,q.stderr.decode());responses=[];buf=io.BytesIO(q.stdout)
            while (r:=read_message(buf)) is not None:responses.append(r)
            pubs=[r['params'] for r in responses if r.get('method')=='textDocument/publishDiagnostics'];ck(cc+' LSP initialized',responses[0]['result']['capabilities']['positionEncoding']=='utf-16');ck(cc+' saved diagnostic',len(pubs[0]['diagnostics'])==1 and pubs[0]['diagnostics'][0]['code'].startswith('S0-') and pubs[0]['diagnostics'][0]['range']['start']['line']==2,pubs[0]);ck(cc+' stale/dirty/closed cleared',all(not v['diagnostics'] for v in pubs[1:4]));ck(cc+' native check does not execute',not marker.exists() and not pubs[4]['diagnostics']);ck(cc+' malformed hover request',next(r for r in responses if r.get('id')==2)['error']['code']==-32602);ck(cc+' sources unchanged',bad.read_text()==bad_text and noexec.read_text()==noexec_text)
            # Confirm actual compiler scalar column, not just the conversion helper.
            unicode_source=w/f'{cc}-unicode.idiom';text='module Unicode contains\n    routine main of type action implements\n        show "é😀" plus missing\n';unicode_source.write_text(text);d=diagnose(exe,unicode_source,text);ck(cc+' native Unicode scalar to UTF16',len(d)==1 and d[0]['range']['start']=={'line':2,'character':24},d)
            bad.write_text(valid);ck(cc+' newly saved valid source clears error',diagnose(exe,bad,valid)==[])
            alpha.write_text(original.replace('give back n plus 1','give back missing'));d=diagnose(exe,entry,entry.read_text());ck(cc+' dependency error not mapped to invented local span',len(d)==1 and d[0]['range']['start']=={'line':0,'character':0} and 'Alpha.idiom' in d[0]['message'],d);alpha.write_text(original)
        ck('UTF16 scalar-column conversion',position('aé😀z',1,4)=={'line':0,'character':4})
        # Release manifest controls, including internally consistent malicious names.
        zpath=w/'release.zip';payload=b'example';h=hashlib.sha256(payload).hexdigest();manifest=(h+'  source.idiom\n').encode()
        def zipcase(items):
            with warnings.catch_warnings():
                warnings.simplefilter('ignore');
                with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
                    for n,data in items:z.writestr(n,data)
        good=[('source.idiom',payload),('SHA256SUMS',manifest)];zipcase(good);ck('release valid manifest and external pin',verify(zpath,sha(zpath))['payloads']==1);reject('release wrong external hash',lambda:verify(zpath,'0'*64))
        for label,items in [('tampered payload',[('source.idiom',b'other'),good[1]]),('unlisted member',good+[('other',b'x')]),('missing member',[good[1]]),('duplicate member',good+[good[0]]),('case alias',good+[('SOURCE.IDIOM',payload)]),('traversal',good+[('../evil',b'x')]),('absolute',good+[('/evil',b'x')]),('backslash',good+[('a\\b',b'x')]),('reserved name',good+[('CON.txt',b'x')]),('file directory collision',good+[('source.idiom/a',b'x')]),('duplicate manifest',[good[0],('SHA256SUMS',manifest*2)]),('malformed manifest',[good[0],('SHA256SUMS',b'wrong')])]:
            zipcase(items);reject('release '+label,lambda:verify(zpath))
        sym=zipfile.ZipInfo('link');sym.create_system=3;sym.external_attr=(stat.S_IFLNK|0o777)<<16;zipcase(good+[(sym,b'target')]);reject('release symbolic link',lambda:verify(zpath))
    result={'checks':len(rows),'passed':sum(r['passed'] for r in rows),'rows':rows};a.output.write_text(json.dumps(result,indent=2)+'\n');print(result['passed'],result['checks']);return int(result['passed']!=result['checks'])
if __name__=='__main__':raise SystemExit(main())
