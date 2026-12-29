"""Full historical language corpus: native decisions, strict C99 and execution.
Only bundled, repository-owned sources are executed; Python is a test oracle only.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse, hashlib, json, os, subprocess, tempfile, time
from test_oracle.stage1.bootstrap_reference import compile_bytes, Rejection
from .__main__ import ROOT, BS, FLAGS

def corpus():
    cases={}
    for p in sorted((ROOT/'examples').rglob('EXPECTED*.json')):
        data=json.loads(p.read_text())
        if 'cases' in data:
            for row in data['cases']:cases[row['file']]=dict(row,kind='positive')
        else:
            for name,value in data.items():
                name=name if name.startswith('examples/') else str((p.parent/name).relative_to(ROOT))
                cases[name]=dict(value,kind='trap') if isinstance(value,dict) else {'kind':'negative','code':value}
    # Documented reclassification by S05B; preserve original source and historical oracle.
    cases['examples/s02negative/35_borrow_deferred.idiom']={'kind':'positive','stdout':'1\n','exit_code':0,'note':'S05B reclassification'}
    # E4A implements Boolean assertions; preserve the original source and oracle result.
    cases['examples/negative/19_unsupported_contract_verify.idiom']={'kind':'positive','stdout':'','exit_code':0,'note':'E4A verified Boolean assertion'}
    # S04 introduced generics; native protocol rejects CRLF before parsing.
    cases['examples/negative/36_type_parameter_deferred.idiom']={'kind':'positive','stdout':'x\n','exit_code':0,'note':'S04/S05 generic support supersedes historical deferral'}
    cases['examples/s04negative/50_module_defines_crlf.idiom']={'kind':'negative','code':'S1-FMT001','note':'raw-byte native framing takes precedence over parser diagnostic'}
    cases['examples/s03bpositive/03_buffer_reuse.idiom']={'kind':'positive','stdout':'120\n','exit_code':0,'args':['payload.txt'],'files':{'payload.txt':'abc123'*170}}
    for p in sorted((ROOT/'examples').rglob('*.idiom')):
        cases.setdefault(str(p.relative_to(ROOT)),{'kind':'differential'})
    for d in ('attachments','scoped','b1'):
        for p in sorted((ROOT/'tests/cases'/d).glob('*.idiom')):cases[str(p.relative_to(ROOT))]={'kind':'differential'}
    return sorted(cases.items())

def call(cmd,cwd,san=False,timeout=25):
    # prlimit is an ordinary Linux wrapper, avoiding preexec_fn in worker threads.
    limits=['prlimit','--cpu=25:26','--fsize=16777216:16777216','--core=0:0','--stack=8388608:8388608']
    if not san:limits+=['--as=1073741824:1073741824']
    q=subprocess.run([*limits,'--',*map(str,cmd)],cwd=cwd,capture_output=True,timeout=timeout,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))
    return {'exit':q.returncode,'stdout':q.stdout.decode('utf8','replace'),'stderr':q.stderr.decode('utf8','replace')}

def sha(data):return hashlib.sha256(data).hexdigest()
def setup_files(d,meta):
    for name,content in meta.get('files',{}).items():
        p=d/name;assert p.resolve().is_relative_to(d);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content.encode())
    for name,content in meta.get('binary_files',{}).items():
        p=d/name;assert p.resolve().is_relative_to(d);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(bytes(content))
def execute(exe,d,meta,san=False):
    d.mkdir();setup_files(d,meta);r=call([exe,*meta.get('args',[])],d,san=san,timeout=20);r['files']={name:(d/name).read_bytes().decode('utf8','replace') if (d/name).is_file() else None for name in meta.get('expected_files',{})};return r

def one(item,compiler):
    name,meta=item;raw=(ROOT/name).read_bytes();r={'case':name,'kind':meta['kind'],'source_sha256':sha(raw)}
    try:
        try:ref=compile_bytes(raw);ref_diag='';ref_exit=0
        except Rejection as e:ref=b'KEEP\n';ref_diag=e.diagnostic().decode();ref_exit=2
        with tempfile.TemporaryDirectory(prefix='idiom-language-') as td:
            w=Path(td);src=w/'input.idiom';src.write_bytes(raw);c=w/'native.c';c.write_bytes(b'KEEP\n');q=call([compiler,src,c],w);data=c.read_bytes() if c.exists() else b'';r.update(native=q,reference_exit=ref_exit,reference_diagnostic=ref_diag,reference_sha256=sha(ref),native_sha256=sha(data));r['decision_match']=q['exit']==ref_exit and q['stderr']==ref_diag and not q['stdout'];r['exact']=r['decision_match'] and data==ref
            if meta['kind']=='negative':r['historical_match']=q['exit']==2 and len(q['stderr'].split('|'))>1 and q['stderr'].split('|')[1]==meta['code']
            elif meta['kind'] in ('positive','trap'):r['historical_match']=q['exit']==0
            # E1 intentionally extends the historical oracle's Boolean-list grammar.
            # Keep the old oracle result visible; validate the two affected cases
            # against explicit independent runtime / diagnostic expectations.
            # E1B parses interpolation and diagnoses the missing name, not a
            # syntax error at the formerly unsupported interpolation expression.
            if name=='examples/negative/20_unsupported_match.idiom':
                r['sentinel_preserved']=data==b'KEEP\n'
                r['e1_expected_match']=q=={'exit':2,'stdout':'','stderr':'IDIOM-S1|S0-P004|6|9\n'} and r['sentinel_preserved']
                r['historical_match']=r['e1_expected_match']
                return r
            if name=='examples/negative/10_bad_interpolation.idiom':
                r['sentinel_preserved']=data==b'KEEP\n'
                r['previous_historical_match']=r['historical_match']
                r['e1_expected_match']=q=={'exit':2,'stdout':'','stderr':'IDIOM-S1|S0-T003|3|14\n'} and r['sentinel_preserved']
                r['historical_match']=r['e1_expected_match']
                return r
            if name=='tests/cases/attachments/scalar_boolean_bad.idiom':
                r['sentinel_preserved']=data==b'KEEP\n'
                r['e1_expected_match']=q=={'exit':2,'stdout':'','stderr':'IDIOM-S1|S0-T004|3|50\n'} and r['sentinel_preserved']
                return r
            if name in ('tests/cases/attachments/scalar_boolean.idiom','examples/negative/19_unsupported_contract_verify.idiom'):
                expected_stdout='true\n' if name.endswith('scalar_boolean.idiom') else ''
                r['builds']={};r['runs']={}
                for label,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:
                    if q['exit'] or not c.is_file():continue
                    exe=w/label;f=[*FLAGS,'-O0','-I',str(BS/'user_runtime')]+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                    build=call([cc,*f,c,'-o',exe],w);r['builds'][label]=build
                    if build['exit']==0:r['runs'][label]=execute(exe,w/(label+'-run'),{},san)
                r['strict_build_match']=len(r['builds'])==3 and all(v=={'exit':0,'stdout':'','stderr':''} for v in r['builds'].values())
                r['runtime_match']=len(r['runs'])==3 and all(v=={'exit':0,'stdout':expected_stdout,'stderr':'','files':{}} for v in r['runs'].values())
                r['e1_expected_match']=q=={'exit':0,'stdout':'','stderr':''} and r['strict_build_match'] and r['runtime_match']
                return r
            # E2-R1 explicitly reclassifies this historical self-list case.
            # Preserve raw reference/decision results; verify the new language contract independently.
            if name=='examples/s02negative/26_cycle_through_list.idiom':
                r['previous_historical_match']=r['historical_match']
                r['builds']={};r['runs']={}
                for label,cc,san in [('gcc','gcc',False),('clang','clang',False),('san','clang',True)]:
                    if q['exit'] or not c.is_file():continue
                    exe=w/label;f=[*FLAGS,'-O0','-I',str(BS/'user_runtime')]+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else [])
                    r['builds'][label]=call([cc,*f,c,'-o',exe],w)
                    if r['builds'][label]['exit']==0:r['runs'][label]=execute(exe,w/(label+'-run'),{},san)
                r['strict_build_match']=len(r['builds'])==3 and all(v=={'exit':0,'stdout':'','stderr':''} for v in r['builds'].values())
                r['runtime_match']=len(r['runs'])==3 and all(v=={'exit':0,'stdout':'1\n','stderr':'','files':{}} for v in r['runs'].values())
                r['e2_expected_match']=q=={'exit':0,'stdout':'','stderr':''} and r['strict_build_match'] and r['runtime_match']
                r['historical_match']=r['e2_expected_match']
                return r
            if q['exit']!=0:
                r['sentinel_preserved']=data==b'KEEP\n';return r
            if ref_exit!=0:return r
            # For accepted cases without historical file setup, do not execute unconfigured I/O.
            # All pinned positive/trap cases have explicit args/files where required.
            is_unconfigured=meta['kind']=='differential' and any(x in raw for x in (b'read file',b'write file',b'argument at index',b'number of arguments',b'file exists'))
            builds={};runs={};ref_c=w/'reference.c';ref_c.write_bytes(ref)
            for label,cc,code,san in [('gcc','gcc',c,False),('clang','clang',c,False),('reference','gcc',ref_c,False),('san','clang',c,True)]:
                if san and (meta['kind']=='trap' or is_unconfigured):continue
                exe=w/label;f=[*FLAGS,'-O0','-I',str(BS/'user_runtime')]+(['-fsanitize=address,undefined','-fno-omit-frame-pointer'] if san else []);b=call([cc,*f,code,'-o',exe],w);builds[label]=b
                if b['exit']==0 and not is_unconfigured:runs[label]=execute(exe,w/(label+'-run'),meta,san)
            r['builds']=builds;r['strict_build_match']=all(b['exit']==0 and not b['stdout'] and not b['stderr'] for b in builds.values());r['runs']=runs
            if not is_unconfigured and 'reference' in runs:
                expected=runs['reference'];r['runtime_match']=all(v==expected for v in runs.values()) and len(runs)==len(builds)
                if meta['kind'] in ('positive','trap'):
                    target={'exit':meta['exit_code'],'stdout':meta.get('stdout',''),'stderr':meta.get('stderr',''),'files':meta.get('expected_files',{})}
                    r['historical_match']=all(v==target for v in runs.values()) and len(runs)==len(builds)
            return r
    except Exception as e:r['error']=repr(e);return r

def screen(compiler,out,workers):
    rows=[];cases=corpus();start=time.monotonic();print('Cases',len(cases),flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for r in pool.map(lambda item:one(item,compiler),cases):
            rows.append(r)
            if len(rows)%20==0 or len(rows)==len(cases):
                out.write_text(json.dumps(rows,indent=2,ensure_ascii=False)+'\n');print(len(rows),sum(x.get('decision_match',False) for x in rows),sum(x.get('runtime_match',False) for x in rows),flush=True)
    print('Seconds',time.monotonic()-start,flush=True)
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--workers',type=int,default=3);a=p.parse_args();rows=screen(a.compiler.resolve(),a.output,a.workers);bad=[x['case'] for x in rows if 'error' in x or not x.get('e2_expected_match',x.get('e1_expected_match',x.get('decision_match',False))) or not x.get('strict_build_match',True) or not x.get('runtime_match',True) or not x.get('historical_match',True) or not x.get('sentinel_preserved',True)];print('Exceptions',bad,flush=True);return bool(bad)
if __name__=='__main__':raise SystemExit(main())
