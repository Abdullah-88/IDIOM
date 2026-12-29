#!/usr/bin/env python3
"""Compare build and process costs on deterministic CPU and task examples."""
import argparse,hashlib,json,os,platform,statistics,subprocess,tempfile,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--runs',type=int,default=9)
    args=parser.parse_args()
    if not 3<=args.runs<=100:parser.error('choose 3 to 100 runs')
    compiler=args.compiler.resolve()
    env=dict(os.environ,IDIOM_RUNTIME_DIR=str(root/'bootstrap/user_runtime'),IDIOM_STDLIB_DIR=str(root/'stdlib'))
    cc=env.get('IDIOM_CC','gcc')
    result=dict(compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
                cc=subprocess.check_output([cc,'--version'],text=True).splitlines()[0],
                system=platform.platform(),runs=args.runs,rows=[])
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td);cpu=folder/'sum.idiom'
        cpu.write_text("""module Accumulate contains
    routine main of type action implements
        create mutable total of type integer set to 0
        create mutable i of type integer set to number of arguments
        while i less than 1000000 loop
            set total to total plus i
            set i to i plus 1
        show total
""")
        for name,path,expected in [('sum',cpu,b'499999500000\n'),('list',root/'tests/r61/list.idiom',b'[6]\n[6, 7]\n'*2)]:
            for opt in ('-O0','-Og','-O2','-O3','-Os'):
                binary=folder/(name+opt)
                start=time.perf_counter_ns()
                subprocess.run([compiler,'build',path,'-o',binary],check=True,env={**env,'IDIOM_OPT':opt},timeout=60)
                build=(time.perf_counter_ns()-start)/1e6
                samples=[]
                for i in range(args.runs+1):
                    start=time.perf_counter_ns()
                    value=subprocess.check_output([binary],timeout=10)
                    elapsed=(time.perf_counter_ns()-start)/1e6
                    if value!=expected:raise ValueError((name,opt,value))
                    if i:samples.append(elapsed)
                result['rows'].append(dict(case=name,opt=opt,build_ms=build,bytes=binary.stat().st_size,
                                      median_process_ms=statistics.median(samples),samples_ms=samples,passed=True))
    with args.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
if __name__=='__main__':main()
