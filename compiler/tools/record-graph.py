#!/usr/bin/env python3
"""Expand a closed graph of integer/string records to atomic graph output."""
import argparse,json,re,subprocess,tempfile
from pathlib import Path

NAME=r'[A-Za-z][A-Za-z0-9_]*'
TYPE=r'[A-Z][A-Za-z0-9_]*'
HEADER=rf'    routine ({NAME}) of type action taking ({NAME}) of type channel of ({TYPE}) implements'
RECORD=rf'        create ({NAME}) of type ({TYPE}) set to build ({TYPE}) providing'
def lower(source):
    if len(source)>1048576 or 'r68field' in source or '\r' in source or '\0' in source:
        raise ValueError('invalid source or reserved r68field prefix')
    lines=source.splitlines()
    out=[]
    mapping=[]
    def emit(line,n):
        out.append(line)
        mapping.append(n+1)
    def require(ok,why):
        if not ok:raise ValueError(f'line {i+1} {why}')
    i=0
    require(lines and re.fullmatch(rf'module {NAME} contains',lines[0]),'expected module')
    emit(lines[0],0)
    i=1
    schemas={}
    widths={'integer':1,'string':1}
    while i<len(lines):
        if not lines[i].strip():
            i+=1
            continue
        match=re.fullmatch(rf'    blueprint ({TYPE}) defines',lines[i])
        if not match:break
        name=match[1]
        require(name not in schemas,'duplicate record')
        i+=1
        fields={}
        while i<len(lines):
            field=re.fullmatch(rf'        property ({NAME}) of type ({NAME})',lines[i])
            if not field:break
            require(field[1] not in fields and field[2] in widths,'invalid or recursive field')
            fields[field[1]]=field[2]
            i+=1
        width=sum(widths[t] for t in fields.values())
        require(0<width<=64,'record requires 1 to 64 leaves')
        schemas[name]=fields
        widths[name]=width
    loans=[]
    channel=None
    while i<len(lines):
        worker=re.fullmatch(HEADER,lines[i])
        if not worker:break
        _,sink,typ=worker.groups()
        require(typ in schemas and channel in (None,typ),'different graph record types')
        channel=typ
        emit(lines[i].replace('channel of '+typ,'channel of string'),i)
        i+=1
        bindings={}
        views={}
        names={sink}
        sent=0
        while i<len(lines) and (not lines[i].strip() or lines[i].startswith('        ')):
            line=lines[i]
            if not line.strip():
                i+=1
                continue
            obj=re.fullmatch(RECORD,line)
            send=re.fullmatch(rf'        send ({NAME}) into ({NAME})',line)
            local=re.fullmatch(rf'        create (?:mutable )?({NAME}) of type integer set to (.+)',line)
            projection=re.fullmatch(rf'        create ({NAME}) of type (borrowed )?({NAME}) set to ({NAME}) from ({NAME})',line)
            if projection:
                target,borrow,kind,key,base=projection.groups()
                require(target not in names and base in bindings,'invalid projection')
                parent,values=bindings[base]
                fields=schemas[parent]
                require(fields.get(key)==kind,'unknown field or wrong type')
                offset=0
                for field,child in fields.items():
                    if field==key:break
                    offset+=widths[child]
                names.add(target)
                selected=values[offset:offset+widths[kind]]
                if base in views:
                    views[base]['last_use']=i+1
                if borrow:
                    require(kind in schemas,'borrow a record field')
                    path=views[base]['path'] if base in views else base
                    lifetime=dict(worker=worker[1],view=target,path=path+'.'+key,start=i+1,last_use=i+1)
                    views[target]=lifetime
                    loans.append(lifetime)
                    bindings[target]=(kind,selected)
                else:
                    require(kind=='integer','only integer projections are copied')
                    value=selected[0][len('text of integer '):]
                    emit(f'        create {target} of type integer set to {value}',i)
            elif obj:
                var,kind,ctor=obj.groups()
                require(var not in names and kind==ctor and kind in schemas,'invalid record binding')
                names.add(var)
                leaves=[]
                for key,field_type in schemas[kind].items():
                    i+=1
                    prefix=f'            {key} as '
                    require(i<len(lines) and lines[i].startswith(prefix),'missing or unordered field '+key)
                    value=lines[i][len(prefix):]
                    if field_type=='integer':
                        require(re.fullmatch(r'[A-Za-z0-9_ ]+',value),'expected integer expression')
                        hidden='r68field'+str(i)
                        emit(f'        create {hidden} of type integer set to {value}',i)
                        leaves.append('text of integer '+hidden)
                    elif field_type=='string':
                        require(re.fullmatch(r'"[^"\\{}]*"',value),'expected plain string literal')
                        leaves.append(value)
                    else:
                        require(value in bindings and value not in views and bindings[value][0]==field_type,'nested type mismatch or escaping loan')
                        leaves.extend(bindings[value][1])
                bindings[var]=(kind,leaves)
            elif send:
                require(send[2]==sink and send[1] in bindings and send[1] not in views and bindings[send[1]][0]==typ,'bad channel payload')
                for value in bindings[send[1]][1]:
                    emit(f'        send {value} into {sink}',i)
                    sent+=1
                require(sent<=64,'graph worker exceeds 64 scalar leaves')
            else:
                if local:
                    require(local[1] not in names,'duplicate local')
                    names.add(local[1])
                else:
                    require(re.fullmatch(rf'        set {NAME} to [A-Za-z0-9_ ]+',line),'unsupported worker statement')
                emit(line,i)
            i+=1
        require(sent,'worker must send a record')
    require(channel and i+2<len(lines) and lines[i]=='    routine main of type action implements','expected graph main')
    emit(lines[i],i)
    i+=1
    require(lines[i]==f'        graph of {channel}','wrong graph type')
    emit('        graph of string',i)
    i+=1
    while i<len(lines):
        require(lines[i].startswith('            start '),'expected graph node')
        emit(lines[i],i)
        i+=1
    return '\n'.join(out)+'\n',dict(record=channel,fields=schemas,leaves=widths[channel],source_lines=mapping,loans=loans)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--debug',action='store_true',help='write a new DWARF bundle with the original record source and line map')
    parser.add_argument('compiler',type=Path)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    try:
        source=args.source.read_bytes()
        text,meta=lower(source.decode('utf8'))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'graph.idiom'
            path.write_text(text,encoding='utf8')
            if args.debug:
                if args.output.exists() or args.output.is_symlink():
                    parser.error('choose a new debug directory')
                with tempfile.TemporaryDirectory(dir=args.output.parent) as stage:
                    bundle=Path(stage)/'debug'
                    subprocess.run([args.compiler.resolve(),'debug','--build',path,bundle],
                                   check=True,stdout=subprocess.DEVNULL)
                    (bundle/'records.idiom').write_bytes(source)
                    (bundle/'records.json').write_text(json.dumps(meta,indent=2)+'\n')
                    bundle.rename(args.output)
            else:
                subprocess.run([args.compiler.resolve(),'build',path,'-o',args.output],check=True)
        print(json.dumps(meta))
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
if __name__=='__main__':main()
