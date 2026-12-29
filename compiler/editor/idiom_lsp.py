#!/usr/bin/env python3
"""Small stdio language server. Only check unsaved buffers, never run programs."""
import json
from urllib.parse import unquote, urlsplit
import re
import subprocess
import sys
import tempfile
from pathlib import Path

LIMIT = 8 * 1024 * 1024
SYMBOL = re.compile(r'^( *)(module|blueprint|routine|property|create(?: mutable)?) +([A-Za-z_]\w*)\b')
KINDS = {'module': 2, 'blueprint': 23, 'routine': 12, 'property': 7, 'create': 13}
KEYWORDS = ('attempt', 'recover taking', 'otherwise', 'perform', 'create', 'of type',
            'BufferResource', 'dispose taking', 'clear', 'reverse of', 'slice of', 'joined with', 'sending bytes from', 'ByteBuffer', 'start exchange on', 'start stream to', 'await exchange on', 'cancel stream', 'close stream',
            'receive from', 'receive from any of', 'join task', 'cancel task', 'for every', 'for each argument', 'for each argument by dependency', 'show await first request within', 'give back')


def receive():
    length = None
    while True:
        line = sys.stdin.buffer.readline(4097)
        if not line:
            return None
        if len(line) > 4096:
            raise ValueError('header too large')
        if not line.strip():
            break
        key, _, value = line.partition(b':')
        if key.lower() == b'content-length':
            length = int(value)
    if length is None or not 0 < length <= LIMIT:
        raise ValueError('invalid message size')
    return json.loads(sys.stdin.buffer.read(length))


def send(**body):
    payload = json.dumps(dict(jsonrpc='2.0', **body), ensure_ascii=False).encode()
    sys.stdout.buffer.write(f'Content-Length: {len(payload)}\r\n\r\n'.encode()+payload)
    sys.stdout.buffer.flush()


def span(line, start, end):
    return dict(start=dict(line=line, character=start), end=dict(line=line, character=end))


def symbols(text):
    for line, row in enumerate(text.splitlines()):
        m = SYMBOL.match(row)
        if m:
            area = span(line, *m.span(3))
            yield dict(name=m[3], kind=KINDS[m[2].split()[0]], range=area, selectionRange=area)


def local_name(root,uri):
    parsed=urlsplit(uri)
    if not root or parsed.scheme!='file' or parsed.netloc:
        return None
    path=Path(unquote(parsed.path))
    if path.parent in root and path.suffix=='.idiom':
        return path.name
    return None


def check(exe, text, root, docs, uri):
    with tempfile.TemporaryDirectory() as tmp:
        name=local_name(root,uri)
        if name:
            entries={}
            def register(path,buffer):
                if path.name in entries and entries[path.name][0]!=path:
                    raise ValueError('Ambiguous project module '+path.name)
                entries[path.name]=(path,buffer)
            try:
                for directory in root:
                    for mod in sorted(directory.glob('*.idiom')):
                        if not mod.is_symlink() and mod.is_file() and mod.stat().st_size<=LIMIT:
                            register(mod,None)
                for address,(_,buffer) in docs.items():
                    if local_name(root,address):
                        register(Path(unquote(urlsplit(address).path)),buffer)
                for leaf,(mod,buffer) in entries.items():
                    data=mod.read_bytes() if buffer is None else buffer.encode('utf8')
                    (Path(tmp)/leaf).write_bytes(data)
            except (OSError,ValueError) as error:
                return [dict(range=span(0,0,0),severity=1,source='idiom',message=str(error))]
        file = Path(tmp)/(name or 'editor.idiom')
        file.write_text(text, encoding='utf8')
        try:
            result = subprocess.run([exe, 'lint', file], capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return [dict(range=span(0,0,0), severity=1, source='idiom', message='Compiler unavailable or timed out')]
    if result.returncode == 0:
        return []
    output = (result.stderr or result.stdout).decode('utf8','replace').strip()
    rows = text.split('\n')
    errors = []
    # A malformed graph header can otherwise get the fallback module span.
    for line,row in enumerate(rows):
        deadline=re.fullmatch(r'            show await first request within (\S+) milliseconds',row)
        if deadline:
            token=deadline[1]
            if not re.fullmatch('[0-9]{1,8}',token) or not int(token):
                bounds=[len(row[:x].encode('utf-16-le'))//2 for x in deadline.span(1)]
                return [dict(range=span(line,*bounds),severity=1,source='idiom-editor',
                             code='E5-WAIT100',message='Expected a positive timeout of one to eight decimal digits')]
        match=re.fullmatch(r'        graph of (?:list of )?[A-Za-z_][A-Za-z0-9_]* (.+)',row)
        if not match:
            continue
        words=list(re.finditer(r'\S+',match[1]))
        if not words or words[0][0] not in ('for','interleaved'):
            continue
        expected=['interleaved'] if words[0][0]=='interleaved' else ['for','each','argument']
        if words[0][0]=='for' and len(words)>3:
            expected.extend(['by','dependency'])
        for j in range(max(len(expected),len(words))):
            if j<len(words) and j<len(expected) and words[j][0]==expected[j]:
                continue
            a,b=(tuple(match.start(1)+x for x in words[j].span()) if j<len(words)
                 else (len(row),len(row)))
            bounds=[len(row[:x].encode('utf-16-le'))//2 for x in (a,b)]
            return [dict(range=span(line,*bounds),severity=1,source='idiom-editor',
                         code='E6C-GRAPH099',message='Expected '+(expected[j] if j<len(expected) else 'end of graph header'))]
    for number,column,code,message in re.findall(r':(\d+)(?::(\d+))?: warning ([A-Z0-9-]+): ([^\n]*)',output):
        line=max(0,min(len(rows)-1,int(number)-1))
        row=rows[line]
        offset=int(column)-1 if column else len(row.encode())
        start=len(row.encode()[:offset].decode('utf8','ignore').encode('utf-16-le'))//2
        errors.append(dict(range=span(line,start,len(row.encode('utf-16-le'))//2),
                           severity=2,code=code,source='idiom',message=message))

    for code, number, column in re.findall(r'IDIOM-S1\|([A-Z0-9-]+)\|(\d+)\|(\d+)', output):
        line = max(0,min(len(rows)-1,int(number)-1))
        row = rows[line]
        prefix = row.encode()[:max(0,int(column)-1)].decode('utf8','ignore')
        if code=='E5-ASYNC001' and ' of type channel of integer ' in text:
            select=re.match(r'^\s*(?:create \w+ of type integer set to )?receive from any of (.*)$',row)
            if select:
                declared=set(re.findall(r'^\s*create (\w+) of type channel of integer set to ', '\n'.join(rows[:line]), re.M))
                seen=set()
                tokens=list(re.finditer(r'\S+',select[1]))
                for index,token in enumerate(tokens):
                    word=token[0]
                    if index%2:
                        if word=='and' and index+1<len(tokens):continue
                        reason='Expected and followed by another channel'
                    elif word in seen:reason='Duplicate channel in selection'
                    elif word not in declared:reason='Expected a previously declared integer channel'
                    elif len(tokens)<3:reason='Selection requires at least two channels'
                    else:
                        seen.add(word)
                        continue
                    bounds=[len(row[:select.start(1)+x].encode('utf-16-le'))//2 for x in token.span()]
                    errors.append(dict(range=span(line,*bounds),severity=1,code=code,source='idiom',message=reason))
                    break
                else:
                    token=None
                if token is not None:continue
            patterns=[
                (r'^\s*(?:create \w+ of type integer set to )?receive (channel) ', 'Use receive from followed by the channel name'),
                (r'^\s*(show) receive ', 'Bind the received value to an explicitly typed variable or receive it directly'),
                (r'^\s*create \w+ (set) to receive ', 'Expected of type integer before set to'),
                (r'^\s*create \w+ of type channel of integer set to (\S+)$', 'Check the channel name and positive capacity'),
                (r'^\s*(?:create \w+ of type integer set to )?receive from (\S+)$', 'Check the channel and result bindings in this scope'),
                (r'^\s*send [0-9]+ into (\S+)$', 'Check the channel binding in this scope'),
            ]
            for rule,reason in patterns:
                found=re.search(rule,row)
                if found:
                    bounds=[len(row[:x].encode('utf-16-le'))//2 for x in found.span(1)]
                    errors.append(dict(range=span(line,*bounds),severity=1,code=code,source='idiom',message=reason))
                    break
            else:
                found=None
            if found:continue
        start = len(prefix.encode('utf-16-le'))//2
        end = len(row[:len(prefix)+1].encode('utf-16-le'))//2
        errors.append(dict(range=span(line,start,end),severity=1,code=code,source='idiom',message=code))
    return errors or [dict(range=span(0,0,0),severity=1,source='idiom',message=output[:500] or 'Check failed')]


def main(exe):
    root=tuple(dict.fromkeys(Path(a).resolve() for a in sys.argv[2:]))
    docs = {}
    stopped = False
    while True:
        packet = receive()
        if packet is None:
            return 0
        method = packet.get('method')
        params = packet.get('params') or {}
        doc = params.get('textDocument',{})
        uri = doc.get('uri','')
        result = None
        if method == 'exit':
            return 0 if stopped else 1
        if stopped:
            if 'id' in packet:
                send(id=packet['id'],error=dict(code=-32600,message='Server shut down'))
            continue
        if method == 'initialize':
            result = dict(capabilities=dict(textDocumentSync=1,documentSymbolProvider=True,
                                            completionProvider=dict(resolveProvider=False)))
        elif method == 'shutdown':
            stopped = True
        elif method in ('textDocument/didOpen','textDocument/didChange','textDocument/didClose'):
            if method.endswith('Close'):
                docs.pop(uri,None)
                send(method='textDocument/publishDiagnostics',params=dict(uri=uri,diagnostics=[]))
                continue
            version = doc.get('version',0)
            if method.endswith('Change'):
                if uri not in docs or version <= docs[uri][0]:
                    continue
                changes = params.get('contentChanges',[])
                if not changes or 'range' in changes[-1]:
                    continue
                text = changes[-1]['text']
            else:
                text = doc['text']
            docs[uri] = version,text
            send(method='textDocument/publishDiagnostics',
                 params=dict(uri=uri,version=version,diagnostics=check(exe,text,root,docs,uri)))
            continue
        elif method == 'textDocument/documentSymbol':
            result = list(symbols(docs.get(uri,(0,''))[1]))
        elif method == 'textDocument/completion':
            result = [dict(label=k,kind=14) for k in KEYWORDS]
            result.extend(dict(label=s['name'],kind=6) for s in symbols(docs.get(uri,(0,''))[1]))
        elif 'id' in packet:
            send(id=packet['id'],error=dict(code=-32601,message='Unsupported method'))
            continue
        if 'id' in packet:
            send(id=packet['id'],result=result)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv)>1 else 'idiom'))
