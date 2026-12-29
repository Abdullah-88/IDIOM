"""Validate the narrowly authorized E2-R1 historical behavior change.
Does not rewrite the raw comparison results or historical reference oracle.
"""
import argparse, json, subprocess, tempfile
from pathlib import Path
from .__main__ import ROOT
from .e6b_completion_screen import validate_graph

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True);p.add_argument('--parent',type=Path,required=True);p.add_argument('--raw',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    raw=json.loads(a.raw.read_text());expected='examples/s02negative/26_cycle_through_list.idiom';bad=[x for x in raw['results'] if not x['pass']]
    assert raw['cases']==553 and raw['passed']==552 and raw['accepted']==273 and raw['enforced']==90
    assert len(bad)==1 and bad[0]['case']==expected and bad[0]['parent_exit']==2 and bad[0]['candidate_exit']==0,bad
    src=ROOT/expected
    with tempfile.TemporaryDirectory() as td:
        w=Path(td);c=w/'out.c';graph=w/'graph.json';old=w/'old.c';exe=a.compiler.resolve();parent=a.parent.resolve()
        q=subprocess.run([parent,'emit',src,old],capture_output=True,text=True,timeout=40);assert (q.returncode,q.stdout,q.stderr)==(2,'','IDIOM-S1|S0-T012|2|5\n') and not old.exists()
        q=subprocess.run([exe,'emit',src,c],capture_output=True,text=True,timeout=40);assert (q.returncode,q.stdout,q.stderr)==(0,'','') and c.is_file()
        q=subprocess.run([exe,'semantic','--expressions',src,graph],capture_output=True,text=True,timeout=40);assert (q.returncode,q.stdout,q.stderr)==(0,'','')
        stats=validate_graph(json.loads(graph.read_text()))
    a.output.write_text(json.dumps({'raw_parity':552,'total':553,'intentional_changes':[{'case':expected,'old_diagnostic':'S0-T012','new_status':'accepted','graph':stats}], 'unexplained_differences':0},indent=2)+'\n');print('552 exact comparisons; one independently checked E2-R1 acceptance change; zero unexplained differences')
if __name__=='__main__':main()
