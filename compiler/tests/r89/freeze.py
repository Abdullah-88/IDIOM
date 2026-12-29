"""Replay pinned admission decisions without needing the old compiler."""
import json,subprocess,sys,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    report=Path(tmp)/'results.json'
    subprocess.run([sys.executable,here.parent/'r82/differential.py',report,sys.argv[1],sys.argv[2]],check=True)
    rows=json.loads(report.read_text())
    snapshot=[json.loads(s) for s in (here/'admission.txt').read_text().splitlines()]
    assert len(snapshot)==len(rows)==190
    for expected,row in zip(snapshot,rows):
        assert [row['id'],row['category'],*row['baseline']]==expected,expected
        assert row['results']==[expected[2:]],expected
    print('PASS exact replay of 170 rejection diagnostics and 20 emitted C digests')
