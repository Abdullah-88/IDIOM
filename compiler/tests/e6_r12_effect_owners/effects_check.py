#!/usr/bin/env python3
import argparse,json,os,subprocess,sys
from pathlib import Path
from effect_replay import replay
P=argparse.ArgumentParser();P.add_argument('compiler',type=Path);P.add_argument('output',type=Path);a=P.parse_args();C=a.compiler.resolve();O=a.output.resolve();O.mkdir();ROOT=Path(__file__).resolve().parents[2];os.environ['IDIOM_RUNTIME_DIR']=str(ROOT/'bootstrap/user_runtime');os.environ['IDIOM_STDLIB_DIR']=str(ROOT/'stdlib')
rows=[]
def run(*args,rc=0):
 p=subprocess.run([str(C),*map(str,args)],capture_output=True,timeout=120);assert p.returncode==rc,(args,p.returncode,p.stdout,p.stderr);return p
def test(name,fn):
 try: rows.append(dict(name=name,passed=True,**(fn() or {})))
 except Exception as e: rows.append(dict(name=name,passed=False,error=repr(e)))
 print(rows[-1],flush=True)
for name,src in [('recursive',ROOT/'tests/e6a/recursive.idiom'),('nested',ROOT/'tests/e6a/nested.idiom'),('system',ROOT/'tests/e6a/system_effects.idiom'),('resource',ROOT/'tests/e6_owner_cells/native_scalar.idiom'),('worker',ROOT/'tests/e6a/handles_generic.idiom')]:
 def positive(name=name,src=src):
  graph=O/(name+'.json');contract=O/(name+'.contract');repeat=O/(name+'-repeat.contract');run('semantic',src,graph);res=replay(json.loads(graph.read_text()));run('effects',src,contract);run('effects',src,repeat);assert contract.read_bytes()==repeat.read_bytes();run('check','--effects',contract,src);out=O/(name+'.c');run('emit','--effects',contract,src,out);base=O/(name+'-base.c');run('emit',src,base);assert out.read_bytes()==base.read_bytes();return res
 test(name,positive)
rec=ROOT/'tests/e6a/recursive.idiom'; contract=O/'recursive.contract';base=contract.read_text() if contract.exists() else ''
for name,data,code in [('underdeclared',base.replace('firstCall Failure Secondary','firstCall Failure'),'E6A-CONTRACT001'),('missing-row',base.replace('routine main\n',''),'E6A-CONTRACT002'),('duplicate-row',base+'routine main\n','E6A-CONTRACT002'),('unknown-routine',base+'routine nonexistent\n','E6A-CONTRACT002'),('duplicate-issue',base.replace('firstCall Failure Secondary','firstCall Failure Failure Secondary'),'E6A-CONTRACT002'),('bad-header',base.replace('CONTRACT-1','CONTRACT-9'),'E6A-CONTRACT002'),('nul',base+'\0','E6A-CONTRACT002'),('missing-newline',base.rstrip('\n'),'E6A-CONTRACT002')]:
 def negative(name=name,data=data,code=code):
  p=O/(name+'.contract');p.write_text(data);out=O/(name+'.c');out.write_text('KEEP\n');r=run('emit','--effects',p,rec,out,rc=2);assert code.encode() in r.stderr and out.read_text()=='KEEP\n';return {}
 test(name,negative)
def upper():
 p=O/'upper.contract';p.write_text(base.replace('routine main\n','routine main Failure Secondary\n'));run('check','--effects',p,rec);run('run','--effects',p,rec);out=O/'program';run('build','--effects',p,rec,'-o',out);assert subprocess.check_output([out])==b'zero\n'
test('upper-bound-and-build-run',upper)
def strict():
 src=ROOT/'tests/e6_owner_cells/native_scalar.idiom';run('check','--effects',O/'resource.contract','--ownership-required',src)
test('combine-ownership',strict)
def alias():
 p=O/'alias.contract';p.write_text(base);r=run('emit','--effects',p,rec,p,rc=2);assert b'S1-CLI002' in r.stderr and p.read_text()==base
test('contract-output-alias',alias)
def special():
 p=O/'symlink.contract';p.symlink_to(contract);r=run('check','--effects',p,rec,rc=3);assert b'E6A-CONTRACT004' in r.stderr
 q=O/'fifo';os.mkfifo(q);r=run('check','--effects',q,rec,rc=2);assert b'E6A-CONTRACT002' in r.stderr
test('symlink-fifo',special)
def module():
 d=O/'modules';d.mkdir();(d/'Provider.idiom').write_text('''module Provider contains
    export Failure
    export work
    issue Failure carries
        property message of type integer
    routine work of type action taking n of type integer implements
        raise Failure taking n
''');src=d/'main.idiom';src.write_text('''module App contains
    import Failure from Provider
    import work from Provider
    routine main of type action implements
        attempt
            perform work taking 42
        recover taking err of type Failure then
            show message from err
''');p=d/'contract';g=d/'graph';run('effects',src,p);run('semantic',src,g);res=replay(json.loads(g.read_text()));assert run('run','--effects',p,src).stdout==b'42\n';return res
test('imported-checked-effect',module)
(O/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');sys.exit(not all(x['passed'] for x in rows))
