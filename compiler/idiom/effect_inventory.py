"""Experimental conservative recoverable-issue inventory over native C emission.

This is NOT the checked IDIOM semantic effect system. It overapproximates
reachable raises, even when a handler catches them. Fatal traps, resource
and ownership effects and cross-task effects are outside this projection.
It is useful for planning a future AST-based exceptional CFG analysis.
"""
from __future__ import annotations
import argparse, json, subprocess, tempfile, hashlib, re
from pathlib import Path
from .e3d_separate import FUNC, C_TOKEN, ISSUE_OPERAND

RAISES = {'idiom_issue_raise', 'idiom_issue_raise_int', 'idiom_issue_raise_bool', 'idiom_issue_raise_box'}
HANDLERS = {'idiom_issue_take', 'idiom_issue_take_int', 'idiom_issue_take_bool', 'idiom_issue_take_box', 'idiom_issue_matches'}
BUILTINS = {'idiom_read_file_checked':'FileReadFailure', 'idiom_write_file_checked':'FileWriteFailure',
            'idiom_process_checked':'ProcessFailure', 'idiom_environment_checked':'EnvironmentFailure',
            'idiom_clock_checked':'ClockFailure',
            'idiom_lang_task_start':'TaskFailure', 'idiom_lang_task_join':'TaskFailure',
            'idiom_lang_task_cancel':'TaskFailure'}
CALL = re.compile(r'\s*\(')
TASK_TARGET = re.compile(r'\s*\(\s*(idiom_r_[A-Za-z_0-9]+)\s*,')

def analyze(text:str):
    if text.count('#include "idiom_stage0_runtime.h"') != 1:
        raise ValueError('expected native single-unit C99 emission')
    rows={}
    for m in FUNC.finditer(text):
        name=m.group(2)
        end=text.find('\n}\n',m.end())
        if end<0 or name in rows:raise ValueError('unrecognized or duplicate routine boundary: '+name)
        body=text[m.end():end];direct=set();calls=set();handlers=set();tasks=set()
        for token in C_TOKEN.finditer(body):
            word=token.group()
            if not CALL.match(body,token.end()):continue
            if word.startswith('idiom_r_'):calls.add(word)
            elif word in BUILTINS:
                direct.add(BUILTINS[word])
                if word=='idiom_lang_task_start':
                    target=TASK_TARGET.match(body,token.end())
                    if not target:raise ValueError('unrecognized task callback operand')
                    tasks.add(target.group(1))
            elif word in RAISES or word in HANDLERS:
                operand=ISSUE_OPERAND.match(body,token.end())
                if not operand:raise ValueError('unrecognized issue identity operand: '+word)
                (direct if word in RAISES else handlers).add(operand.group(1))
        rows[name]={'calls':calls,'direct':direct,'handlers':handlers,'reachable':set(direct),'tasks':tasks}
    if 'main' not in rows or 'idiom_r_main' not in rows:raise ValueError('missing emitted entry routine')
    for name,r in rows.items():
        unknown=(r['calls']|r['tasks'])-rows.keys()
        if unknown:raise ValueError(f'{name}: unknown routine calls: {sorted(unknown)}')
    # Least fixed point for transitive may-raise (includes recursive SCCs).
    changed=True
    while changed:
        changed=False
        for r in rows.values():
            old=len(r['reachable'])
            for callee in r['calls']:r['reachable'].update(rows[callee]['reachable'])
            changed |= old!=len(r['reachable'])
    return [{'native_identity':name,'calls':sorted(r['calls']),
             'direct_raises':sorted(r['direct']),'observed_handler_types':sorted(r['handlers']),
             'reachable_raises_including_caught':sorted(r['reachable']),
             'task_targets':sorted(r['tasks']),
             'worker_reachable_raises_including_caught':{t:sorted(rows[t]['reachable']) for t in sorted(r['tasks'])}} for name,r in sorted(rows.items())]

def inventory(compiler:Path, source:Path):
    with tempfile.TemporaryDirectory(prefix='idiom-effect-') as td:
        c=Path(td)/'program.c';q=subprocess.run([str(compiler.resolve()),'emit',str(source.resolve()),str(c)],capture_output=True,timeout=180)
        if q.returncode or q.stdout or q.stderr or not c.is_file():raise ValueError('native compilation failed: '+q.stderr.decode(errors='replace'))
        raw=c.read_bytes();return {'format':'IDIOM-EXPERIMENTAL-MAY-RAISE-2','scope':'native emitted-call-graph inventory; includes caught effects; task workers reported separately; no ownership enforcement or fatal-trap analysis','compiler_sha256':hashlib.sha256(compiler.read_bytes()).hexdigest(),'emitted_sha256':hashlib.sha256(raw).hexdigest(),'routines':analyze(raw.decode())}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--compiler',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=inventory(a.compiler,a.source)
    with a.output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
if __name__=='__main__':main()
