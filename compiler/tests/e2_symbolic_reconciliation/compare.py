#!/usr/bin/env python3
"""Differential E2 probes: a recovered binary is an oracle, NOT matching source.
The current compiler's failure is reported, never treated as conformance.
An older executable accepting a probe is also required to execute strict C99.
"""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--current',type=Path,required=True);p.add_argument('--reference',type=Path,required=True);p.add_argument('--reference-runtime',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();here=Path(__file__).resolve().parent;root=here.parents[1];rows=[]
expected={'wrap':'41\n','absent':'absent\n','match':'42\n9\n','record':'managed\n'}
for name,wanted in expected.items():
    row={'probe':name,'expected_output':wanted}
    for role,compiler,runtime in [('current',a.current.resolve(),root/'bootstrap/user_runtime'),('reference',a.reference.resolve(),a.reference_runtime.resolve())]:
        with tempfile.TemporaryDirectory() as d:
            w=Path(d);out=w/'program.c';exe=w/'program';out.write_text('KEEP\n')
            q=subprocess.run([str(compiler),'emit',str(here/(name+'.idiom')),str(out)],capture_output=True,text=True,timeout=120)
            r={'emit_exit':q.returncode,'diagnostic':q.stderr,'preserved_output_on_rejection':out.read_text()=='KEEP\n' if q.returncode else None,'executed_correctly':False}
            if q.returncode==0:
                c=subprocess.run(['gcc','-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-I',str(runtime),str(out),'-o',str(exe)],capture_output=True,text=True,timeout=90);r['build_exit']=c.returncode;r['build_stderr']=c.stderr
                if c.returncode==0:
                    z=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30);r.update(run_exit=z.returncode,stdout=z.stdout,stderr=z.stderr,executed_correctly=(z.returncode==0 and z.stdout==wanted and not z.stderr))
            row[role]=r
    rows.append(row);print(name, 'current',row['current']['executed_correctly'],'reference',row['reference']['executed_correctly'],flush=True)
a.output.write_text(json.dumps(rows,indent=2)+'\n')
