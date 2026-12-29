"""Static ownership lowering of explicitly moved file trees in a single attempt."""
import re

NAME=r'[a-z][A-Za-z0-9_]*'

def lower(source):
    lines=source.splitlines()
    def require(test,reason):
        if not test:
            raise ValueError(f'line {i+1} {reason}')
    i=0
    require(len(lines)>8 and re.fullmatch(r'module [A-Z][A-Za-z0-9_]* contains',lines[0]),'expected a module')
    tree=re.fullmatch(r'    blueprint ([A-Z][A-Za-z0-9_]*) defines',lines[1])
    require(tree and tree[1] not in ('FileResource','BufferResource','ByteBuffer','FileResourceFailure'),'expected tree type')
    typ=tree[1]
    require(lines[2:6]==['        property payload of type FileResource',
        f'        property children of type list of {typ}',
        '    routine main of type action implements','        attempt'],'invalid resource tree schema or entry')
    output=lines[:]
    output[1:4]=['']*3
    seen={'failure'}
    live={}
    def bind(name,kind,value):
        require(name not in seen,'duplicate binding '+name)
        seen.add(name)
        live[name]=(kind,value)
    def get(name,kind,move=False):
        require(name in live and live[name][0]==kind,'unavailable '+kind+' '+name)
        return (live.pop(name) if move else live[name])[1]
    i=6
    while i<len(lines)-2:
        require(lines[i].startswith(' '*12),'expected a statement')
        stmt=lines[i][12:]
        output[i]=''
        opened=re.fullmatch(rf'create ({NAME}) of type FileResource set to read resource open at "[^"\\{{}}]*"',stmt)
        collection=re.fullmatch(rf'create mutable ({NAME}) of type list of {typ} set to empty list of {typ}',stmt)
        record=re.fullmatch(rf'create ({NAME}) of type {typ} set to build {typ} providing',stmt)
        append=re.fullmatch(rf'append move ({NAME}) into ({NAME})',stmt)
        read=re.fullmatch(r'show read resource byte at payload from (.+)',stmt)
        if opened:
            bind(opened[1],'file',opened[1])
            output[i]=lines[i]
        elif collection:
            bind(collection[1],'children',[])
        elif record:
            require(i+2<len(lines)-2,'incomplete construction')
            data=re.fullmatch(rf'                payload as move ({NAME})',lines[i+1])
            children=re.fullmatch(rf'                children as move ({NAME})',lines[i+2])
            require(data and children,'both properties require explicit moves')
            bind(record[1],typ,(get(data[1],'file',True),get(children[1],'children',True)))
            output[i+1:i+3]=['','']
            i+=2
        elif append:
            get(append[2],'children').append(get(append[1],typ,True))
        elif read:
            path=read[1]
            indices=[]
            while part:=re.match(r'item at index ([0-9]{1,8}) in children from ',path):
                indices.append(int(part[1]))
                path=path[part.end():]
            node=get(path,typ)
            for index in reversed(indices):
                require(index<len(node[1]),'child index out of bounds')
                node=node[1][index]
            output[i]='            show read resource byte at '+node[0]
        else:
            require(False,'unsupported tree statement')
        i+=1
    require(lines[i]=='        recover taking failure of type FileResourceFailure then' and
            re.fullmatch(r'            show "[^"\\{}]*"',lines[i+1]),'expected file recovery')
    require(any(kind==typ for kind,_ in live.values()),'missing root')
    return '\n'.join(output)+'\n'
