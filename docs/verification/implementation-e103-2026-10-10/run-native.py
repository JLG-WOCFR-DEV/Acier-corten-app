"""Native IPC recipe: real Python projects; delayed analysis; injected SIGINT refusal."""
from pathlib import Path
from importlib.machinery import SourceFileLoader
import json, os, shlex, subprocess, tempfile, time

repo=Path(__file__).resolve().parents[3]
proof=Path(__file__).resolve().parent
m=SourceFileLoader('atspi',str(repo/'docs/verification/implementation-r0-2026-10-10/atspi.py')).load_module()
assert not any(m.Atspi.get_desktop(0).get_child_at_index(i).get_name()=='acier-corten-desktop' for i in range(m.Atspi.get_desktop(0).get_child_count())), 'Close the existing test app before running this isolated recipe'
checks=[]
def texts():
 for n in m.nodes():
  yield n.get_name()
  if 'Text' in n.get_interfaces():yield m.Atspi.Text.get_text(n.get_text_iface(),0,-1)
def wait(read,seconds=12):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   value=read()
   if value:return value
  except (StopIteration,RuntimeError):pass
  time.sleep(.05)
 raise RuntimeError('native condition timed out')
def check(name,value):
 assert value,name
 checks.append(name)

with tempfile.TemporaryDirectory(prefix='acier-e103-native-') as temporary:
 base=Path(temporary);root=base/'project';bin=base/'bin';bin.mkdir()
 setup="""from pathlib import Path
from oxypanel import projects
import sys
base=Path(sys.argv[1]);source=base/'native-contract.svg'
source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300"><path fill-rule="evenodd" d="M0 0H200V300H0Z M20 20H180V280H20Z M70 100H130V200H70Z"/></svg>')
projects.new_project(base/'project',source,{'panel_width_mm':200,'panel_height_mm':300})
projects.analyze_project(base/'project')
"""
 subprocess.run([str(repo/'.venv/bin/python'),'-I','-c',setup,str(base)],check=True)
 worker=base/'delayed-worker.py'
 worker.write_text("""import io,json,sys,time
from oxypanel import desktop_worker
raw=sys.stdin.readline(2*1024*1024)
request=json.loads(raw)
if request.get('operation')=='analyze':
 desktop_worker.emit('progress',{'stage':'analyze','message':'Analyse de recette en attente'})
 time.sleep(4)
sys.stdin=io.StringIO(raw)
raise SystemExit(desktop_worker.main())
""")
 launcher=base/'python-worker'
 launcher.write_text('#!/bin/sh\nexec '+shlex.quote(str(repo/'.venv/bin/python'))+' -I -u '+shlex.quote(str(worker))+' "$@"\n');launcher.chmod(0o755)
 reject=bin/'kill';reject.write_text('#!/bin/sh\nexit 1\n');reject.chmod(0o755)
 env={**os.environ,'GDK_BACKEND':'x11','GDK_SCALE':'1','NO_AT_BRIDGE':'0','ACIER_CORTEN_PYTHON':str(launcher),'PATH':str(bin)+os.pathsep+os.environ['PATH']}
 log=proof/'native.log'
 with log.open('w') as output:
  app=subprocess.Popen(['bash',str(repo/'scripts/start-desktop.sh'),'--project',str(root)],cwd=repo,env=env,stdout=output,stderr=subprocess.STDOUT)
  try:
   wait(lambda:m.app().get_process_id()==app.pid)
   wait(lambda:m.find('Largeur / panneau 200 mm'))
   wait(lambda:'Worker open_project: completed' in log.read_text())
   check('native fields are decoded from the real worker',all(m.find(name) for name in ['Largeur / panneau 200 mm','Hauteur 300 mm','Épaisseur 3 mm']))
   # The persisted browser view may start a 3D read after opening. Wait for it.
   wait(lambda:not any(n.get_name()=='Annuler' and n.get_state_set().contains(m.Atspi.StateType.ENABLED) for n in m.nodes()))
   before=json.loads((root/'project.json').read_text())['active_revision']
   m.click('Analyser la géométrie →')
   cancel=wait(lambda:next((n for n in m.nodes() if n.get_name()=='Annuler' and n.get_state_set().contains(m.Atspi.StateType.ENABLED)),None))
   check('native analysis exposes an active cancellation action',cancel is not None)
   cancel.get_action_iface().do_action(0)
   wait(lambda:m.find('Annulation non confirmée'))
   check('native cancellation refusal is presented accurately',any('L’opération peut continuer.' in text for text in texts()))
   check('refused cancellation does not release the operation',any(n.get_name()=='Annuler' and n.get_state_set().contains(m.Atspi.StateType.ENABLED) for n in m.nodes()))
   check('no completed revision is claimed at refusal',json.loads((root/'project.json').read_text())['active_revision']==before)
   window_id=subprocess.check_output(['xdotool','search','--onlyvisible','--pid',str(app.pid)],text=True).strip().splitlines()[0]
   subprocess.run(['import','-window',window_id,str(proof/'native-cancel-refused.png')],check=True)
   after=wait(lambda: (value:=json.loads((root/'project.json').read_text())['active_revision'])!=before and value)
   wait(lambda:'Worker analyze: completed' in log.read_text())
   wait(lambda:not any(n.get_name()=='Annuler' and n.get_state_set().contains(m.Atspi.StateType.ENABLED) for n in m.nodes()))
   check('real completion creates a new revision and releases busy',after!=before)
   check('native diagnostics and opening passed correlated envelopes',all('Worker '+op+': completed' in log.read_text() for op in ['doctor','list_drafts','open_project']))
   receipt=json.loads(subprocess.check_output([str(repo/'.venv/bin/python'),'-c',"import json;from oxypanel.desktop_build import verify;print(json.dumps(verify('.', 'desktop/src-tauri/target/debug/acier-corten-desktop')))"],cwd=repo,text=True))
   (proof/'native-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
   result={'native':True,'checks':checks,'passed':len(checks),'binary_sha256':receipt['binary_sha256'],'ui_process_id':app.pid,
    'window_id':window_id,'revision_before':before,'revision_after':after,'project':str(root),'solvers_run':False,
    'fault_injection':'per-process PATH kill stub returns failure; analysis delayed four seconds before the unchanged real Python dispatcher',
    'scope':'real Tauri/Effect correlated IPC; real project reads and analysis, refused cancellation, busy lifetime, actual completion',
    'platform':'Linux x86_64 / XWayland, GDK_BACKEND=x11, GDK_SCALE=1'}
   (proof/'native-checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
  finally:
   # This recipe launches no solver. Allow its four-second analysis to finish
   # before closing only the process launched above and removing its own files.
   if app.poll() is None:
    deadline=time.monotonic()+6
    while time.monotonic()<deadline and 'Worker analyze: completed' not in log.read_text():time.sleep(.1)
    app.terminate()
   app.wait(timeout=10)
