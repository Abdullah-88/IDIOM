"""Interactive source stepping for IDIOM graph and asynchronous request programs."""
from pathlib import Path
import os,re,socket,subprocess as sp,sys,tempfile

HOOK = r'''
#include <pthread.h>
#include <unistd.h>
static void idiom_stop87(unsigned row){
    static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
    pthread_mutex_lock(&gate);
    char command;
    if(dprintf(DEBUG_FD,"%u\n",row)<0 || read(DEBUG_FD,&command,1)!=1 || command!='c')_exit(125);
    pthread_mutex_unlock(&gate);
}
'''


def instrument(code):
    # Instrument only standalone statements from known lowering paths.
    if not ('#include "idiom_async78.h"' in code or '#define GRAPH_TEXTS ' in code):
        raise ValueError('expected an asynchronous request or graph program')
    result=[]
    rows=set()
    lines=code.splitlines(keepends=True)
    previous=None
    for index,line in enumerate(lines):
        match=re.fullmatch(r'#line (\d+) "source\.idiom"\n',line)
        if match and index+1<len(lines):
            row=int(match[1])
            stmt=lines[index+1].lstrip()
            if row!=previous and stmt.startswith(('jobs[','w->texts[','if(w->arguments','start86(',
                   'exchange87(','end86(','wait85(','resolve78(','puts(failure)')):
                rows.add(row)
                result.append(f'idiom_stop87({row});\n')
            previous=row
        result.append(line)
        if (line.startswith('#include "idiom_stage0_runtime.h"') if "#define IDIOM_GRAPH_DYNAMIC " in code else index==0):
            result.append(HOOK)
    if not rows:
        raise ValueError('no supported mapped statements')
    return ''.join(result),rows


def interact(channel,rows,source):
    points=set()
    single=True
    for event in channel:
        row=int(event)
        if single or row in points:
            while True:
                print(f'{row}  {source[row-1].strip()}',file=sys.stderr)
                print('idiom> ',file=sys.stderr,end='',flush=True)
                cmd=sys.stdin.readline()
                if not cmd or cmd.strip() in ('q','quit'):
                    channel.write(b'q')
                    return
                words=cmd.split()
                if words in (['s'],['step'],['c'],['continue']):
                    single=words[0].startswith('s')
                    break
                if len(words)==2 and words[0] in ('break','clear') and words[1].isascii() and words[1].isdigit() and len(words[1])<10:
                    pos=int(words[1])
                    if pos in rows:
                        (points.add if words[0]=='break' else points.discard)(pos)
                    else:
                        print('unmapped source row',file=sys.stderr)
                elif words==['list']:
                    for i in sorted(rows):
                        print('*' if i in points else ' ',i,source[i-1].strip(),file=sys.stderr)
                else:
                    print('step | continue | break ROW | clear ROW | list | quit',file=sys.stderr)
        channel.write(b'c')


def run(exe,source,*args):
    runtime=Path(__file__).resolve().parents[1]/'bootstrap/user_runtime'
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        f=d/'unit.c'
        original=Path(source).read_bytes()
        (d/'source.idiom').write_bytes(original)
        sp.run([exe,'emit','--ownership-required',d/'source.idiom',f],check=True)
        code,rows=instrument(f.read_text())
        f.write_text(code)
        parent,child=socket.socketpair()
        with parent,child:
            fd=child.fileno()
            sp.run([os.environ.get('IDIOM_CC','cc'),'-std=c99','-g','-O0','-pthread',
                    '-I',runtime,f'-DDEBUG_FD={fd}',f,'-lm','-o',d/'program'],check=True)
            program=sp.Popen([d/'program',*args],pass_fds=[fd],stdin=sp.DEVNULL)
            child.close()
            try:
                with parent.makefile('rwb',buffering=0) as stream:
                    interact(stream,rows,original.decode().splitlines())
                return program.wait()
            finally:
                if program.poll() is None:
                    program.kill()
                    program.wait()


if __name__=='__main__':
    if len(sys.argv)<3:
        sys.exit('usage: step-r87.py COMPILER SOURCE [ARG ...]')
    sys.exit(run(*sys.argv[1:]))
