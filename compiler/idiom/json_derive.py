"""Derive checked IDIOM serializers from a native typed-interface report.
Bounded same-provider, acyclic, non-generic exported blueprints; scalar lists.
No compiler intrinsic, no arbitrary source evaluation, no silent fallback.
"""
from __future__ import annotations
import argparse, os, tempfile, sys
from pathlib import Path
from .interface_diff import snapshot, read_report, identifier

SCALARS={'integer':'jsonInteger','boolean':'jsonBoolean','string':'jsonQuote'}
OPTIONALS={'e2internal_OptionalString':'string','e2internal_OptionalInteger':'integer','e2internal_OptionalBoolean':'boolean'}

def derive(report,provider,record,module):
    if not all(identifier(n) for n in (provider,record,module)) or module in (provider,'StdJson'):
        raise ValueError('invalid or colliding module/type name')
    modules=snapshot(report)
    if provider not in modules:raise ValueError('unknown provider')
    exports=modules[provider]['exports']; done={}; active=set()
    def visit(name):
        if name in done:return
        if name in active or len(active)>=16 or len(done)>=64:raise ValueError('recursive or oversized schema')
        e=exports.get('blueprint:'+name)
        if not e or name in SCALARS or name in SCALARS.values() or name in ('jsonArrayFromRaw','jsonObjectFromRaw'):raise ValueError('unsupported or unexported type: '+name)
        sig=e['signature']; props=sig['properties']
        if sig.get('type_parameter') not in (None,'null','') or len(props)>32:raise ValueError('generic or oversized blueprint')
        active.add(name)
        for p in props:
            t=p['type']; n=t['name']; el=t['element']
            if n=='list' and el and el['name'] in SCALARS and el['element'] is None:continue
            if el is not None:raise ValueError('unsupported type structure: '+n)
            if n in SCALARS or n in OPTIONALS:continue
            visit(n)
        active.remove(name);done[name]=props
    visit(record)
    lines=['module '+module+' contains','    -- Generated from native typed-source interface; rederive after schema changes.','    -- Provider SHA256: '+modules[provider]['source_sha256']]
    for n in sorted(done):lines.append(f'    import {n} from {provider}')
    for n in sorted(set(SCALARS.values())|{'jsonArrayFromRaw','jsonObjectFromRaw'}):lines.append(f'    import {n} from StdJson')
    lines.append('    export deriveJson'+record)
    for n,props in done.items():
        lines += [f'    routine deriveJson{n} of type calculation taking subject of type {n} giving back optional string implements', '        create mutable keys of type list of string set to empty list of string','        create mutable values of type list of string set to empty list of string']
        for i,p in enumerate(props):
            name=p['name'];t=p['type'];kind=t['name']; raw=f'raw{i}'; expr=f'{name} from subject'
            lines.append(f'        append "{name}" into keys')
            if kind in SCALARS:
                if kind=='string':lines += [f'        if length of {expr} greater than 65534 then','            give back absent of string']
                lines += [f'        create {raw} of type string set to {SCALARS[kind]} taking {expr}',f'        append {raw} into values']
            elif kind=='list':
                primitive=t['element']['name']
                lines += [f'        create seq{i} of type list of {primitive} set to {expr}',f'        if length of seq{i} greater than 4096 then','            give back absent of string',f'        create mutable entries{i} of type list of string set to empty list of string',f'        create mutable size{i} of type integer set to 2',f'        create mutable index{i} of type integer set to 0',f'        while index{i} less than length of seq{i} loop',f'            create element{i} of type {primitive} set to item at index index{i} in seq{i}']
                if primitive=='string':lines += [f'            if length of element{i} greater than 65534 then','                give back absent of string']
                lines += [f'            create entry{i} of type string set to {SCALARS[primitive]} taking element{i}',f'            set size{i} to size{i} plus length of entry{i}',f'            if index{i} greater than 0 then',f'                set size{i} to size{i} plus 1',f'            if size{i} greater than 65536 then','                give back absent of string',f'            append entry{i} into entries{i}',f'            set index{i} to index{i} plus 1',f'        create {raw} of type optional string set to jsonArrayFromRaw taking entries{i}',f'        match {raw} with','            when absent of string then','                give back absent of string',f'            when present of string as token{i} then',f'                append token{i} into values']
            elif kind in OPTIONALS:
                primitive=OPTIONALS[kind]
                lines += [f'        match {expr} with',f'            when absent of {primitive} then','                append "null" into values',f'            when present of {primitive} as item{i} then']
                if primitive=='string':lines += [f'                if length of item{i} greater than 65534 then','                    give back absent of string']
                lines += [f'                create {raw} of type string set to {SCALARS[primitive]} taking item{i}',f'                append {raw} into values']
            else:
                lines += [f'        create {raw} of type optional string set to deriveJson{kind} taking {expr}',f'        match {raw} with','            when absent of string then','                give back absent of string',f'            when present of string as token{i} then',f'                append token{i} into values']
        lines.append('        give back jsonObjectFromRaw taking keys and values')
    return '\n'.join(lines)+'\n'

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('report',type=Path);p.add_argument('provider');p.add_argument('record');p.add_argument('module');p.add_argument('output',type=Path);a=p.parse_args()
    try:
        if a.output.resolve()==a.report.resolve() or a.output.suffix!='.idiom':raise ValueError('invalid output path')
        content=derive(read_report(a.report),a.provider,a.record,a.module)
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=a.output.parent,delete=False) as f:f.write(content);temp=Path(f.name)
        os.replace(temp,a.output)
        return 0
    except (OSError,ValueError,KeyError,TypeError,RecursionError) as e:print('JSON derivation failed: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
