"""Experimental straight-line listener and byte task adapter for the R69 C backend."""
import os,re,subprocess,sys,tempfile
from pathlib import Path
RT=Path(__file__).resolve().parents[1]/'bootstrap/user_runtime'
START=r'create ([a-zA-Z][a-zA-Z0-9]*) of type task handle set to start task (accept at server|read byte at client|send ([0-9]{1,3}|"[^"\\{}]+") into client)'
PREFIX=['module Net contains','    routine main of type action implements','        attempt']
SUFFIX=['        recover taking failure of type FileResourceFailure then','            show "caught"']
def lower(lines):
    if lines[:3]!=PREFIX or lines[-2:]!=SUFFIX:raise ValueError('expected Net module and recovery block')
    body=lines[3:-2]
    output=PREFIX.copy()
    replacements={}
    handles={'client','server','failure'}
    pending=None
    server=client=accepted=False
    def emit(stmt,code=None):
        output.append(' '*12+stmt)
        if code:replacements[len(output)]=code
    for n,line in enumerate(body,4):
        if not line.startswith(' '*12):raise ValueError(f'indentation at {n}')
        s=line[12:]
        m=re.fullmatch(START,s)
        if pending:
            name,kind=pending
            if re.fullmatch('show [0-9]{1,6}',s):
                emit(s)
                continue
            cancel=f'idiom_{kind}_cancel(&req{n0})'
            if s=='cancel task '+name:
                emit('show 0',f'if({cancel}!=ECANCELED)r60_socket_error();')
            else:
                want={'accept':'create client of type TcpResource set to await task ',
                      'read':'show await task ','send':'await task '}[op]+name
                if s!=want:raise ValueError(f'expected {want} or cancellation at {n}')
                poll=f'idiom_tcp_poll_once(&req{n0})'
                result=f'idiom_show_int(req{n0}.done?(int)byte{n0}:-1);' if op=='read' else ''
                native='show 0'
                if op=='accept':
                    native='create client of type TcpResource set to read resource accept at server'
                    poll=f'idiom_accept_poll(&req{n0},&fd)'
                    result='r61_adopt_socket(frame,1,fd,IDIOM_TCP_TYPE,&o[1]);'
                    accepted=client=True
                emit(native,'{int status,fd=-1;(void)fd;int remaining=3000;'
                     +f'while((status={poll})==EINPROGRESS){{if(!--remaining){{(void){cancel};r60_socket_error();}}'
                     +'poll(NULL,0,1);}if(status)r60_socket_error();'+result+'}')
            pending=None
        elif m:
            name,action,value=m.groups()
            op=action.split()[0]
            if name in handles or (op=='accept' and (not server or accepted)) or (op!='accept' and not client):
                raise ValueError(f'invalid owner or duplicate handle at {n}')
            handles.add(name)
            if op=='accept':
                kind='accept'
                code=f'struct idiom_accept_request req{n}={{0}};if(idiom_accept_begin(&req{n},o[0]))r60_socket_error();'
            else:
                kind='tcp'
                if value and value.startswith('"'):
                    payload=value[1:-1].encode('utf-8')
                    if len(payload)>65536:raise ValueError('stream literal exceeds 64 KiB')
                    # Numeric initializers avoid any dependency on C escaping.
                    data=','.join(map(str,payload))
                    storage=f'static unsigned char byte{n}[]={{{data}}};'
                    address=f'byte{n},sizeof byte{n}'
                else:
                    byte=int(value or 0)
                    if byte>255:raise ValueError('invalid byte')
                    storage=f'unsigned char byte{n}={byte};'
                    address=f'&byte{n},1'
                code=f'struct idiom_tcp_request req{n}={{0}};{storage}if(idiom_tcp_begin(&req{n},o[1],{address},{int(op=="send")}))r60_socket_error();'
            emit('show 0',code)
            pending=(name,kind)
            n0=n
        elif n==4 and s in ['create server of type TcpListener set to read resource listen at '+x for x in ('0','"[::1]:0"')]:
            server=True
            emit(s)
        elif server and s=='show read resource port at server':emit(s)
        elif client and s=='show read resource close at client':
            emit(s)
            client=False
        elif server and s=='show read resource close at server':
            emit(s)
            server=False
        else:raise ValueError(f'unsupported statement at {n}')
    if pending or client or server or not replacements:raise ValueError('unfinished scope')
    return '\n'.join(output+SUFFIX)+'\n',replacements

def build(exe,src,target):
    text,edits=lower(src.read_text().splitlines())
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        d=Path(tmp)
        unit=d/'net.idiom'
        unit.write_text(text)
        c=d/'net.c'
        subprocess.run([exe,'emit','--ownership-required',unit,c],check=True,env=dict(os.environ,IDIOM_RUNTIME_DIR=str(RT)))
        data=c.read_text().replace('#include "idiom_network.h"','#include "idiom_network.h"\n#include "idiom_tcp_async.h"')
        for n,code in edits.items():
            marker=f'#line {n} "source.idiom"\n'
            old=marker+('r61_adopt_socket(frame,1,r61_listener(o[0],true),IDIOM_TCP_TYPE,&o[1]);' if 'r61_adopt_socket' in code else 'idiom_show_int((0LL));')
            if data.count(old)!=1:raise ValueError('unexpected backend layout')
            data=data.replace(old,marker+code)
        c.write_text(data)
        subprocess.run([os.environ.get('IDIOM_CC','gcc'),'-std=c99','-pthread','-I',RT,c,'-o',d/'net'],check=True)
        os.link(d/'net',target)

if __name__=='__main__':
    try:
        build(*[Path(x).resolve() for x in sys.argv[1:]])
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        print(error,file=sys.stderr)
        sys.exit(2)
