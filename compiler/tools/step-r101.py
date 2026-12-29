"""Interactive source stepping for IDIOM graph and asynchronous request programs."""
from pathlib import Path
import os,re,socket,subprocess as sp,sys,tempfile

HOOK = r'''
#include <pthread.h>
#include <unistd.h>
static void idiom_stop87(unsigned row,int argc,const char *const *values,int count){
    static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
    pthread_mutex_lock(&gate);
    char command;
    if(dprintf(DEBUG_FD,"%u %d",row,argc)<0)_exit(125);
    for(int i=0;i<count;i++){
        const unsigned char *s=(const unsigned char *)values[i];
        if(dprintf(DEBUG_FD," ")<0)_exit(125);
        for(unsigned j=0;s&&s[j]&&j<128;j++)
            if(dprintf(DEBUG_FD,"%02x",s[j])<0)_exit(125);
    }
    if(dprintf(DEBUG_FD,"\n")<0 || read(DEBUG_FD,&command,1)!=1 || command!='c')_exit(125);
    pthread_mutex_unlock(&gate);
}
'''


def resource_steps(code,source):
    # Only inspect declarations whose generated C names and scopes are known.
    routines={}
    for line in source:
        m=re.match(r'    routine (\w+) .*? taking (.*)',line)
        if m:
            routines[m[1]]=re.findall(r'(\w+) of type ',m[2])
    rows=set()
    result=[]
    names=[]
    known={}
    pending=None
    for line in code.splitlines(True):
        if line.startswith('static void r59_types('):
            result.append(HOOK)
        if line.startswith('/* R59 BEGIN ') or line.startswith('int main('):
            names=routines.get(line.split()[3],[]) if line.startswith('/*') else []
            known={}
            pending=None
        param=re.match(r'int64_t (v\d+)=nums\[(\d+)\]',line)
        if param and int(param[2])<len(names):
            known[param[1]]=names[int(param[2])]
        mark=re.match(r'#line (\d+) "source.idiom"',line)
        if mark:
            row=int(mark[1])
            pending=row if 1<=row<=len(source) else None
        elif pending and line.strip():
            row=pending
            pending=None
            if line.lstrip().startswith(('else','}')) or line.startswith('#'):
                result.append(line)
                continue
            declaration=re.match(r'(?:int64_t|bool) (v\d+)=',line)
            local=re.match(r'\s*create (?:mutable )?(\w+) of type (integer|boolean) ',source[row-1])
            # Reference only values used on this line, or routine parameters.
            selected=[(var,name) for var,name in known.items()
                      if name in names or re.search(r'\b'+var+r'\b',line)]
            rows.add(row)
            result.append('{\n')
            labels=[]
            for i,(var,name) in enumerate(selected):
                result.append(f'char dbg{i}[192];snprintf(dbg{i},sizeof dbg{i},"{name}=%lld",(long long){var});\n')
                labels.append('dbg'+str(i))
            values='(const char*[]){'+','.join(labels)+'}' if labels else 'NULL'
            result.append(f'idiom_stop87({row},-200,{values},{len(labels)});}}\n')
            if declaration and local:
                known[declaration[1]]=local[1]
        result.append(line)
    if not rows:
        raise ValueError('no resource statements with source mappings')
    return ''.join(result),rows


def instrument(code,source):
    if '#include "idiom_tree92.h"' in code:
        lines=code.splitlines(True)
        result=['#define _POSIX_C_SOURCE 200809L\n',lines[0],"#include <stdio.h>\n",HOOK]
        rows=set()
        links=next(line.split()[1] for line in source if line.startswith('        property ') and ' of type list of ' in line)
        iterator='iteration'
        outer={}
        for j,item in enumerate(lines):
            push=re.match(r'if\(!push92\(&f,(\d+),',item)
            if push and lines[j-1].startswith('#line '):
                pos=int(lines[j-1].split()[1])
                label=source[pos-1].strip().split()[-1]
                if re.fullmatch(r'[A-Za-z_]\w*',label) and any(
                    x.startswith('            create mutable '+label+' of type list of ') for x in source[:pos]):
                    outer[label]=int(push[1])
        for i,line in enumerate(lines[1:],1):
            if line.startswith('continue;undo100_'):
                ordinal=int(line.split('_',1)[1].split(':',1)[0])
                handler=[k+1 for k,x in enumerate(source)
                             if x.startswith('                recover taking failure of type FileResourceFailure then')][ordinal-1]
                rows.add(handler)
                head,call=line.rsplit('puts(',1)
                result.append(head+'{')
                observed={iterator:'ix'}
                for label,slot_id in outer.items():
                    observed[label+'.length']=f'f.lists[{slot_id}].len'
                    observed[label+'.checkpoint']=f'lengths100[{slot_id}]'
                labels=[]
                for k,(label,expr) in enumerate(observed.items()):
                    labels.append('state'+str(k))
                    result.append(f'char state{k}[128];snprintf(state{k},128,"{label}=%zu",(size_t)({expr}));')
                result.append('idiom_stop87('+str(handler)+',-200,(const char*[]){'+','.join(labels)+'},'+str(len(labels))+');}puts('+call)
                continue
            # At entry to the statement, the base node is live by construction.
            if line.startswith('for(int ix=') and lines[i-1].startswith('#line '):
                looprow=int(lines[i-1].split()[1])
                iterator=source[looprow-1].strip().split()[1]
            if line.startswith('if(!open92(') and 'argv[ix+1]' in line and lines[i-1].startswith('#line '):
                row=int(lines[i-1].split()[1])
                if re.fullmatch('[a-zA-Z_][a-zA-Z0-9_]*',iterator):
                    rows.add(row)
                    result.append('{char val[100];snprintf(val,sizeof val,"'+iterator+'=%d",ix);idiom_stop87('+str(row)+',-200,(const char*[]){val},1);}\n')
            merge=re.match(r'\{Children92 \*src=&f\.lists\[(\d+)\],\*dst=&f\.lists\[(\d+)\];',line)
            if merge and lines[i-1].startswith('#line '):
                row=int(lines[i-1].split()[1])
                names=re.fullmatch(r'append all moving (\w+) into (\w+)',source[row-1].strip())
                if names:
                    rows.add(row)
                    result.append('{char a[128],b[128];')
                    for k,var in enumerate(('a','b'),1):
                        result.append(f'snprintf({var},sizeof {var},"{names[k]}.length=%zu",f.lists[{merge[k]}].len);')
                    result.append('idiom_stop87('+str(row)+',-200,(const char*[]){a,b},2);}\n')
            pushed=re.match(r'if\(!push92\(&f,(\d+),(\d+)\)\)',line)
            if pushed and lines[i-1].startswith('#line '):
                row=int(lines[i-1].split()[1])
                binding=re.fullmatch(r'append move (\w+) into (\w+)',source[row-1].strip())
                if binding:
                    rows.add(row)
                    result.append('{char count[128],live[128];snprintf(count,sizeof count,"'+binding[2]+'.length=%zu",f.lists['+pushed[1]+'].len);snprintf(live,sizeof live,"'+binding[1]+'.live=%d",f.nodes['+pushed[2]+']!=NULL);idiom_stop87('+str(row)+',-200,(const char*[]){count,live},2);}\n')
            slot=re.match(r'\{Node92 \*node=f.nodes\[(\d+)\];',line)
            if slot and lines[i-1].startswith('#line '):
                row=int(lines[i-1].split()[1])
                owner=re.search(r' from (\w+)$',source[row-1])
                if owner:
                    rows.add(row)
                    fields=[line.split()[1] for line in source if line.startswith('        property ') and line.endswith(' of type FileResource')]
                    result.append('{char info[160];snprintf(info,sizeof info,"'+owner[1]+'.'+links+'.length=%zu",f.nodes['+slot[1]+']->children.len);')
                    labels=['info']
                    integers=[x.split()[1] for x in source if x.startswith('        property ') and x.endswith((' of type integer',' of type boolean'))]
                    for k,name in enumerate(integers):
                        if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]*',name):continue
                        result.append(f'char integer{k}[160];snprintf(integer{k},sizeof integer{k},"{owner[1]}.{name}=%d",f.nodes[{slot[1]}]->metadata[{k}]);')
                        labels.append(f'integer{k}')
                    for k,name in enumerate(fields):
                        if not re.fullmatch(r'[a-zA-Z_][a-zA-Z0-9_]*',name):continue
                        ref=f'f.nodes[{slot[1]}]'+(f'->extra[{k-1}]' if k else '')
                        result.append(f'char field{k}[160];snprintf(field{k},sizeof field{k},"{owner[1]}.{name}.live=%d",{ref}->payload!=NULL);')
                        labels.append(f'field{k}')
                    result.append('idiom_stop87('+str(row)+',-200,(const char*[]){'+','.join(labels)+'},'+str(len(labels))+');}\n')
            result.append(line)
        return ''.join(result),rows
    if '#include "idiom_resource_abi_impl.h"' in code:
        return resource_steps(code,source)
    # Instrument only standalone statements from known lowering paths.
    if not ('#include "idiom_async78.h"' in code or '#define GRAPH_TEXTS ' in code):
        raise ValueError('expected an asynchronous request or graph program')
    result=[]
    rows=set()
    lines=code.splitlines(keepends=True)
    previous=None
    channels=[]
    integers={}
    for index,line in enumerate(lines):
        match=re.fullmatch(r'#line (\d+) "source\.idiom"\n',line)
        if match and index+1<len(lines):
            row=int(match[1])
            stmt=lines[index+1].lstrip()
            if '#define IDIOM_INBOX101 ' in code and 1<=row<=len(source):
                if stmt.startswith(('open101(', 'send101(', 'int got101_', '(void)receive101(', '(void)receive_any102(', 'printf(', 'wait85(')):
                    rows.add(row)
                    result.append(line)
                    visible=dict(integers)
                    for slot,name in enumerate(channels):
                        visible[name+'.length']=f'inbox101[{slot}].used'
                        visible[name+'.capacity']=f'inbox101[{slot}].limit'
                    result.append('{')
                    labels=[]
                    for j,(label,expr) in enumerate(visible.items()):
                        labels.append(f'inspect{j}')
                        result.append(f'char inspect{j}[128];snprintf(inspect{j},128,"{label}=%lld",(long long)({expr}));')
                    values='(const char*[]){'+','.join(labels)+'}' if labels else 'NULL'
                    result.append(f'idiom_stop87({row},-200,{values},{len(labels)});}}\n')
                    if stmt.startswith('open101('):
                        channels.append(source[row-1].strip().split()[1])
                    if stmt.startswith('int got101_'):
                        integers[source[row-1].strip().split()[1]]=stmt.split('=')[0].split()[1]
                    previous=row
                    continue
            if row!=previous and stmt.startswith(('jobs[','w->texts[','if(w->arguments','start86(',
                   'compose91(','start91(','take90(','display90(','begin89(','collect89(','exchange87(','duplex88(','end86(','wait85(','resolve78(','puts(failure)')):
                rows.add(row)
                item=re.search(r'w->texts\[(\d+)\]=',stmt)
                args=f'w->arguments,w->texts,{int(item[1])}' if item and int(item[1])<=64 else '-1,NULL,0'
                stream=re.match(r'(?:start91|take90|start86|begin89|collect89|end86|duplex88|exchange87)\((\d+)[,)]',stmt)
                if stream:
                    slot=int(stream[1])
                    args=f'-2-{slot},(const char*[]){{tcp86[{slot}].fd ? "open":"closed",transfers89[{slot}].active ? "pending":"idle"}},2'
                binary=re.match(r'display90\((\d+),',stmt)
                if binary:
                    slot=int(binary[1])
                    result.append(f'{{ char length[32],hex[65]={{0}}; struct result90 b=results90[{slot}]; snprintf(length,sizeof length,"%zu",b.size); for(size_t j=0;j<b.size&&j<32;j++)snprintf(hex+2*j,3,"%02x",(unsigned)b.bytes[j]); idiom_stop87({row},-100-{slot},(const char*[]){{length,hex}},2); }}\n')
                    result.append(line)
                    previous=row
                    continue
                result.append(f'idiom_stop87({row},{args});\n')
            previous=row
        result.append(line)
        if line.startswith(('clear90();','release78();')):
            channels.clear()
            integers.clear()
        if (line.startswith('#include "idiom_stage0_runtime.h"') if "#define IDIOM_GRAPH_DYNAMIC " in code else index==int(code.startswith('#define IDIOM_INBOX101 '))):
            result.append(HOOK)
    if not rows:
        raise ValueError('no supported mapped statements')
    return ''.join(result),rows


def interact(channel,rows,source):
    watches=set()
    points=set()
    single=True
    for event in channel:
        fields=event.decode().rstrip('\n').split(' ')
        row=int(fields[0])
        values={}
        if int(fields[1])>=0:
            values['arguments']=int(fields[1])
        for index,value in enumerate(fields[2:]):
            key=f'texts[{index}]'
            if int(fields[1])==-200:
                name,scalar=bytes.fromhex(value).decode().split('=',1)
                boolean=any(l.strip()=='property '+name.split('.')[-1]+' of type boolean' for l in source) and '.' in name
                values[name]=bool(int(scalar)) if boolean else int(scalar)
                continue
            if int(fields[1])<=-100:
                slot=-100-int(fields[1])
                name=source[row-1].strip().split()[-1]
                key=name+(".length" if index==0 else ".hex")
            elif int(fields[1])<=-2:
                slot=-2-int(fields[1])
                key=f"stream[{slot}]."+("state" if index==0 else "exchange")
            values[key]=bytes.fromhex(value).decode('utf8','replace')
        def inspect(name):
            if name in values:
                return repr(values[name])
            fields={k:v for k,v in values.items() if k.startswith((name+'.',name+'['))}
            return repr(fields) if fields else 'unavailable'
        if single or row in points:
            for name in sorted(watches):
                print(name,'=',inspect(name),file=sys.stderr)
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
                elif words==['locals']:
                    print(values,file=sys.stderr)
                elif len(words)==2 and words[0]=='print':
                    print(inspect(words[1]),file=sys.stderr)
                elif len(words)==2 and words[0]=='watch':
                    watches.add(words[1])
                    print(words[1],'=',inspect(words[1]),file=sys.stderr)
                elif len(words)==2 and words[0]=='unwatch':
                    watches.discard(words[1])
                elif words==['list']:
                    for i in sorted(rows):
                        print('*' if i in points else ' ',i,source[i-1].strip(),file=sys.stderr)
                else:
                    print('step | continue | break ROW | clear ROW | locals | print NAME | watch NAME | unwatch NAME | list | quit',file=sys.stderr)
        channel.write(b'c')


def run(exe,source,*args):
    runtime=Path(__file__).resolve().parents[1]/'bootstrap/user_runtime'
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        f=d/'unit.c'
        original=Path(source).read_bytes()
        (d/'source.idiom').write_bytes(original)
        sp.run([exe,'emit','--ownership-required',d/'source.idiom',f],check=True)
        code,rows=instrument(f.read_text(),original.decode().splitlines())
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
        sys.exit('usage: step-r91.py COMPILER SOURCE [ARG ...]')
    sys.exit(run(*sys.argv[1:]))
