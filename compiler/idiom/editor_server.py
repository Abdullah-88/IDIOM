"""Saved and standalone-buffer LSP diagnostics and conservative native semantic navigation.

No execution, project source writes, or compiler fallback.
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit, unquote
from .__main__ import ROOT, select, cap
from .editor_navigation import Navigation, report, source_snapshot, module_navigation
from .editor_overlay import workspace_snapshot, workspace_key, OverlayUnavailable

LIMIT=4*1024*1024
DIAG=re.compile(r'IDIOM-S1\|([A-Z0-9-]+)\|(\d+)\|(\d+)')
ORIGIN=re.compile(r'idiom: original source (.*):(\d+):(\d+)(?: \(resolved column \d+\))?')

def path_for(uri):
    u=urlsplit(uri)
    if u.scheme!='file' or u.netloc not in ('','localhost') or u.query or u.fragment:raise ValueError('local file URI required')
    p=Path(unquote(u.path))
    if not p.is_absolute() or p.suffix!='.idiom':raise ValueError('absolute .idiom file required')
    return p.resolve()

def position(text,line,col):
    # Native scalar_column counts Unicode scalar values, not UTF-8 bytes.
    # LSP defaults to UTF-16 code units.
    lines=text.split('\n'); row=max(0,min(line-1,len(lines)-1)); raw=lines[row].rstrip('\r')
    prefix=raw[:max(0,col-1)]
    return {'line':row,'character':len(prefix.encode('utf-16-le'))//2}

def diagnose(exe,path,text,strict=False,*,environment=None,origin_mapper=None):
    try:
        with source_snapshot(path,text) as source:
            if source is None:
                return [{'range':{'start':{'line':0,'character':0},'end':{'line':0,'character':0}},'severity':2,'code':'IDIOM-LSP-SNAPSHOT','source':'idiom-native','message':'Native diagnostics unavailable: save the imported buffer or use a supported UTF-8 LF snapshot.'}]
            env=dict(environment if environment is not None else os.environ,IDIOM_MODULE_DIAGNOSTICS='1');env.pop('IDIOM_TIMINGS',None)
            p=subprocess.run([str(exe),'check',*(['--ownership-required'] if strict else []),str(source)],cwd=source.parent,env=env,capture_output=True,timeout=15,preexec_fn=cap)
            if source.read_bytes()!=text.encode('utf-8'):raise RuntimeError('source changed during native check')
        if p.returncode==0 and not p.stderr:return []
        lines=p.stderr.decode('utf-8','replace').splitlines(); match=DIAG.fullmatch(lines[0]) if lines else None
        if p.returncode!=2 or match is None:raise RuntimeError('native checker failed (not a language diagnostic)')
        code,line,col=match.groups(); line,col=int(line),int(col); msg=code; related=None
        if len(lines)>1:
            origin=ORIGIN.fullmatch(lines[1])
            if origin and Path(origin[1]).resolve()==source:line,col=int(origin[2]),int(origin[3])
            else:
                line,col=1,1;msg=code+' — '+lines[1][:500]
                if origin and origin_mapper is not None:
                    related=origin_mapper(Path(origin[1]),int(origin[2]),int(origin[3]),code)
        start=position(text,line,col);end=dict(start)
        diagnostic={'range':{'start':start,'end':end},'severity':1,'code':code,'source':'idiom-native','message':msg}
        if related is not None:diagnostic['relatedInformation']=[related]
        return [diagnostic]
    except (OSError,subprocess.TimeoutExpired,RuntimeError) as e:
        return [{'range':{'start':{'line':0,'character':0},'end':{'line':0,'character':0}},'severity':2,'source':'idiom-native','message':str(e)}]

def overlay_diagnose(exe,path,text,docs,strict=False):
    try:
        with workspace_snapshot(path,text,docs) as snap:
            def origin_mapper(provider,line,col,code):
                # Only map a known immutable private snapshot, never an arbitrary path.
                try:
                    uri=snap.original_uri(provider.as_uri())
                    name=provider.relative_to(snap.shadow).as_posix()
                    provider_text=snap.contents[name].decode('utf-8')
                except (ValueError,KeyError,UnicodeError,OverlayUnavailable):return None
                lines=provider_text.split('\n')
                if not 1<=line<=len(lines) or not 1<=col<=len(lines[line-1])+1:return None
                start=position(provider_text,line,col)
                return {'location':{'uri':uri,'range':{'start':start,'end':dict(start)}},'message':code+' in imported source'}
            result=diagnose(exe,snap.source,text,strict,environment=snap.environment(),origin_mapper=origin_mapper)
            for d in result:
                if d.get('code')=='E3-MOD007':
                    raise OverlayUnavailable('missing local import; external and standard-library overlays are unsupported')
                d['message']=d['message'].replace(str(snap.shadow)+'/',str(snap.base)+'/')
            return result
    except (OSError,OverlayUnavailable,UnicodeError) as e:
        return [{'range':{'start':{'line':0,'character':0},'end':{'line':0,'character':0}},'severity':2,'code':'IDIOM-LSP-OVERLAY','source':'idiom-native','message':'Native overlay unavailable: '+str(e)}]


def saved_diagnose(exe,path,text,strict=False):
    """Add exact provider links only when a matching saved snapshot can reproduce them.

    Keep ordinary native diagnostics for external dependencies/unsupported layouts.
    Do not use unsaved provider buffers in saved mode.
    """
    base=diagnose(exe,path,text,strict)
    if not base or not any('original source ' in d.get('message','') for d in base):return base
    try:
        if not path.is_file() or path.read_bytes()!=text.encode('utf-8'):return base
        verified=overlay_diagnose(exe,path,text,{},strict)
        if len(verified)==len(base) and all(a.get('code')==b.get('code') and a.get('message')==b.get('message') and b.get('relatedInformation') for a,b in zip(base,verified)):
            return verified
    except (OSError,UnicodeError):pass
    return base


def overlay_navigation(exe,path,text,docs,row,col,method,strict=False,*,include_declaration=False):
    with workspace_snapshot(path,text,docs) as snap:
        result=module_navigation(exe,snap.source,text,{},row,col,method,strict,environment=snap.environment(),include_declaration=include_declaration)
        if isinstance(result,dict) and 'uri' in result:result['uri']=snap.original_uri(result['uri'])
        if isinstance(result,list):
            for entry in result:
                if 'uri' in entry:entry['uri']=snap.original_uri(entry['uri'])
        return result


def read_message(stream):
    headers={}; total=0
    while True:
        line=stream.readline(8193)
        if not line:
            if not headers:return None
            raise ValueError('truncated header')
        total+=len(line)
        if total>8192:raise ValueError('header too large')
        if line==b'\r\n':break
        k,v=line.decode('ascii').split(':',1); k=k.strip().lower()
        if k in headers:raise ValueError('duplicate header')
        headers[k]=v.strip()
    n=int(headers['content-length'])
    if not 0<n<=LIMIT:raise ValueError('invalid message size')
    raw=stream.read(n)
    if len(raw)!=n:raise ValueError('truncated message')
    return json.loads(raw)

def send(stream,value):
    raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode();stream.write(f'Content-Length: {len(raw)}\r\n\r\n'.encode()+raw);stream.flush()

def serve(exe,inp,out,strict=False,overlays=False):
    docs={}; nav_cache={}; initialized=False; shutdown=False
    def publish(uri,diagnostics,version=None):
        params={'uri':uri,'diagnostics':diagnostics}
        if type(version) is int:params['version']=version
        send(out,{'jsonrpc':'2.0','method':'textDocument/publishDiagnostics','params':params})
    def refresh(uri):
        # Refresh all open local consumers when a provider changes. No stale
        # cached cross-module answer is reused. Standalone mode stays unchanged.
        if not overlays:
            if uri in docs:
                text,version=docs[uri];publish(uri,saved_diagnose(exe,path_for(uri),text,strict),version)
            return
        base=workspace_key(path_for(uri))
        for u,(text,version) in list(docs.items()):
            path=path_for(u)
            if workspace_key(path)==base:
                nav_cache.pop(u,None)
                publish(u,overlay_diagnose(exe,path,text,docs,strict),version)
    while True:
        m=read_message(inp)
        if m is None:return 0 if shutdown else 1
        if not isinstance(m,dict):raise ValueError('invalid message')
        method=m.get('method');p=m.get('params') or {};id=m.get('id');request='id' in m
        def reply(result=None,error=None):
            r={'jsonrpc':'2.0','id':id};r['error' if error else 'result']=error if error else result;send(out,r)
        if method=='exit':return 0 if shutdown else 1
        if method=='initialize' and request and not initialized:
            initialized=True;reply({'capabilities':{'positionEncoding':'utf-16','textDocumentSync':{'openClose':True,'change':1,'save':{'includeText':True}},'completionProvider':{},'hoverProvider':True,'definitionProvider':True,'referencesProvider':True},'serverInfo':{'name':'IDIOM native semantic editor','version':'0.5'}});continue
        if method=='shutdown' and request and initialized:shutdown=True;reply();continue
        if not initialized or shutdown:
            if request:reply(error={'code':-32002 if not initialized else -32600,'message':'server not active'})
            continue
        if request:
            if method not in ('textDocument/completion','textDocument/hover','textDocument/definition','textDocument/references'):
                reply(error={'code':-32601,'message':'method not implemented'});continue
            try:
                uri=p['textDocument']['uri'];pos=p['position'];row,col=pos['line'],pos['character']
                if type(row) is not int or type(col) is not int or row<0 or col<0:raise ValueError('invalid position')
                path=path_for(uri);doc=docs.get(uri);empty=[] if method.endswith('completion') else None
                if not doc:reply(empty);continue
                cached=nav_cache.get(uri)
                if overlays or not cached or cached[0]!=doc[0]:
                    if overlays:
                        with workspace_snapshot(path,doc[0],docs) as snap:
                            data=report(exe,snap.source,doc[0],strict)
                    else:data=report(exe,path,doc[0],strict)
                    nav=Navigation(doc[0],data) if data else None;nav_cache[uri]=(doc[0],nav)
                else:nav=cached[1]
                if not nav:
                    answer=(overlay_navigation if overlays else module_navigation)(exe,path,doc[0],docs,row,col,method,strict,include_declaration=p.get('context',{}).get('includeDeclaration') is True)
                    reply(empty if answer is None else answer);continue
                if row>=len(nav.lines):reply(empty);continue
                if method.endswith('completion'):reply(nav.complete(row));continue
                i=nav.resolve(row,col)
                if i is None:reply();continue
                if method.endswith('hover'):reply({'contents':{'kind':'plaintext','value':nav.label(i)}})
                elif method.endswith('references'):
                    spans=nav.references(i,p.get('context',{}).get('includeDeclaration') is True);reply(None if spans is None else [{'uri':uri,'range':span} for span in spans])
                else:reply({'uri':uri,'range':nav.ranges[i]})
            except (KeyError,TypeError,ValueError,AttributeError):reply(error={'code':-32602,'message':'invalid navigation parameters'})
            except (OSError,subprocess.TimeoutExpired,RuntimeError):reply([] if method.endswith('completion') else None)
            continue
        try:
            if method=='textDocument/didOpen':
                d=p['textDocument'];uri=d['uri'];path_for(uri);nav_cache.pop(uri,None);docs[uri]=(d['text'],d.get('version'));refresh(uri)
            elif method=='textDocument/didChange':
                d=p['textDocument'];uri=d['uri'];changes=p['contentChanges']
                if uri not in docs or len(changes)!=1 or 'range' in changes[0]:continue
                previous=docs[uri][1];version=d.get('version')
                # Versioned full-buffer updates must not roll back a newer AST.
                if type(previous) is int and (type(version) is not int or version<=previous):continue
                nav_cache.pop(uri,None);docs[uri]=(changes[0]['text'],version);refresh(uri)
            elif method=='textDocument/didSave':
                uri=p['textDocument']['uri']
                if uri not in docs:continue
                nav_cache.pop(uri,None);text,version=docs[uri];text=p.get('text',text);docs[uri]=(text,version);refresh(uri)
            elif method=='textDocument/didClose':
                uri=p['textDocument']['uri'];docs.pop(uri,None);nav_cache.pop(uri,None);publish(uri,[])
                if overlays:refresh(uri)
        except (ValueError,KeyError,TypeError,AttributeError):continue

def main():
    p=argparse.ArgumentParser(description=__doc__);mode=p.add_mutually_exclusive_group();mode.add_argument('--build',type=Path);mode.add_argument('--native-executable',type=Path,help='explicit trusted native compiler; caller is responsible for its provenance');p.add_argument('--compiler',choices=['gcc','clang'],default='gcc');p.add_argument('--ownership-required',action='store_true');p.add_argument('--workspace-overlays',action='store_true',help='opt in to bounded private local and src/deps project overlays');a=p.parse_args()
    try:
        if a.native_executable is not None:
            exe=a.native_executable.resolve(strict=True)
            if not exe.is_file() or not os.access(exe,os.X_OK):raise ValueError('native compiler is not executable')
        else:exe,_=select(a.build or ROOT/'build/native',a.compiler)
        return serve(exe,sys.stdin.buffer,sys.stdout.buffer,a.ownership_required,a.workspace_overlays)
    except (OSError,ValueError,KeyError,RuntimeError) as e:print(str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
