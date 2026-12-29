"""Qualify the bounded developer separate-object backend, not the production compiler."""
import argparse, json, os, shutil, subprocess, tempfile
from pathlib import Path
from idiom.e3d_separate import build, stub_source
ROOT=Path(__file__).resolve().parent

def main():
 p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();rows=[]
 def ck(name,condition):
  rows.append({'case':name,'passed':bool(condition)});print(name,bool(condition),flush=True)
 def run(args):return subprocess.run(list(map(str,args)),capture_output=True,timeout=90,env={**os.environ,'ASAN_OPTIONS':'detect_leaks=1:halt_on_error=1','UBSAN_OPTIONS':'halt_on_error=1'})
 def output(d,expect):
  r=run([d/'program']);return (r.returncode,r.stdout,r.stderr)==(0,expect,b'')
 with tempfile.TemporaryDirectory() as tmp:
  w=Path(tmp);src=w/'src';src.mkdir();shutil.copy2(ROOT/'Shapes.idiom',src);shutil.copy2(ROOT/'main.idiom',src);entry=src/'main.idiom';lib=src/'Shapes.idiom';cache=w/'cache';orig=lib.read_text();expected=b'42\nhello\n';compiler=a.compiler.resolve()
  try:
   first=w/'first';r=build(compiler,entry,first,cache,'gcc',False);ck('nested records linked GCC',output(first,expected));ck('three independent objects',len(r['stages'])==3 and all(not x['cache_hit'] for x in r['stages']));q=run(['nm','-u',first/'application/module.o']);ck('consumer references exported native routine',q.returncode==0 and b'U idiom_e3d_export_6_Shapes_makeOuter' in q.stdout)
   q=run([compiler,'run',entry]);ck('whole-program parity',(q.returncode,q.stdout,q.stderr)==(0,expected,b''))
   again=w/'again';t=build(compiler,entry,again,cache,'gcc',False);ck('cache reuse',all(x['cache_hit'] for x in t['stages']) and output(again,expected))
   lib.write_text(orig.replace('tag as "hello"','tag as "world"'));body=w/'body';t=build(compiler,entry,body,cache,'gcc',False);ck('body change rebuilds producer only',{x['stage']:x['cache_hit'] for x in t['stages']}=={'runtime':True,'leaf:Shapes':False,'application':True} and output(body,b'42\nworld\n'))
   lib.write_text(orig.replace('property tag of type string','property tag of type string\n        property flag of type boolean').replace('tag as "hello"','tag as "hello"\n                flag as true'));layout=w/'layout';t=build(compiler,entry,layout,cache,'gcc',False);ck('nested layout change invalidates consumer',{x['stage']:x['cache_hit'] for x in t['stages']}=={'runtime':True,'leaf:Shapes':False,'application':False} and output(layout,expected))
   lib.write_text(orig);san=w/'san';build(compiler,entry,san,None,'clang',True);ck('Clang ASan and UBSan nested record cross-object return',output(san,expected))
   opt=w/'opt';t=build(compiler,entry,opt,cache,'gcc',False,'2');ck('optimized independent objects use distinct cache keys',all(not x['cache_hit'] for x in t['stages']) and output(opt,expected));ck('optimization flag recorded', '-O2' in t['inputs']['flags'])
   opt2=w/'opt2';t=build(compiler,entry,opt2,cache,'gcc',False,'2');ck('optimized objects independently reusable',all(x['cache_hit'] for x in t['stages']) and output(opt2,expected))
  except Exception as e:rows.append({'case':'unexpected build exception','passed':False,'error':repr(e)})
  # Pure interface tests verify that cyclic/foreign layout contracts fail closed.
  def rec(n,target):return {'name':n,'identity':n,'category':'blueprint','signature':{'type_parameter':'null','properties':[{'name':'member','type':{'name':target,'element':None}}]}}
  routine={'name':'f','identity':'f','category':'routine','signature':{'type_parameter':'null','bound':'null','kind':'calculation','parameters':[],'result':{'name':'integer','element':None}}}
  for name,rs in [('cycle',[rec('A','B'),rec('B','A')]),('foreign',[rec('A','External')])]:
   try:stub_source({'module':'M','exports':rs+[routine]});rejected=False
   except ValueError:rejected=True
   ck(name+' layout rejected',rejected)
 a.output.write_text(json.dumps({'total':len(rows),'passed':sum(x['passed'] for x in rows),'rows':rows},indent=2)+'\n');return int(not all(x['passed'] for x in rows))
if __name__=='__main__':raise SystemExit(main())
