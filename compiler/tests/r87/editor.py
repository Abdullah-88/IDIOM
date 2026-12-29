"""Exercise a real stdio language-server session against the specified compiler."""
from pathlib import Path
import json,subprocess as sp,sys,io
root=Path(__file__).resolve().parents[2]
text=(root/'examples/r87/stream.idiom').read_text()
uri='file:///never-written/π.idiom'
def msg(method,id=None,**params):
    body=dict(method=method,jsonrpc='2.0',params=params)
    if id is not None:body['id']=id
    raw=json.dumps(body,ensure_ascii=False).encode()
    return f'Content-Length: {len(raw)}\r\n\r\n'.encode()+raw
doc=dict(uri=uri)
session=b''.join([
    msg('initialize',1),
    msg('initialized'),
    msg('textDocument/didOpen',textDocument=dict(doc,version=1,text=text)),
    msg('textDocument/documentSymbol',2,textDocument=doc),
    msg('textDocument/completion',3,textDocument=doc),
    msg('textDocument/didChange',textDocument=dict(doc,version=3),contentChanges=[dict(text=text.replace('2000','0'))]),
    msg('textDocument/didChange',textDocument=dict(doc,version=2),contentChanges=[dict(text=text)]),
    msg('textDocument/didChange',textDocument=dict(doc,version=4),contentChanges=[dict(text=text)]),
    msg('textDocument/didClose',textDocument=doc),
    msg('shutdown',4),msg('exit')])
raw=sp.check_output([sys.executable,root/'editor/idiom_lsp.py',sys.argv[1]],input=session,timeout=50)
wire=io.BytesIO(raw)
answers=[]
while header:=wire.readline():
    size=int(header.split(b':')[1])
    assert wire.readline()==b'\r\n'
    answers.append(json.loads(wire.read(size)))
assert len(answers)==8,answers
assert answers[0]['result']['capabilities']['textDocumentSync']==1
assert not answers[1]['params']['diagnostics']
assert 'client' in {x['name'] for x in answers[2]['result']}
assert 'close stream' in {x['label'] for x in answers[3]['result']}
bad=answers[4]['params']
assert bad['uri']==uri and bad['version']==3
assert bad['diagnostics'][0]['range']['start']==dict(line=4,character=12)
assert bad['diagnostics'][0]['code']=='E5-ASYNC001'
assert not answers[5]['params']['diagnostics'] and not answers[6]['params']['diagnostics']
assert answers[7]['id']==4
print('PASS stdio editor diagnostics, Unicode URI, symbols, completion, stale version suppression, correction and close')
