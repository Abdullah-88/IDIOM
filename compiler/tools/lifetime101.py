"""Export typed borrowed-record alternatives to a C header using the ILT1 ABI."""
import argparse,re
from pathlib import Path

ID=r'([A-Za-z][A-Za-z0-9_]{0,62})'
relations={'at least':'>=','at most':'<=','greater than':'>','less than':'<','is':'==','is not':'!='}
def export(text,types):
    rows=text.splitlines()
    row=0
    def check(ok,message):
        if not ok:
            raise ValueError(f'E6B-EXPORT101 line {row} {message}')
    def read(pattern):
        nonlocal row
        row+=1
        found=re.fullmatch(pattern,rows[row-1]) if row<=len(rows) else None
        check(found,'unexpected declaration or statement')
        return found.groups()
    module,=read(f'module {ID} contains')
    routine,=read(f'    export {ID}')
    check(routine!='main','entry point cannot be borrowed')
    result,=read(f'    blueprint {ID} defines')
    fields={}
    while row<len(rows) and rows[row].startswith('        property '):
        name,kind=read(f'        property {ID} of type borrowed {ID}')
        check(name not in fields and kind in types,'unknown field type or duplicate field')
        fields[name]=kind
    args,=read(f'    routine {routine} of type calculation taking (.+) giving back {result} implements')
    parameters={}
    for spec in args.split(' and '):
        m=re.fullmatch(f'{ID} of type borrowed {ID}',spec)
        check(m and m[1] not in parameters and m[2] in types,'invalid or duplicate typed parameter')
        parameters[m[1]]=m[2]
    check(0<len(fields)<=len(parameters)<=64,'invalid number of fields or parameters')
    check(set(types)==set(parameters.values()),'unused type assignment')
    check(len(set(types.values()))==len(types) and all(type(v)==int and 0<v<2**64 for v in types.values()),'distinct nonzero type IDs required')
    def construct(indent):
        read(indent+f'give back build {result} providing')
        binding={}
        for _ in fields:
            label,origin=read(indent+f'    {ID} as {ID}')
            check(label not in binding and origin not in binding.values(),'duplicate field or exclusive origin')
            check(origin in parameters and fields.get(label)==parameters[origin],'incompatible borrowed origin')
            binding[label]=origin
        return bytes(list(parameters).index(binding[label]) for label in fields)
    if row<len(rows) and rows[row].startswith('        if '):
        op,n=read('        if number of arguments ('+'|'.join(relations)+') (0|[1-9][0-9]{0,8}) then')
        predicate=f'argc {relations[op]} {n} ? 0 : 1'
        alternatives=[construct('            ')]
        read('        otherwise')
        alternatives.append(construct('            '))
    else:
        alternatives=[construct('        ')]
        predicate='0'
    check(row==len(rows),'unexpected trailing statements')
    n=len(parameters)
    blob=b'ILT1'+bytes([n,len(fields),len(alternatives),0])
    blob+=b''.join(types[t].to_bytes(8,'big') for t in parameters.values())+b''.join(alternatives)
    values=','.join(map(str,blob))
    symbol='idiom_borrow_'+module+'_'+routine
    return f'''#pragma once
#include "lifetime100.h"
static inline idiom_rabi_status {symbol}(size_t argc, const idiom_rabi_arg *args,
        size_t count,struct choice99 *out,size_t width){{
    static const unsigned char table[]={{ {values} }};
    (void)argc;
    return acquire100(table,sizeof table,{predicate},args,count,out,width);
}}
'''
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('types',nargs='+')
    args=parser.parse_args()
    try:
        types={}
        for pair in args.types:
            name,value=pair.split('=')
            if name in types:raise ValueError('duplicate type name')
            types[name]=int(value,0)
        header=export(args.source.read_text(),types)
        with args.output.open('x') as out:out.write(header)
    except (ValueError,OSError) as error:parser.error(str(error))
