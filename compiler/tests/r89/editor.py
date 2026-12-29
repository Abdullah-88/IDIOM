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
project=root/'examples/r70/generic'
import tempfile,shutil
scratch=tempfile.TemporaryDirectory()
app=Path(scratch.name)/'app'
app.mkdir()
main=app/'main.idiom'
shutil.copy(project/main.name,main)
lib=Path(scratch.name)/'lib'
lib.mkdir()
shutil.copy(project/'Values.idiom',lib)
provider=lib/'Values.idiom'
src=main.read_text()
session=b''.join([
    msg('initialize',1),
    msg('textDocument/didOpen',textDocument=dict(uri=main.as_uri(),version=1,text=src)),
    msg('textDocument/didChange',textDocument=dict(uri=main.as_uri(),version=2),contentChanges=[dict(text=src.rstrip())]),
    msg('textDocument/didOpen',textDocument=dict(uri=provider.as_uri(),version=1,text=provider.read_text().replace('identity','other'))),
    msg('textDocument/didChange',textDocument=dict(uri=main.as_uri(),version=3),contentChanges=[dict(text=src)]),
    msg('shutdown',2),msg('exit')])
wire=io.BytesIO(sp.check_output([sys.executable,root/'editor/idiom_lsp.py',sys.argv[1],app,lib],input=session,timeout=60))
answers=[]
while header:=wire.readline():
    size=int(header.split(b':')[1])
    assert wire.readline()==b'\r\n'
    answers.append(json.loads(wire.read(size)))
assert not answers[1]['params']['diagnostics'],answers[1]
assert answers[2]['params']['diagnostics'][0]['code']=='R9-W002',answers[2]
assert answers[4]['params']['diagnostics'][0]['severity']==1,answers[4]
assert main.read_text()==src and 'identity' in provider.read_text()
print('PASS project imports, lint warning, unsaved provider replacement and no disk mutation')

shutil.copy(provider,app)
wire=sp.check_output([sys.executable,root/'editor/idiom_lsp.py',sys.argv[1],app,lib],input=session,timeout=60)
assert b'Ambiguous project module Values.idiom' in wire
print('PASS multi-directory resolution and collision rejection')
