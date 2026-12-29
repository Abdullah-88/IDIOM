"""Check explicit scheduling edges under both modes."""
from pathlib import Path
import tempfile,sys,subprocess as sp,json
src=(Path(__file__).resolve().parents[2]/'examples/r83/storage.idiom').read_text()
with tempfile.TemporaryDirectory() as tmp:
    f=Path(tmp)/'test.idiom'
    proof=f.with_suffix('.json')
    for mode in ('graph','graph interleaved'):
        for edge in ('',' after alpha'):
            f.write_text(src.replace('graph interleaved',mode).rstrip()+edge+'\n')
            sp.run([sys.argv[1],'semantic','--resource-cfg-check',f,proof],check=True)
            data=json.loads(proof.read_text())
            assert int(data['graph_nodes'][1]['dependencies'],16)==int(bool(edge) or mode=='graph')
            assert data.get('interleaved',False)==(mode!='graph')
    print('PASS explicit dependencies retained in both scheduling modes')
