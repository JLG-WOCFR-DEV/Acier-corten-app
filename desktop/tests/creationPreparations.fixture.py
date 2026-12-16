"""Capture real pending copy metadata in an explicitly owned UI fixture directory."""
import json
import sys
from pathlib import Path
from contextlib import redirect_stdout
import io
import os
from oxypanel import drafts, desktop_worker, review_journal, worker_commands
from oxypanel import project_creation

base=Path(sys.argv[1]).resolve()
base.mkdir(parents=True,exist_ok=True)
os.environ['XDG_DATA_HOME']=str(base/'data')
# drafts.library_root() reads XDG_DATA_HOME only on Linux: macOS derives it from HOME.
if sys.platform=='darwin':
    os.environ['HOME']=str(base/'data')
checkpoint=review_journal._checkpoint

def stop(phase):
    if phase=='creation_prepared':
        raise RuntimeError('Owned UI preparation')

review_journal._checkpoint=stop
try:
    with redirect_stdout(io.StringIO()):
        worker_commands.run({'operation':'create_motif_draft','motif':'preset-rounds'}, 'browser-preparation',None,desktop_worker.dispatch)
except RuntimeError:
    pass
finally:
    review_journal._checkpoint=checkpoint
review_journal._checkpoint=stop
try:
    with redirect_stdout(io.StringIO()):
        worker_commands.run({'operation':'create_motif_draft','motif':'preset-rounds','options':{'thickness_mm':4,'density_kg_m3':7850}}, 'browser-damaged-preparation',None,desktop_worker.dispatch)
except RuntimeError:
    pass
finally:
    review_journal._checkpoint=checkpoint
destination=project_creation._destination({'operation':'create_motif_draft'},'browser-damaged-preparation')
receipt=project_creation._folder(destination)
sorted((receipt/'events').glob('*.json'))[-1].write_text('{')
result=drafts.list_drafts()
Path(sys.argv[2]).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
