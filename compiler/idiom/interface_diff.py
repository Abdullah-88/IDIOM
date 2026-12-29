"""Compare native typed-source interfaces; this is not an ABI compatibility claim."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path

def canonical(value): return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def identifier(value):
    return isinstance(value,str) and bool(re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',value))

def typed_shape(t,depth=0):
    if depth>64 or not isinstance(t,dict) or not identifier(t.get('name')) or 'element' not in t:
        raise ValueError('invalid type shape')
    if t['element'] is not None:typed_shape(t['element'],depth+1)

def named_types(items,label):
    if not isinstance(items,list):raise ValueError('invalid '+label)
    seen=set()
    for item in items:
        if not isinstance(item,dict) or not identifier(item.get('name')) or item['name'] in seen:raise ValueError('invalid or duplicate '+label)
        seen.add(item['name']);typed_shape(item.get('type'))

def validate_signature(category,sig):
    if not isinstance(sig,dict):raise ValueError('invalid signature')
    if category=='routine':
        if not identifier(sig.get('name')) or sig.get('kind') not in ('action','calculation'):raise ValueError('invalid routine signature')
        named_types(sig.get('parameters'),'parameter')
        if sig['kind']=='calculation':typed_shape(sig.get('result'))
        elif sig.get('result') is not None:typed_shape(sig['result'])
    elif category=='blueprint':named_types(sig.get('properties'),'property')
    elif category=='choices':
        variants=sig.get('variants')
        if not isinstance(variants,list):raise ValueError('invalid variants')
        names=set();identities=set()
        for v in variants:
            if not isinstance(v,dict) or not identifier(v.get('name')) or not identifier(v.get('identity')) or v['name'] in names or v['identity'] in identities:raise ValueError('invalid or duplicate variant')
            names.add(v['name']);identities.add(v['identity']);named_types(v.get('payload'),'payload')
    elif category=='issue':named_types(sig.get('properties'),'issue property')
    else:raise ValueError('unsupported export category: '+str(category))

def snapshot(report):
    if not isinstance(report,dict) or report.get('format')!='IDIOM-E3D-TYPED-SOURCE-1' or not isinstance(report.get('modules'),list):raise ValueError('unsupported interface format')
    modules={}
    for m in report['modules']:
        if not isinstance(m,dict):raise ValueError('invalid module')
        name=m.get('module');exports={};identities=set();digest=m.get('source_sha256')
        if not identifier(name) or name in modules or not isinstance(digest,str) or not re.fullmatch('[a-f0-9]{64}',digest) or not isinstance(m.get('exports'),list):raise ValueError('invalid module identity/hash/exports')
        for e in m['exports']:
            if not isinstance(e,dict) or not identifier(e.get('name')) or not identifier(e.get('category')) or not identifier(e.get('identity')):raise ValueError('invalid export identity')
            k=e['category']+':'+e['name']
            if k in exports or e['identity'] in identities:raise ValueError('duplicate export')
            validate_signature(e['category'],e.get('signature'))
            identities.add(e['identity']);exports[k]={'identity':e['identity'],'signature':e['signature']}
        modules[name]={'source_sha256':digest,'exports':exports,'interface_sha256':hashlib.sha256(canonical(exports)).hexdigest()}
    return modules

def field_changes(old,new,path=()):
    """Deterministic structural paths; lists retain ABI-significant order."""
    if type(old) is type(new) and isinstance(old,dict):
        for key in sorted(old.keys()|new.keys()):
            if key not in old:yield {'path':[*path,key],'kind':'added','new':new[key]}
            elif key not in new:yield {'path':[*path,key],'kind':'removed','old':old[key]}
            else:yield from field_changes(old[key],new[key],(*path,key))
    elif type(old) is type(new) and isinstance(old,list):
        for i in range(max(len(old),len(new))):
            if i>=len(old):yield {'path':[*path,i],'kind':'added','new':new[i]}
            elif i>=len(new):yield {'path':[*path,i],'kind':'removed','old':old[i]}
            else:yield from field_changes(old[i],new[i],(*path,i))
    elif type(old) is not type(new) or old!=new:
        yield {'path':list(path),'kind':'changed','old':old,'new':new}

def compare(old,new):
    a,b=snapshot(old),snapshot(new);changes=[]
    for m in sorted(a.keys()|b.keys()):
        if m not in a or m not in b:
            changes.append({'module':m,'kind':'module-added' if m in b else 'module-removed'});continue
        x,y=a[m],b[m]; u,v=x['exports'],y['exports']
        for k in sorted(u.keys()|v.keys()):
            if k not in u or k not in v or u[k]!=v[k]:
                change={'module':m,'export':k,'kind':'added' if k not in u else 'removed' if k not in v else 'changed'}
                if k in u and k in v:change['fields']=list(field_changes(u[k],v[k]))
                changes.append(change)
        if u==v and x['source_sha256']!=y['source_sha256']:changes.append({'module':m,'kind':'source-only'})
    return {'interface_changed':any(c['kind']!='source-only' for c in changes),'changes':changes,'source_invalidated_modules':sorted({c['module'] for c in changes}|{m for m in a.keys()&b.keys() if a[m]['source_sha256']!=b[m]['source_sha256']}),'interface_invalidated_modules':sorted({c['module'] for c in changes if c['kind']!='source-only'}),'old_hashes':{m:v['interface_sha256'] for m,v in a.items()},'new_hashes':{m:v['interface_sha256'] for m,v in b.items()}}

def read_report(path):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError('duplicate JSON member: '+k)
            d[k]=v
        return d
    def invalid(value):raise ValueError('non-finite JSON number: '+value)
    return json.loads(path.read_text(),object_pairs_hook=pairs,parse_constant=invalid)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('old',type=Path);p.add_argument('new',type=Path);a=p.parse_args()
    try:r=compare(read_report(a.old),read_report(a.new));print(json.dumps(r,sort_keys=True));return 1 if r['interface_changed'] else 0
    except (OSError,ValueError,KeyError,TypeError,RecursionError) as e:print('interface diff failed: '+str(e),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
