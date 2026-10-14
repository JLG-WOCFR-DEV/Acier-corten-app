"""Cancel a real transient conversion after observing its owned raster child."""
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from oxypanel import projects

proof=Path(__file__).resolve().parent
repository=proof.parents[2]
with tempfile.TemporaryDirectory(prefix='acier-i307-cancel-') as directory:
    base=Path(directory)
    temporary=base/'temporary';temporary.mkdir()
    snapshot=projects.new_project(base/'project',repository/'benchmarks/import-inspector/dense-2048.png',
                                 {'panel_width_mm':400,'panel_height_mm':200})
    root=Path(snapshot['path']);p=snapshot['project']
    before={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in root.rglob('*') if f.is_file()}
    payload={'operation':'preview_import','path':str(root),'expected_updated_utc':p['updated_utc'],
             'expected_source_sha256':p['source']['sha256'],'expected_revision':None,'settings':p['settings'],'raster':p['raster'],'panel':1}
    process=subprocess.Popen([str(repository/'.venv/bin/python'),'-I','-u','-m','oxypanel.desktop_worker'],
                             stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=repository,
                             env={**os.environ,'TMPDIR':str(temporary),'XDG_DATA_HOME':str(base/'data')},start_new_session=True)
    try:
        process.stdin.write(json.dumps(payload).encode());process.stdin.close();process.stdin=None
        deadline=time.monotonic()+10
        child=None
        while process.poll() is None and time.monotonic()<deadline:
            children=Path(f'/proc/{process.pid}/task/{process.pid}/children').read_text().split()
            for pid in children:
                try:
                    command=Path(f'/proc/{pid}/cmdline').read_bytes()
                except FileNotFoundError:
                    continue
                if b'oxypanel.raster' in command:
                    child=int(pid);break
            if child is not None:break
            time.sleep(.01)
        assert child is not None,'actual raster child must be observed before cancellation'
        os.kill(process.pid,signal.SIGINT)
        stdout,stderr=process.communicate(timeout=10)
        events=[json.loads(line) for line in stdout.decode().splitlines()]
        assert process.returncode==130
        assert any(e['event']=='error' and e['data']['code']=='cancelled' for e in events)
        assert not any(e['event']=='result' for e in events)
        assert not Path(f'/proc/{child}').exists(),'raster child must be reaped'
        after={str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in root.rglob('*') if f.is_file()}
        assert after==before
        assert not list(temporary.iterdir()),'transient directory must be removed'
        result={'passed':True,'scope':'real JSON-line preview and raster child, observed live before SIGINT; no native UI',
                'worker_returncode':process.returncode,'child_reaped':True,'no_success_reply':True,
                'project_unchanged':True,'temporary_files_removed':True,'events':events}
        (proof/'cancellation-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        print('Actual preview cancelled; child reaped; source and project preserved.')
    finally:
        if process.poll() is None:
            os.killpg(process.pid,signal.SIGKILL);process.wait()
